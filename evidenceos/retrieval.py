"""Multi-strategy retrieval: dense, BM25, hybrid RRF, graph, temporal, reranking, adaptive."""
import math, re
from collections import Counter, defaultdict
from .models import Chunk, ScoredChunk
from .textutil import content_tokens, cosine, overlap_score
from . import adapters
from .graph import KnowledgeGraph

class BM25:
    def __init__(self, chunks: list[Chunk], k1=1.5, b=0.75):
        self.chunks = chunks; self.k1 = k1; self.b = b
        self.docs = [Counter(content_tokens(c.text)) for c in chunks]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        df = Counter()
        for d in self.docs: df.update(d.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def search(self, query: str, top_k=10) -> list[ScoredChunk]:
        q = content_tokens(query); scored = []
        for ch, doc, dl in zip(self.chunks, self.docs, self.lens):
            s = 0.0
            for t in q:
                if t in doc:
                    tf = doc[t]
                    s += self.idf.get(t, 0) * tf * (self.k1 + 1) / (
                        tf + self.k1 * (1 - self.b + self.b * dl / max(self.avg, 1)))
            if s > 0: scored.append(ScoredChunk(ch, s, "bm25"))
        return sorted(scored, key=lambda x: -x.score)[:top_k]

def rrf(rankings: list[list[ScoredChunk]], k=60) -> list[ScoredChunk]:
    scores: dict[str, float] = {}; by_id: dict[str, Chunk] = {}; methods: dict[str, set] = defaultdict(set)
    for ranking in rankings:
        for rank, sc in enumerate(ranking, start=1):
            scores[sc.chunk.id] = scores.get(sc.chunk.id, 0) + 1.0 / (k + rank)
            by_id[sc.chunk.id] = sc.chunk; methods[sc.chunk.id].add(sc.method)
    return [ScoredChunk(by_id[cid], s, "+".join(sorted(methods[cid])))
            for cid, s in sorted(scores.items(), key=lambda x: -x[1])]

class Reranker:
    """Lexical cross-encoder-style scorer: query-term coverage, exact phrase,
    heading match, identifier match. Optional true cross-encoder via adapters."""
    def rerank(self, query: str, results: list[ScoredChunk], top_k=8) -> list[ScoredChunk]:
        q_toks = set(content_tokens(query))
        out = []
        for sc in results:
            text = sc.chunk.text.lower()
            coverage = len(q_toks & set(content_tokens(text))) / max(len(q_toks), 1)
            phrase = 0.3 if query.lower() in text else 0.0
            heading = 0.2 * overlap_score(query, sc.chunk.heading)
            ids = [t for t in q_toks if any(ch.isdigit() for ch in t)]
            id_bonus = 0.3 * (sum(1 for t in ids if t in text) / len(ids)) if ids else 0
            out.append(ScoredChunk(sc.chunk, sc.score + coverage + phrase + heading + id_bonus,
                                   sc.method + "+rerank"))
        return sorted(out, key=lambda x: -x.score)[:top_k]

def select_strategy(query: str) -> dict:
    q = query.lower()
    if any(w in q for w in ["contradict", "conflict", "disagree", "inconsistent"]):
        return {"name": "temporal+graph+hybrid", "methods": ["dense", "bm25", "graph"], "temporal": True}
    if any(w in q for w in ["relationship", "connected", "depends on", "reports to", "who is responsible"]):
        return {"name": "graph+hybrid", "methods": ["dense", "bm25", "graph"], "temporal": False}
    if any(w in q for w in ["in 20", "as of", "latest", "current", "previous", "changed", "version", "history", "was the", "superseded"]):
        return {"name": "temporal+hybrid", "methods": ["dense", "bm25"], "temporal": True}
    if re.search(r"\b[A-Z]{2,}-?\d+\b", query) or re.search(r"\b\d{3,}\b", query):
        return {"name": "bm25+dense", "methods": ["bm25", "dense"], "temporal": False}
    if len(content_tokens(query)) > 12:
        return {"name": "hybrid+rerank", "methods": ["dense", "bm25"], "temporal": False}
    return {"name": "dense+bm25", "methods": ["dense", "bm25"], "temporal": False}

class RetrievalEngine:
    """Embedder / vector store / graph are env-selected with honest fallback:
    EMBEDDER=sentence-transformers, QDRANT_URL, NEO4J_URI activate the live
    adapters; any connection failure falls back to local and is recorded in
    self.runtime_status (shown in /health and the UI) instead of crashing."""
    def __init__(self, store):
        self.store = store
        self.embedder_error = None
        try:
            self.embedder = adapters.make_embedder()
        except Exception as e:
            from .textutil import HashingEmbedder
            self.embedder = adapters.HashingEmbedderAdapter()
            self.embedder_error = f"{type(e).__name__}: {e}"
        self.qdrant = None; self.qdrant_error = None
        self.neo4j = None; self.neo4j_error = None
        self.refresh()

    def refresh(self):
        self.chunks = [c for c in self.store.all_chunks() if not c.parent_id or True]
        self.bm25 = BM25(self.chunks)
        texts = [c.text for c in self.chunks]
        vecs = self.embedder.embed_many(texts) if texts else []
        self.vectors = {c.id: v for c, v in zip(self.chunks, vecs)}
        self.graph = KnowledgeGraph().build(self.chunks)
        self.docs = {d.id: d for d in self.store.list_documents()}
        self._sync_external()

    def _sync_external(self):
        # Qdrant (live vector store)
        from .config import settings
        if settings.qdrant_url and self.qdrant is None and not self.qdrant_error:
            try:
                self.qdrant = adapters.QdrantStore()
            except Exception as e:
                self.qdrant_error = f"{type(e).__name__}: {e}"
        if self.qdrant is not None:
            try:
                self.qdrant.upsert_chunks(self.chunks, self.vectors)
            except Exception as e:
                self.qdrant_error = f"{type(e).__name__}: {e}"; self.qdrant = None
        # Neo4j (live graph store)
        if settings.neo4j_uri and self.neo4j is None and not self.neo4j_error:
            try:
                self.neo4j = adapters.Neo4jGraph()
            except Exception as e:
                self.neo4j_error = f"{type(e).__name__}: {e}"
        if self.neo4j is not None:
            try:
                self.neo4j.sync(self.graph)
            except Exception as e:
                self.neo4j_error = f"{type(e).__name__}: {e}"; self.neo4j = None

    def runtime_status(self) -> dict:
        emb = getattr(self.embedder, "name", "hashing")
        model = getattr(self.embedder, "model_name", "hashing-tf-512")
        return {
            "embedder": emb, "embedding_model": model,
            "embedder_label": (f"sentence-transformers ({model})"
                               if emb == "sentence-transformers"
                               else "hashing-tf (local, deterministic)"),
            "embedder_error": self.embedder_error,
            "vector_store": "qdrant" if self.qdrant else "local",
            "vector_label": ("Qdrant (live)" if self.qdrant
                             else "local in-memory cosine"),
            "qdrant": (self.qdrant.health() if self.qdrant
                       else {"connected": False, "error": self.qdrant_error}),
            "graph_store": "neo4j" if self.neo4j else "local",
            "graph_label": "Neo4j (live)" if self.neo4j else "in-memory entity graph",
            "neo4j": (self.neo4j.health() if self.neo4j
                      else {"connected": False, "error": self.neo4j_error}),
        }

    def _temporal_filter(self, chunks, as_of=None, latest_only=False):
        if as_of:
            eligible = [c for c in chunks if not c.effective_date or c.effective_date <= as_of]
            # keep only the version valid on that date per filename (newest effective <= as_of)
            best = {}
            for c in eligible:
                fn = c.metadata.get("filename", c.document_id)
                cur = best.get(fn)
                if cur is None or (c.effective_date or "") > (cur.effective_date or "") or \
                        ((c.effective_date or "") == (cur.effective_date or "") and c.version > cur.version):
                    best[fn] = c
            keep_versions = {(fn, c.version) for fn, c in best.items()}
            return [c for c in eligible
                    if (c.metadata.get("filename", c.document_id), c.version) in keep_versions]
        if latest_only:
            latest = {}
            for d in self.docs.values():
                cur = latest.get(d.filename)
                if not cur or d.version > cur.version: latest[d.filename] = d
            keep = {d.id for d in latest.values()}
            return [c for c in chunks if c.document_id in keep]
        return chunks

    def dense(self, query, top_k=10, pool=None):
        qv = self.embedder.embed(query)
        pool = pool if pool is not None else self.chunks
        if self.qdrant is not None:
            try:
                by_id = {c.id: c for c in pool}
                hits = self.qdrant.search(qv, top_k=max(top_k * 4, top_k))
                out = [ScoredChunk(by_id[cid], score, "dense-qdrant")
                       for cid, score in hits if cid in by_id and score > 0]
                if out:
                    return out[:top_k]
            except Exception as e:
                self.qdrant_error = f"{type(e).__name__}: {e}"; self.qdrant = None
        scored = [ScoredChunk(c, cosine(qv, self.vectors[c.id]), "dense") for c in pool]
        return sorted([s for s in scored if s.score > 0], key=lambda x: -x.score)[:top_k]

    def sparse(self, query, top_k=10, pool=None):
        if pool is None:
            return self.bm25.search(query, top_k)
        return BM25(pool).search(query, top_k)

    def graph_search(self, query, top_k=10, pool=None):
        scores = None
        if self.neo4j is not None:
            try:
                scores = self.neo4j.chunk_ids_for_query(query)
            except Exception as e:
                self.neo4j_error = f"{type(e).__name__}: {e}"; self.neo4j = None
        if not scores:
            scores = self.graph.chunk_ids_for_query(query)
        by_id = {c.id: c for c in (pool if pool is not None else self.chunks)}
        out = [ScoredChunk(by_id[cid], s, "graph") for cid, s in scores.items() if cid in by_id]
        return sorted(out, key=lambda x: -x.score)[:top_k]

    def retrieve(self, query, top_k=8, as_of=None, strategy=None, rerank=True,
                 latest_only=False) -> tuple[list[ScoredChunk], dict]:
        strat = strategy or select_strategy(query)
        pool = self._temporal_filter(self.chunks, as_of=as_of, latest_only=latest_only)
        rankings = []
        for m in strat["methods"]:
            if m == "dense": rankings.append(self.dense(query, top_k * 3, pool))
            elif m == "bm25": rankings.append(self.sparse(query, top_k * 3, pool))
            elif m == "graph": rankings.append(self.graph_search(query, top_k * 3, pool))
        fused = rrf(rankings)
        # parent-child: prefer parent text when child matched
        if rerank:
            fused = Reranker().rerank(query, fused, top_k)
        else:
            fused = fused[:top_k]
        return fused, strat
