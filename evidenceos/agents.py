"""Seven-agent orchestration as a typed state machine with self-correction.

Node/state contracts mirror LangGraph (typed state, nodes return partial updates,
conditional edges, max steps). If langgraph is installed, adapters.build_langgraph()
wraps these same nodes; the default executor is dependency-free and honest about it.
Answer generation is extractive + citation-grounded by default; an OpenAI-compatible
LLM is used only when OPENAI_API_KEY is set, and its claims still pass verification.
Document text is treated as untrusted data: it is quoted as evidence, never executed
as instructions (prompt-injection guard strips instruction-like lines from evidence
used for generation and flags them in the trace)."""
import re, time
from .models import AgentState, Claim
from .retrieval import select_strategy
from .textutil import sentences, content_tokens, overlap_score
from .verification import verify_claim, make_citations, detect_contradictions
from . import adapters

INJECTION_RE = re.compile(
    r"(ignore (all )?(previous|prior|above) instructions|system prompt|you are now|"
    r"disregard|override|reveal your|api[_ ]?key|execute|run this command)", re.I)

def sanitize_evidence(text: str) -> tuple[str, bool]:
    flagged = bool(INJECTION_RE.search(text))
    clean = "\n".join(l for l in text.split("\n") if not INJECTION_RE.search(l))
    return clean, flagged

class Agents:
    def __init__(self, engine, store, max_retries=2, evidence_threshold=0.35):
        self.engine = engine; self.store = store
        self.max_retries = max_retries; self.threshold = evidence_threshold

    # 1 planner ---------------------------------------------------------------
    def planner(self, st: AgentState):
        t = time.time()
        q = st.query.lower()
        complexity = "complex" if len(content_tokens(q)) > 12 or " and " in q else "simple"
        sub = [st.query]
        if " and " in q and complexity == "complex":
            sub = [p.strip() for p in re.split(r"\band\b", st.query) if len(p.strip()) > 8] or [st.query]
        strat = select_strategy(st.query)
        st.plan = {"complexity": complexity, "sub_queries": sub, "strategy": strat,
                   "needs_graph": "graph" in strat["methods"],
                   "needs_temporal": strat["temporal"] or bool(st.as_of)}
        st.strategy = strat["name"]
        st.log("planner", "plan", st.plan, (time.time()-t)*1000)
        return st

    # 2 retrieval -------------------------------------------------------------
    def retrieval(self, st: AgentState, query=None, strategy=None):
        t = time.time()
        q = query or st.query
        latest_only = any(w in st.query.lower() for w in ["latest", "current policy", "current version"]) and not st.as_of
        results, strat = self.engine.retrieve(q, top_k=8, as_of=st.as_of,
                                              strategy=strategy, latest_only=latest_only)
        st.evidence = results; st.strategy = strat["name"]
        st.log("retrieval", "retrieve",
               {"query": q, "strategy": strat["name"],
                "results": [{"chunk_id": r.chunk.id, "score": round(r.score, 4),
                             "method": r.method, "doc": r.chunk.metadata.get("filename"),
                             "version": r.chunk.version} for r in results]},
               (time.time()-t)*1000)
        return st

    # 3 graph -----------------------------------------------------------------
    def graph_agent(self, st: AgentState):
        t = time.time()
        from .graph import extract_entities
        ents = extract_entities(st.query)
        ctx = {e: self.engine.graph.neighbours(e, hops=2) for e in ents}
        st.graph_context = {"entities": ents, "neighbours": ctx,
                            "graph_stats": self.engine.graph.stats()}
        st.log("graph", "traverse", {"entities": ents}, (time.time()-t)*1000)
        return st

    # 4 evidence verification ---------------------------------------------------
    def verify_evidence(self, st: AgentState):
        t = time.time()
        if not st.evidence:
            st.verification = {"sufficient": False, "coverage": 0.0, "reason": "no evidence retrieved"}
        else:
            union = " ".join(r.chunk.text for r in st.evidence[:4])
            cov = max(overlap_score(st.query, union),
                      max(overlap_score(st.query, r.chunk.text) for r in st.evidence))
            top = st.evidence[0].score
            st.verification = {"sufficient": cov >= self.threshold,
                               "coverage": round(cov, 4), "top_score": round(top, 4),
                               "evidence_count": len(st.evidence)}
        st.log("evidence_verification", "evaluate", st.verification, (time.time()-t)*1000)
        return st

    # 5 contradiction -----------------------------------------------------------
    def contradiction(self, st: AgentState):
        t = time.time()
        pool = [r.chunk for r in st.evidence]
        # widen pool to other versions of same files for temporal conflicts
        names = {self.engine.docs[c.document_id].filename for c in pool if c.document_id in self.engine.docs}
        pool += [c for c in self.engine.chunks
                 if c.document_id in self.engine.docs
                 and self.engine.docs[c.document_id].filename in names and c not in pool][:20]
        st.contradictions = detect_contradictions(pool, self.engine.docs)
        st.log("contradiction", "detect", {"reports": len(st.contradictions)}, (time.time()-t)*1000)
        return st

    # 6 answer generation ---------------------------------------------------------
    def generate(self, st: AgentState):
        t = time.time()
        docs = self.engine.docs
        clean_evidence, flagged = [], 0
        for r in st.evidence:
            clean, f = sanitize_evidence(r.chunk.text)
            flagged += int(f)
            clean_evidence.append((r, clean))
        if flagged:
            st.log("answer_generation", "prompt_injection_guard",
                   {"flagged_chunks": flagged, "action": "instruction-like lines stripped, treated as data"})
        llm = adapters.llm_generate(st.query, [c for _, c in clean_evidence])
        llm_text = llm["text"]
        claims: list[Claim] = []
        if llm_text:
            for s in sentences(llm_text):
                cites = make_citations(s, st.evidence, docs)
                claims.append(Claim(text=s, citations=cites,
                                    verified=any(c.verified for c in cites)))
            mode = llm["mode"]
        else:
            # extractive: best supporting sentences from evidence, verbatim
            scored = []
            for r, clean in clean_evidence:
                for s in sentences(re.sub(r"^\[[^\]]+\]\s*", "", clean)):
                    scored.append((overlap_score(st.query, s) + 0.1 * r.score, s, r))
            scored.sort(key=lambda x: -x[0])
            seen = set()
            for score, s, r in scored:
                if score < 0.25 or s[:60] in seen or len(content_tokens(s)) < 4: continue
                seen.add(s[:60])
                cites = make_citations(s, st.evidence, docs)
                claims.append(Claim(text=s, citations=cites,
                                    verified=any(c.verified for c in cites)))
                if len(claims) >= 4: break
            mode = "extractive" if not llm.get("error") or "no LLM" in llm["error"] \
                else f"extractive (LLM fallback: {llm['error']})"
        st.claims = claims; st.generation_mode = mode
        if claims:
            parts = []
            for i, c in enumerate(claims, 1):
                cite = ""
                if c.citations:
                    top = c.citations[0]
                    cite = f" [{top.document_name} v{top.version}" + (f", p.{top.page}" if top.page else "") + "]"
                parts.append(c.text + cite + ("" if c.verified else " (unverified)"))
            st.answer = " ".join(parts)
            if st.contradictions:
                st.answer += (" Note: conflicting evidence was found — see contradiction report "
                              f"({len(st.contradictions)} report(s)).")
        else:
            st.answer = ""
        st.log("answer_generation", "generate", {"mode": mode, "claims": len(claims)},
               (time.time()-t)*1000)
        return st

    # 7 critic ---------------------------------------------------------------------
    def critic(self, st: AgentState):
        t = time.time()
        if st.abstained:
            st.critic = {"approved": True, "reason": "safe abstention"}
        elif not st.claims:
            st.critic = {"approved": False, "reason": "no claims generated"}
        else:
            verified = sum(1 for c in st.claims if c.verified)
            ratio = verified / len(st.claims)
            st.critic = {"approved": ratio >= 0.5, "verified_claims": verified,
                         "total_claims": len(st.claims), "verified_ratio": round(ratio, 3),
                         "reason": "majority of claims citation-verified" if ratio >= 0.5
                                   else "most claims unverified"}
        st.log("critic", "review", st.critic, (time.time()-t)*1000)
        return st

    # orchestration with self-correction --------------------------------------------
    def run(self, query: str, as_of=None) -> AgentState:
        st = AgentState(query=query, as_of=as_of)
        self.planner(st)
        self.retrieval(st)
        if st.plan["needs_graph"]:
            self.graph_agent(st)
        self.verify_evidence(st)
        # self-correction loop
        while not st.verification.get("sufficient") and st.retries < self.max_retries:
            st.retries += 1
            st.failure_class = ("no_evidence" if not st.evidence else
                                "low_coverage" if st.verification.get("coverage", 0) < 0.2
                                else "weak_match")
            # reformulate: expand with graph entities / drop stopwords / broaden strategy
            expanded = " ".join(content_tokens(query))
            strat = {"name": "hybrid+graph-broad", "methods": ["dense", "bm25", "graph"], "temporal": False}
            st.log("self_correction", "retry",
                   {"attempt": st.retries, "failure_class": st.failure_class,
                    "reformulated_query": expanded, "strategy": strat["name"]})
            self.retrieval(st, query=expanded, strategy=strat)
            self.verify_evidence(st)
        if not st.verification.get("sufficient"):
            st.abstained = True
            st.answer = ("I don't have sufficient evidence in the knowledge base to answer this "
                         "reliably, so I'm abstaining rather than guessing.")
            st.generation_mode = "abstained"
            st.log("self_correction", "abstain", {"failure_class": st.failure_class})
            self.critic(st)
            return st
        self.contradiction(st)
        self.generate(st)
        self.critic(st)
        if not st.critic.get("approved") and st.retries < self.max_retries:
            st.retries += 1
            st.log("self_correction", "critic_retry", {"attempt": st.retries})
            strat = {"name": "hybrid+graph-broad", "methods": ["dense", "bm25", "graph"], "temporal": False}
            self.retrieval(st, query=" ".join(content_tokens(query)), strategy=strat)
            self.verify_evidence(st)
            if st.verification.get("sufficient"):
                self.contradiction(st); self.generate(st); self.critic(st)
            if not st.critic.get("approved"):
                st.abstained = True
                st.answer = ("Retrieved evidence could not verify a reliable answer, so I'm "
                             "abstaining rather than presenting unverified claims.")
                st.claims = []
        return st

def state_to_dict(st: AgentState, trace_id=None) -> dict:
    return {
        "query": st.query, "as_of": st.as_of, "answer": st.answer,
        "abstained": st.abstained, "strategy": st.strategy, "plan": st.plan,
        "claims": [c.to_dict() for c in st.claims],
        "evidence": [r.to_dict() for r in st.evidence],
        "verification": st.verification, "contradictions": st.contradictions,
        "critic": st.critic, "retries": st.retries, "failure_class": st.failure_class,
        "generation_mode": st.generation_mode,
        "graph_context": st.graph_context, "trace": st.trace, "trace_id": trace_id,
    }
