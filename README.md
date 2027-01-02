# EVIDENCEOS

**Autonomous, Self-Auditing, Temporal & Multimodal Agentic RAG Platform**

> Don't just retrieve information. Understand, verify, challenge, and continuously evolve knowledge.

EVIDENCEOS ingests multi-format documents with versioning and provenance, retrieves
evidence with hybrid (dense + BM25 + RRF) / graph / temporal strategies, reasons over
it with seven specialized agents, verifies every claim against its citations, detects
contradictions between sources and versions, self-corrects retrieval when evidence is
weak, and abstains instead of hallucinating.

**It runs end-to-end with zero external services and no API keys** (SQLite + local
embeddings + extractive grounded generation). Live adapters — **Groq LLM**,
**Sentence Transformers** embeddings, **Qdrant** vectors, **Neo4j** graph —
activate via environment variables with honest fallback (see
[Live adapters](#live-adapters-groq--sentence-transformers--qdrant--neo4j)).

**Public demo:** _placeholder — add your Hugging Face Space URL here after deploying_
(see [Deploy online](#deploy-online-public-demo)).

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
.venv/bin/python -m pytest tests -q         # 29 tests
.venv/bin/python -m evidenceos.cli eval     # 200-question benchmark, 5 systems compared
```

Docker (full live stack — API + Streamlit + **Qdrant + Neo4j** + Postgres/Redis):

```powershell
# Windows: install Docker Desktop first, then in PowerShell inside the folder:
docker compose up --build
# optional Groq: create a .env file with GROQ_API_KEY=... before starting
```

```bash
docker compose up --build   # Linux / macOS
```

Then open <http://localhost:8501>; Qdrant dashboard <http://localhost:6333/dashboard>,
Neo4j browser <http://localhost:7474> (neo4j / evidenceos). The API health endpoint
and the UI Settings page show which stores are actually live.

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
tests/        29 pytest tests
data/         sample corpus (multi-version policies + contradictions)
docs/         ARCHITECTURE.md, EVALUATION.md, evaluation_report.json
migrations/   migration notes (Alembic path for Postgres)
Dockerfile, docker-compose.yml, .env.example
```


## Live adapters: Groq + Sentence Transformers + Qdrant + Neo4j

All keys are **environment-only** — never commit them. Without any of these,
the local defaults run and the UI labels the mode honestly (extractive /
hashing / local stores).

### Groq LLM generation

1. Create a free key at <https://console.groq.com> → **API Keys** → Create API Key.
2. Set it and restart the API:

```powershell
$env:GROQ_API_KEY = "gsk_..."          # Windows PowerShell (current window)
python -m evidenceos.cli serve
```

```bash
GROQ_API_KEY=gsk_... .venv/bin/python -m evidenceos.cli serve   # Linux/macOS
```

Generation then uses Groq's OpenAI-compatible API
(`https://api.groq.com/openai/v1`), default model **`llama-3.3-70b-versatile`**
(override with `GROQ_MODEL`; fallbacks: `llama-3.1-8b-instant`,
`openai/gpt-oss-120b`, `openai/gpt-oss-20b` — check current IDs at
<https://console.groq.com/docs/models>). The model answers **only** from
retrieved evidence with inline citations, must reply `INSUFFICIENT_EVIDENCE`
when evidence is weak, and every claim still passes citation verification +
the critic gate. No key / API error → extractive fallback, labelled
`extractive (LLM fallback: ...)` in the answer badge and trace.

### Sentence Transformers embeddings

```bash
.venv/bin/pip install -r requirements-optional.txt   # torch CPU + sentence-transformers
EMBEDDER=sentence-transformers EMBEDDING_MODEL=all-MiniLM-L6-v2 \
  .venv/bin/python -m evidenceos.cli serve
```

First run downloads the model (~90 MB). **Reindex:** embeddings are rebuilt
from stored chunks on every API start / document change (`engine.refresh()`),
and a Qdrant collection with a mismatched dimension is recreated and
re-upserted automatically — so switching embedders needs no manual migration,
just restart. Keep `EMBEDDER=hashing` for the zero-install default.

### Qdrant + Neo4j (live stores)

`docker compose up --build` wires both automatically (`QDRANT_URL`,
`NEO4J_URI/USER/PASSWORD` are set for the api service; chunks are upserted
to Qdrant and entities/relationships synced to Neo4j on every refresh;
dense search and graph traversal then hit the live stores). For external
instances (e.g. Qdrant Cloud / Neo4j Aura) set the same variables plus
`QDRANT_API_KEY`. Any connection failure falls back to local stores and is
reported in `/health` + Settings — the app never crashes on a dead adapter.
For neural embeddings inside Docker:
`docker compose build --build-arg INSTALL_ST=1` and `EMBEDDER=sentence-transformers`.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | _(empty)_ | Groq LLM generation; empty = extractive |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Groq model ID |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Groq endpoint |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | _(empty)_ / `gpt-4o-mini` | Other OpenAI-compatible LLM (if no Groq key) |
| `EMBEDDER` | `hashing` | `hashing` \| `sentence-transformers` |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Sentence Transformers model |
| `QDRANT_URL` / `QDRANT_API_KEY` | _(empty)_ | Live vector store |
| `QDRANT_COLLECTION` | `evidenceos_chunks` | Qdrant collection name |
| `NEO4J_URI` / `NEO4J_USER` / `NEO4J_PASSWORD` | _(empty)_ / `neo4j` / _(empty)_ | Live graph store |
| `EVIDENCEOS_API_KEYS` | dev keys | `key:role` pairs (admin/reader) |
| `DATABASE_URL` | `sqlite:///./evidenceos.db` | Storage |

## Deploy online (public demo)

### Hugging Face Spaces (recommended, free)

1. Create an account at <https://huggingface.co>, then **New Space** →
   SDK: **Docker**, name e.g. `evidenceos`.
2. Push this repo to the Space (the Space is a git repo):
   `git remote add space https://huggingface.co/spaces/<you>/evidenceos`
   then copy `deploy/README_HF_SPACE.md` to the Space root as `README.md`
   and `Dockerfile.hf` to the Space root as `Dockerfile`, commit, push.
   (HF token: huggingface.co → Settings → Access Tokens → write token.)
3. In Space **Settings → Variables and secrets**, add secret
   `GROQ_API_KEY` (optional but recommended) and set
   `EVIDENCEOS_API_KEYS` to your own admin/reader keys.
4. The Space builds one container (FastAPI + Streamlit on port 7860,
   sample corpus seeded on boot). Demo works without a Groq key
   (extractive) and upgrades to Groq generation when the secret is set.
5. Put the Space URL in the **Public demo** line at the top of this README.

### Render (alternative)

`render.yaml` is included: Render → New → Blueprint → this repo, then set
`GROQ_API_KEY` and `EVIDENCEOS_API_KEYS` in the dashboard.

## Honest limitations

- Default embeddings are deterministic hashing-TF vectors, not a neural model;
  set `EMBEDDER=sentence-transformers` (+ optional install) for neural embeddings.
- Default generation is extractive (verbatim evidence sentences + citations);
  set `GROQ_API_KEY` for Groq LLM generation — claims still pass citation
  verification, and the generation mode is labelled on every answer.
- Agent orchestration is a typed state machine with LangGraph-compatible node/state
  contracts; `adapters.build_langgraph()` wraps nodes when langgraph is installed.
- Vector/graph stores are local by default; Qdrant/Neo4j go live via
  `docker compose up` or `QDRANT_URL`/`NEO4J_URI` (not load-tested).
- Images: metadata + table extraction only — **no OCR/vision claim**.
- Contradiction detection is rule-based (numeric/negation conflicts), not NLI.
- Faithfulness metric is a defined proxy, not RAGAS. Benchmark is synthetic-from-corpus.
- Not production-hardened: no load testing, no pen test; API-key auth only.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module design, DB schema,
agent workflow and risks, and [RESUME.md](RESUME.md) for verified resume bullets.
