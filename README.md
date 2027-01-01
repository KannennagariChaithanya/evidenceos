# EVIDENCEOS

**Autonomous, Self-Auditing, Temporal & Multimodal Agentic RAG Platform**

> Don't just retrieve information. Understand, verify, challenge, and continuously evolve knowledge.

EVIDENCEOS ingests multi-format documents with versioning and provenance, retrieves
evidence with hybrid (dense + BM25 + RRF) / graph / temporal strategies, reasons over
it with seven specialized agents, verifies every claim against its citations, detects
contradictions between sources and versions, self-corrects retrieval when evidence is
weak, and abstains instead of hallucinating.

**It runs end-to-end with zero external services and no API keys** (SQLite + local
embeddings + extractive grounded generation). Optional adapters for
SentenceTransformers, Qdrant, Neo4j, LangGraph and OpenAI-compatible LLMs are included
and activate via environment variables — see [Honest limitations](#honest-limitations).

## Architecture

```mermaid
flowchart LR
    U[User / Streamlit UI] --> API[FastAPI + API-key RBAC + rate limit]
    API --> ING[Ingestion: PDF DOCX XLSX CSV HTML MD TXT]
    ING --> CH[Chunking: recursive/semantic/parent-child/contextual/table-aware]
    CH --> DB[(SQLite / Postgres schema)]
    CH --> VEC[Dense vectors]
    CH --> BM[BM25 index]
    CH --> KG[Knowledge graph]
    API --> PL[Planner Agent]
    PL --> RET[Retrieval Agent: adaptive strategy]
    RET --> VEC & BM & KG
    RET --> VER[Evidence Verification]
    VER -->|insufficient| SC[Self-correction: reformulate + retry]
    SC --> RET
    VER -->|sufficient| CON[Contradiction Agent]
    CON --> GEN[Answer Generation + citations]
    GEN --> CR[Critic Agent]
    CR -->|reject| SC
    CR -->|approve / abstain| U
    API --> EVAL[Evaluation: 200-question benchmark]
    API --> TRACE[Trace store + structured logs]
```

## Quick start

### One click

- **Windows:** double-click **`run_windows.bat`** (creates the venv, installs
  dependencies, seeds the sample corpus, starts API + interface).
- **Linux / macOS:** `./run_linux.sh`

Then open the interface at <http://localhost:8501> (API docs at
<http://localhost:8000/docs>).

### Windows (manual, PowerShell)

Install Python 3.10+ from <https://www.python.org/downloads/> and tick
**"Add python.exe to PATH"**. Then, inside the project folder, run these
**one command at a time** (old PowerShell does not support `&&`, and Windows
uses `.venv\Scripts\`, not `.venv/bin/`):

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m evidenceos.cli seed
python -m evidenceos.cli serve
```

Leave that window running, open a **second** PowerShell window in the same
folder, and start the interface:

```powershell
.venv\Scripts\activate
streamlit run frontend\streamlit_app.py
```

Open <http://localhost:8501>. In **Intelligent Chat**, try
"What is the latest remote work policy?" — greetings like "hi" get a friendly
intro; document questions get cited, verified answers or an honest abstention.

### Linux / macOS (manual)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m evidenceos.cli seed     # load sample corpus (13 docs, 75 chunks)
.venv/bin/python -m evidenceos.cli demo     # 5 demo scenarios
.venv/bin/python -m evidenceos.cli serve    # API on :8000, docs at /docs
.venv/bin/streamlit run frontend/streamlit_app.py
.venv/bin/python -m pytest tests -q         # 23 tests
.venv/bin/python -m evidenceos.cli eval     # 200-question benchmark, 5 systems compared
```

Docker: `docker compose up` (api, streamlit, postgres, redis, qdrant, neo4j).

Default dev keys: `dev-admin-key` (admin), `dev-reader-key` (reader) — override with
`EVIDENCEOS_API_KEYS` (see `.env.example`).

## Demo scenarios (sample corpus)

| Question | What it proves |
|---|---|
| "What is the latest remote work policy for Engineering days?" | Temporal latest-version retrieval → **4 days/week [remote_work_policy.md v3]** |
| "How many days could Engineering work remotely in 2025?" (`as_of=2025-06-01`) | As-of retrieval → **2 days/week [v1]** |
| "Is there a contradiction about password length…?" | Contradiction detection: 12 vs 8 characters, both sources preserved |
| "What changed in annual leave between versions?" | Version-aware evidence (20 → 25 days) + diff endpoint |
| "Who is the CEO?" | **Safe abstention** after self-correction retries |

## API

`GET /health` · `POST /documents/upload` · `GET /documents` · `DELETE /documents/{id}` ·
`GET /documents/{filename}/versions` · `GET /documents/{filename}/diff?v_from=&v_to=` ·
`POST /query` · `POST /retrieval/inspect` · `POST /citations/verify` ·
`GET /contradictions` · `POST /evaluation/run` · `GET /evaluation/latest` ·
`POST /seed` · `GET /traces` · `GET /traces/{id}` — interactive docs at `/docs`.

## Evaluation (actual run, 200 questions)

Full report: [docs/EVALUATION.md](docs/EVALUATION.md)

| System | Context Recall | Precision | Faithfulness* | Citation Acc. | Abstention | Latency |
|---|---|---|---|---|---|---|
| Basic vector | 0.954 | 0.150 | — | — | 0 | 0.43 ms |
| Hybrid (RRF) | 0.971 | 0.152 | — | — | 0 | 1.46 ms |
| Hybrid + rerank | 0.989 | 0.155 | — | — | 0 | 2.07 ms |
| Graph-augmented | **1.000** | 0.153 | — | — | 0 | 2.85 ms |
| **Agentic (full)** | **1.000** | **0.156** | **0.943** | **0.943** | **0.80** | 17.6 ms |

*Verified-claim ratio (defined proxy, not RAGAS). Benchmark generated from sample-corpus
facts with paraphrase templates; ground truth = expected evidence passage.

## Project structure

```
evidenceos/   config, models, store (SQLite), ingestion, chunking, retrieval,
              graph, verification, temporal, agents, evaluation, adapters, api, cli
frontend/     Streamlit UI (10 pages, dark premium theme, chat + citation cards)
tests/        23 pytest tests
data/         sample corpus (multi-version policies + contradictions)
docs/         ARCHITECTURE.md, EVALUATION.md, evaluation_report.json
migrations/   migration notes (Alembic path for Postgres)
Dockerfile, docker-compose.yml, .env.example
```

## Honest limitations

- Default embeddings are deterministic hashing-TF vectors, not a neural model;
  SentenceTransformers adapter included (`EMBEDDING_MODEL` + optional install).
- Default generation is extractive (verbatim evidence sentences + citations);
  set `OPENAI_API_KEY` for LLM generation — claims still pass citation verification.
- Agent orchestration is a typed state machine with LangGraph-compatible node/state
  contracts; `adapters.build_langgraph()` wraps nodes when langgraph is installed.
- Vector/graph stores are local by default; Qdrant/Neo4j adapters + compose services
  are provided but not required (and not load-tested).
- Images: metadata + table extraction only — **no OCR/vision claim**.
- Contradiction detection is rule-based (numeric/negation conflicts), not NLI.
- Faithfulness metric is a defined proxy, not RAGAS. Benchmark is synthetic-from-corpus.
- Not production-hardened: no load testing, no pen test; API-key auth only.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module design, DB schema,
agent workflow and risks, and [RESUME.md](RESUME.md) for verified resume bullets.
