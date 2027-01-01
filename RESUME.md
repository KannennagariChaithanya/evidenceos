# EVIDENCEOS — Resume bullets (verified claims only)

## Project line
**EVIDENCEOS — Autonomous, Self-Auditing, Temporal & Multimodal Agentic RAG Platform**
Python, FastAPI, Streamlit, SQLite/PostgreSQL schema, Docker

## Bullets (every number below is from an actual run in this repo)
- Built a modular Agentic RAG platform with 7 specialized agents (planner, retrieval,
  knowledge-graph, evidence-verification, contradiction-detection, answer-generation,
  critic) orchestrated as a typed state machine with self-correcting retrieval,
  failure classification, bounded retries and safe abstention on insufficient evidence.
- Implemented multi-strategy retrieval — dense vectors, BM25, Reciprocal Rank Fusion
  hybrid search, knowledge-graph multi-hop retrieval, temporal/as-of filtering and
  reranking — with adaptive per-query strategy selection recorded in execution traces.
- Built multi-format ingestion (PDF, DOCX, XLSX, CSV, HTML, Markdown, TXT) with
  content-hash deduplication, document versioning with supersession, effective-date
  tracking, 5 chunking strategies (recursive, semantic, parent-child, contextual,
  table-aware) and full source provenance per chunk.
- Implemented citation-grounded answer generation where every claim is verified against
  its cited passage, plus contradiction detection that distinguishes genuine conflicts
  from historical version changes while preserving both sources.
- Created a 200-question evaluation benchmark (factual, multi-document, temporal,
  comparison, contradiction, unanswerable) comparing 5 retrieval configurations;
  graph-augmented/agentic retrieval reached 1.00 context recall vs 0.95 basic vector,
  with 0.94 verified-claim (faithfulness proxy) and 0.80 abstention accuracy on
  unanswerable questions.
- Shipped FastAPI backend (API-key RBAC, rate limiting, audit log, prompt-injection
  guard), Streamlit UI (10 pages incl. retrieval inspector and contradiction explorer),
  Docker Compose stack (API, UI, Postgres, Redis, Qdrant, Neo4j) and 22 pytest tests.

## Interview talking points
- Why abstention matters: evidence-coverage threshold + critic verified-ratio gate;
  unanswerable questions abstain instead of hallucinating (0.80 measured).
- Temporal reasoning: effective_date ≠ upload time; as-of queries resolve the version
  valid on that date; latest-only mode for current policy.
- Contradiction vs historical change: same-file different-version conflicts are
  classified historical; cross-source conflicts stay unresolved with both citations.
- Evaluation honesty: benchmark generated from corpus facts; faithfulness is a defined
  proxy; retrieval-only baselines can't abstain — say this before they ask.
- Adapter design: core runs offline; SentenceTransformers/Qdrant/Neo4j/LangGraph/LLM
  plug in via env without changing agent contracts.

## Do NOT claim
- Production deployment, real users, or enterprise scale.
- Neural embeddings / cross-encoder / RAGAS / OCR / vision — adapters exist, defaults
  are hashing embeddings, lexical reranker, proxy metrics, table+metadata multimodal.
- LangGraph in the default path (state machine mirrors its contracts; wrapper provided).
- Benchmark numbers as real-world performance (synthetic-from-corpus benchmark).
