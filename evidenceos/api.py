"""FastAPI application: auth (API key + roles), rate limiting, validation, audit."""
import json, logging, time
from collections import defaultdict, deque
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from .config import settings
from .store import Store
from .retrieval import RetrievalEngine
from .agents import Agents, state_to_dict
from .ingestion import ingest, IngestionError, SUPPORTED
from .verification import verify_claim, detect_contradictions
from .temporal import version_status, diff_versions
from .evaluation import run_evaluation, generate_benchmark
from .sample_data import seed_sample_corpus
from . import adapters

logging.basicConfig(level=logging.INFO, format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":"%(message)s"}')
log = logging.getLogger("evidenceos")

store = Store(settings.database_url)
engine = RetrievalEngine(store)
agents = Agents(engine, store)
app = FastAPI(title="EVIDENCEOS", version="1.0.0",
              description="Autonomous, Self-Auditing, Temporal & Multimodal Agentic RAG Platform")

_hits: dict[str, deque] = defaultdict(deque)

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    key = request.headers.get("x-api-key", request.client.host if request.client else "anon")
    now = time.time(); dq = _hits[key]
    while dq and dq[0] < now - 60: dq.popleft()
    if len(dq) >= settings.rate_limit_per_minute:
        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
    dq.append(now)
    return await call_next(request)

def auth(x_api_key: str = Header(default=""), role: str = "reader") -> str:
    roles = settings.key_roles()
    user_role = roles.get(x_api_key)
    if not user_role:
        raise HTTPException(401, "Invalid or missing API key (X-API-Key header)")
    if role == "admin" and user_role != "admin":
        raise HTTPException(403, "Admin role required")
    return user_role

class QueryIn(BaseModel):
    query: str
    as_of: str | None = None

class VerifyIn(BaseModel):
    claim: str
    query: str | None = None

class EvalIn(BaseModel):
    limit: int | None = None

@app.get("/health")
def health():
    return {"status": "ok", "documents": len(store.list_documents()),
            "chunks": len(engine.chunks), "graph": engine.graph.stats(),
            "adapters": adapters.adapter_status(engine.runtime_status())}

@app.post("/documents/upload")
async def upload(file: UploadFile = File(...), effective_date: str = Form(default=""),
                 strategy: str = Form(default="recursive"), authority: float = Form(default=0.5),
                 x_api_key: str = Header(default="")):
    role = auth(x_api_key, "admin")
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in SUPPORTED:
        raise HTTPException(415, f"Unsupported file type {ext}")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB limit")
    try:
        result = ingest(store, file.filename, data, effective_date=effective_date or None,
                        authority=authority, strategy=strategy)
    except IngestionError as e:
        raise HTTPException(422, str(e))
    engine.refresh()
    store.audit("upload", role, file.filename)
    return result

@app.get("/documents")
def list_documents(x_api_key: str = Header(default="")):
    auth(x_api_key)
    counts: dict[str, int] = {}
    for c in store.all_chunks():
        counts[c.document_id] = counts.get(c.document_id, 0) + 1
    return [{**d.to_dict(), "chunk_count": counts.get(d.id, 0)}
            for d in store.list_documents()]

@app.delete("/documents/{doc_id}")
def delete_document(doc_id: str, x_api_key: str = Header(default="")):
    role = auth(x_api_key, "admin")
    if not store.delete_document(doc_id):
        raise HTTPException(404, "Document not found")
    engine.refresh(); store.audit("delete", role, doc_id)
    return {"deleted": doc_id}

@app.get("/documents/{filename}/versions")
def versions(filename: str, x_api_key: str = Header(default="")):
    auth(x_api_key)
    vs = version_status(store, filename)
    if not vs: raise HTTPException(404, "No versions for that filename")
    return vs

@app.get("/documents/{filename}/diff")
def diff(filename: str, v_from: int, v_to: int, x_api_key: str = Header(default="")):
    auth(x_api_key)
    try:
        return diff_versions(store, filename, v_from, v_to)
    except ValueError as e:
        raise HTTPException(404, str(e))

@app.post("/query")
def query(body: QueryIn, x_api_key: str = Header(default="")):
    auth(x_api_key)
    if not body.query.strip():
        raise HTTPException(422, "Query must not be empty")
    st = agents.run(body.query, as_of=body.as_of)
    payload = state_to_dict(st)
    trace_id = store.save_trace(body.query, payload)
    payload["trace_id"] = trace_id
    log.info(json.dumps({"event": "query", "strategy": st.strategy,
                         "abstained": st.abstained, "retries": st.retries}))
    return payload

@app.post("/retrieval/inspect")
def inspect(body: QueryIn, x_api_key: str = Header(default="")):
    auth(x_api_key)
    results, strat = engine.retrieve(body.query, top_k=10, as_of=body.as_of)
    return {"strategy": strat, "results": [r.to_dict() for r in results]}

@app.post("/citations/verify")
def verify(body: VerifyIn, x_api_key: str = Header(default="")):
    auth(x_api_key)
    evidence, _ = engine.retrieve(body.query or body.claim, top_k=8)
    return verify_claim(body.claim, evidence)

@app.get("/contradictions")
def contradictions(x_api_key: str = Header(default="")):
    auth(x_api_key)
    reports = detect_contradictions(engine.chunks, engine.docs)
    cid = store.save_contradictions(reports)
    return {"report_id": cid, "count": len(reports), "reports": reports}

@app.post("/evaluation/run")
def evaluation_run(body: EvalIn, x_api_key: str = Header(default="")):
    role = auth(x_api_key, "admin")
    report = run_evaluation(engine, agents, limit=body.limit)
    eid = store.save_evaluation(report)
    store.audit("evaluation", role, eid)
    return {"evaluation_id": eid, **report}

@app.get("/evaluation/latest")
def evaluation_latest(x_api_key: str = Header(default="")):
    auth(x_api_key)
    latest = store.latest_evaluation()
    if not latest: raise HTTPException(404, "No evaluation run yet")
    return latest

@app.get("/evaluation/benchmark")
def benchmark(x_api_key: str = Header(default="")):
    auth(x_api_key)
    bench = generate_benchmark(200)
    return {"size": len(bench), "sample": bench[:10]}

@app.post("/seed")
def seed(x_api_key: str = Header(default="")):
    role = auth(x_api_key, "admin")
    results = seed_sample_corpus(store)
    engine.refresh(); store.audit("seed", role, "")
    return {"seeded": len(results), "documents": len(store.list_documents()),
            "chunks": len(engine.chunks)}

@app.get("/traces")
def traces(limit: int = 20, x_api_key: str = Header(default="")):
    auth(x_api_key)
    return {"traces": store.list_traces(limit)}

@app.get("/traces/{trace_id}")
def trace(trace_id: str, x_api_key: str = Header(default="")):
    auth(x_api_key)
    t = store.get_trace(trace_id)
    if not t: raise HTTPException(404, "Trace not found")
    return t
