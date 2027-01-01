# EVIDENCEOS Architecture

## Modules (15 from master prompt → implementation)
| Module | Implementation |
|---|---|
| A Ingestion | `ingestion.py` — PDF/DOCX/XLSX/CSV/HTML/MD/TXT/image-metadata, hash dedupe, versioning |
| B Document understanding | parsers extract headings/tables/pages/images with provenance (`Segment`) |
| C Chunking | `chunking.py` — recursive, semantic, parent-child, contextual, table-aware + compare API |
| D Retrieval | `retrieval.py` — dense, BM25, RRF hybrid, graph, temporal, reranker, adaptive selection |
| E Knowledge graph | `graph.py` — entity/relation extraction, co-occurrence + typed relations, 2-hop traversal |
| F Agentic reasoning | `agents.py` — 7 agents, typed `AgentState`, structured trace |
| G Temporal | `temporal.py` — validity status, as-of resolution, version diff |
| H Evidence verification | `verification.py` — claim support scoring, citation validation |
| I Contradiction | numeric/negation conflict detection, genuine vs historical classification |
| J Answer generation | extractive grounded + optional OpenAI-compatible LLM, citations on every claim |
| K Self-correction | failure classification → reformulate → broaden strategy → retry (max 2) → abstain |
| L Multimodal | table extraction (CSV/XLSX/HTML/PDF), image metadata; no OCR/vision claim |
| M Evaluation | `evaluation.py` — 200-question generated benchmark, 5 systems, real metrics |
| N Observability | structured JSON logs, per-query trace store, audit log |
| O API/UI | FastAPI (RBAC, rate limit) + Streamlit (10 pages) |

## Agent workflow
Planner (complexity, sub-queries, strategy) → Retrieval (adaptive: definition→dense+BM25,
identifier→BM25+dense, relationship→graph+hybrid, historical→temporal+hybrid,
contradiction→temporal+graph+hybrid) → Graph (if needed) → Evidence Verification
(coverage threshold) → [insufficient → classify failure → reformulate → retry ≤2 →
abstain] → Contradiction → Generation (claims + citations) → Critic (verified-claim
ratio ≥0.5 or retry/abstain). Every step logged with duration into the trace.

## Database schema (SQLite local; same shape for Postgres)
- `documents(id, filename, doc_type, version, source, content_hash, status,
  effective_date, created_at, uploaded_at, supersedes, authority, metadata)`
- `chunks(id, document_id, text, version, page, heading, parent_id, strategy,
  effective_date, metadata)`
- `traces(id, query, payload, created_at)` · `contradictions(id, payload, created_at)`
- `evaluations(id, payload, created_at)` · `audit_log(id, action, actor, detail, created_at)`
Vectors: local cosine store (Qdrant adapter optional). Graph: in-memory (Neo4j optional).
Cache/queue: Redis in compose for deployment; not required locally.

## Security
API-key auth with admin/reader roles, rate limiting, file type/size validation,
document text treated as untrusted data (injection-like lines stripped from generation
evidence and flagged in trace), audit logging, env-based secrets, no keys in logs.

## Risks / trade-offs
- Hashing embeddings weaker than neural models on paraphrase-heavy corpora → adapter path.
- Rule-based contradiction detection misses subtle semantic conflicts → NLI model is the upgrade.
- Extractive answers are safe but terse → LLM adapter with post-verification.
- Single-node SQLite limits concurrency → Postgres schema + compose provided.
- Synthetic benchmark overstates real-world recall → replace with human-labelled set for production claims.
