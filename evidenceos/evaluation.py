"""Evaluation framework. Benchmark questions are generated programmatically from
sample-corpus facts with known ground-truth passages; metrics are computed from
actual runs — nothing is hardcoded. Faithfulness here = fraction of answer claims
whose citation support passes verification (defined proxy, not RAGAS)."""
import time, statistics
from .textutil import overlap_score

# (question, expected_substring_in_evidence, category, as_of)
_FACTS = [
 ("How many days per week may Engineering employees work remotely?", "3 days per week", "factual", "2026-06-01"),
 ("How many days per week may Sales employees work remotely?", "2 days per week", "factual", "2026-06-01"),
 ("What is the monitor allowance for remote workers?", "300 dollars", "factual", "2026-06-01"),
 ("How many days of annual leave do employees receive?", "25 days of annual leave", "factual", "2026-07-01"),
 ("How many days of sick leave do employees receive?", "12 days of sick leave", "factual", "2026-07-01"),
 ("How long must passwords be under the Security Policy?", "12 characters", "factual", None),
 ("How often must passwords be changed under the Security Policy?", "90 days", "factual", None),
 ("What encryption is required for customer data at rest?", "AES 256", "factual", None),
 ("What is the daily meal allowance for business travel?", "50 dollars", "factual", None),
 ("How many reviewers must approve a pull request?", "2 reviewers", "factual", None),
 ("What percent of health insurance premiums does the company pay?", "80 percent", "factual", None),
 ("How long are customer records retained?", "5 years", "factual", "2027-06-01"),
 ("Which department is responsible for equipment support?", "IT department is responsible for equipment", "factual", None),
 ("Which department is responsible for leave administration?", "Human Resources department is responsible for leave", "factual", None),
 ("Within how many hours must security incidents be reported under the Security Policy?", "24 hours", "factual", None),
]
_TEMPORAL = [
 ("How many days per week could Engineering employees work remotely in 2025?", "2 days per week", "temporal", "2025-06-01"),
 ("How many days per week could Engineering employees work remotely in 2026?", "3 days per week", "temporal", "2026-06-01"),
 ("What is the latest remote work allowance for Engineering?", "4 days per week", "temporal", "2027-06-01"),
 ("How many annual leave days did employees receive in 2025?", "20 days of annual leave", "temporal", "2025-06-01"),
 ("What was the monitor allowance in 2025?", "200 dollars", "temporal", "2025-06-01"),
 ("How long were customer records retained in 2025?", "7 years", "temporal", "2025-06-01"),
 ("After how many months were new employees eligible for remote work in 2025?", "6 months", "temporal", "2025-06-01"),
]
_COMPARISON = [
 ("Compare annual leave days between the old and new Leave Policy", "25 days", "comparison", None),
 ("How did the monitor allowance change across Remote Work Policy versions?", "400 dollars", "comparison", None),
 ("Compare sick leave days in Leave Policy versions", "12 days", "comparison", None),
]
_CONTRADICTION = [
 ("Is there a contradiction about password length between Security Policy and Security Handbook?", "12 characters", "contradiction", None),
 ("Do sources conflict on how often passwords must be changed?", "90 days", "contradiction", None),
 ("Do sources conflict on security incident reporting time?", "24 hours", "contradiction", None),
]
_MULTI = [
 ("Which department handles leave administration and how many annual leave days are given?", "25 days", "multi_document", "2026-07-01"),
 ("What equipment and VPN rules apply to remote workers?", "VPN", "multi_document", None),
 ("Who approves production access and how often are access reviews performed?", "6 months", "multi_document", None),
]
_UNANSWERABLE = [
 ("What is the company stock ticker symbol?", None, "unanswerable", None),
 ("Who is the chief executive officer of the company?", None, "unanswerable", None),
 ("What is the office address in Tokyo?", None, "unanswerable", None),
 ("How many employees work in the marketing department in Berlin?", None, "unanswerable", None),
 ("What was the revenue in the third quarter?", None, "unanswerable", None),
]

def generate_benchmark(target=200) -> list[dict]:
    """Expand seed facts with paraphrase templates to reach the target size.
    Ground truth stays the expected evidence substring; unanswerable stay unanswerable."""
    seeds = _FACTS + _TEMPORAL + _COMPARISON + _CONTRADICTION + _MULTI + _UNANSWERABLE
    prefixes = ["", "According to company policy, ", "Please tell me: ",
                "Based on the documents, ", "In the knowledge base, ", "Answer with evidence: "]
    suffixes = ["", " Cite the source.", " Include the document version."]
    out, seen = [], set()
    for pre in prefixes:
        for suf in suffixes:
            for q, exp, cat, as_of in seeds:
                text = (pre + q[0].lower() + q[1:] if pre else q) + suf
                if text in seen: continue
                seen.add(text)
                out.append({"question": text, "expected": exp, "category": cat, "as_of": as_of})
                if len(out) >= target:
                    return out
    return out

def _metrics_for(results: list[dict]) -> dict:
    answerable = [r for r in results if r["expected"]]
    unans = [r for r in results if not r["expected"]]
    def avg(key, rows):
        vals = [r[key] for r in rows if r[key] is not None]
        return round(statistics.mean(vals), 4) if vals else None
    return {
        "questions": len(results),
        "context_recall": avg("recall", answerable),
        "context_precision": avg("precision", answerable),
        "faithfulness_proxy": avg("faithfulness", answerable),
        "citation_accuracy": avg("citation_accuracy", answerable),
        "answer_contains_expected_rate": avg("contains_expected", answerable),
        "abstention_accuracy": (round(statistics.mean([r["abstained"] for r in unans]), 4)
                                if unans else None),
        "mean_latency_ms": avg("latency_ms", results),
    }

def run_evaluation(engine, agents, benchmark=None, limit=None) -> dict:
    bench = benchmark or generate_benchmark(200)
    if limit: bench = bench[:limit]
    configs = {
        "basic_vector": lambda q, as_of: engine.dense(q, 8, engine._temporal_filter(engine.chunks, as_of=as_of)),
        "hybrid": lambda q, as_of: engine.retrieve(q, 8, as_of=as_of, rerank=False,
                    strategy={"name": "hybrid", "methods": ["dense", "bm25"], "temporal": False})[0],
        "hybrid_rerank": lambda q, as_of: engine.retrieve(q, 8, as_of=as_of, rerank=True,
                    strategy={"name": "hybrid+rerank", "methods": ["dense", "bm25"], "temporal": False})[0],
        "graph_augmented": lambda q, as_of: engine.retrieve(q, 8, as_of=as_of, rerank=True,
                    strategy={"name": "graph+hybrid", "methods": ["dense", "bm25", "graph"], "temporal": False})[0],
    }
    report = {"benchmark_size": len(bench),
              "categories": {}, "systems": {}, "failures": []}
    for b in bench:
        report["categories"][b["category"]] = report["categories"].get(b["category"], 0) + 1
    for name, fn in configs.items():
        results = []
        for b in bench:
            t = time.time()
            ev = fn(b["question"], b["as_of"])
            lat = (time.time() - t) * 1000
            texts = [r.chunk.text for r in ev]
            if b["expected"]:
                hits = [b["expected"].lower() in t_.lower() for t_ in texts]
                results.append({"expected": b["expected"],
                                "recall": 1.0 if any(hits) else 0.0,
                                "precision": round(sum(hits) / max(len(hits), 1), 4),
                                "faithfulness": None, "citation_accuracy": None,
                                "contains_expected": 1.0 if any(hits) else 0.0,
                                "abstained": 0, "latency_ms": lat})
                if not any(hits) and len(report["failures"]) < 20:
                    report["failures"].append({"system": name, "question": b["question"],
                                               "expected": b["expected"], "category": b["category"]})
            else:
                results.append({"expected": None, "recall": None, "precision": None,
                                "faithfulness": None, "citation_accuracy": None,
                                "contains_expected": None, "abstained": 0, "latency_ms": lat})
        report["systems"][name] = _metrics_for(results)
    # full agentic
    results = []
    for b in bench:
        t = time.time()
        st = agents.run(b["question"], as_of=b["as_of"])
        lat = (time.time() - t) * 1000
        texts = [r.chunk.text for r in st.evidence]
        if b["expected"]:
            hits = [b["expected"].lower() in t_.lower() for t_ in texts]
            faith = (sum(1 for c in st.claims if c.verified) / len(st.claims)) if st.claims else 0.0
            cite_acc = (sum(1 for c in st.claims if c.citations and c.citations[0].verified)
                        / len(st.claims)) if st.claims else 0.0
            results.append({"expected": b["expected"],
                            "recall": 1.0 if any(hits) else 0.0,
                            "precision": round(sum(hits) / max(len(hits), 1), 4),
                            "faithfulness": round(faith, 4),
                            "citation_accuracy": round(cite_acc, 4),
                            "contains_expected": 1.0 if b["expected"].lower() in st.answer.lower() else 0.0,
                            "abstained": int(st.abstained), "latency_ms": lat})
            if not any(hits) and len(report["failures"]) < 30:
                report["failures"].append({"system": "agentic", "question": b["question"],
                                           "expected": b["expected"], "category": b["category"]})
        else:
            results.append({"expected": None, "recall": None, "precision": None,
                            "faithfulness": None, "citation_accuracy": None,
                            "contains_expected": None, "abstained": int(st.abstained),
                            "latency_ms": lat})
    report["systems"]["agentic"] = _metrics_for(results)
    report["notes"] = ("Faithfulness = verified-claim ratio (proxy, not RAGAS). "
                       "Retrieval-only systems cannot abstain, so abstention_accuracy=0 for them by construction. "
                       "Benchmark generated from sample-corpus facts with paraphrase templates.")
    return report
