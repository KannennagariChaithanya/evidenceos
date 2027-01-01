"""SQLite persistence (default) — schema mirrors the Postgres design in docs/ARCHITECTURE.md.
DATABASE_URL=postgresql://... is accepted in config for deployment; the local engine
uses SQLite so the system runs with zero external services. Tables: documents, chunks,
queries/traces, contradictions, evaluations, audit_log."""
import json, sqlite3, threading, uuid, datetime, os
from .models import Document, Chunk

def _now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()

class Store:
    def __init__(self, path: str = "evidenceos.db"):
        if path.startswith("sqlite:///"):
            path = path[len("sqlite:///"):]
        self.path = path
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._migrate()

    def _migrate(self):
        with self._lock:
            self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS documents(
              id TEXT PRIMARY KEY, filename TEXT, doc_type TEXT, version INT, source TEXT,
              content_hash TEXT, status TEXT, effective_date TEXT, created_at TEXT,
              uploaded_at TEXT, supersedes TEXT, authority REAL, metadata TEXT);
            CREATE INDEX IF NOT EXISTS idx_doc_hash ON documents(content_hash);
            CREATE INDEX IF NOT EXISTS idx_doc_name ON documents(filename);
            CREATE TABLE IF NOT EXISTS chunks(
              id TEXT PRIMARY KEY, document_id TEXT, text TEXT, version INT, page INT,
              heading TEXT, parent_id TEXT, strategy TEXT, effective_date TEXT, metadata TEXT);
            CREATE INDEX IF NOT EXISTS idx_chunk_doc ON chunks(document_id);
            CREATE TABLE IF NOT EXISTS traces(id TEXT PRIMARY KEY, query TEXT, payload TEXT, created_at TEXT);
            CREATE TABLE IF NOT EXISTS contradictions(id TEXT PRIMARY KEY, payload TEXT, created_at TEXT);
            CREATE TABLE IF NOT EXISTS evaluations(id TEXT PRIMARY KEY, payload TEXT, created_at TEXT);
            CREATE TABLE IF NOT EXISTS audit_log(id TEXT PRIMARY KEY, action TEXT, actor TEXT, detail TEXT, created_at TEXT);
            """)
            self.conn.commit()

    # documents -------------------------------------------------------------
    def find_by_hash(self, h: str):
        r = self.conn.execute("SELECT * FROM documents WHERE content_hash=?", (h,)).fetchone()
        return self._doc(r) if r else None

    def latest_version(self, filename: str):
        r = self.conn.execute(
            "SELECT * FROM documents WHERE filename=? ORDER BY version DESC LIMIT 1", (filename,)).fetchone()
        return self._doc(r) if r else None

    def add_document(self, doc: Document, chunks: list[Chunk]):
        with self._lock:
            self.conn.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (doc.id, doc.filename, doc.doc_type, doc.version, doc.source, doc.content_hash,
                 doc.status, doc.effective_date, doc.created_at, doc.uploaded_at, doc.supersedes,
                 doc.authority, json.dumps(doc.metadata)))
            self.conn.executemany("INSERT OR REPLACE INTO chunks VALUES (?,?,?,?,?,?,?,?,?,?)",
                [(c.id, c.document_id, c.text, c.version, c.page, c.heading, c.parent_id,
                  c.strategy, c.effective_date, json.dumps(c.metadata)) for c in chunks])
            self.conn.commit()

    def _doc(self, r) -> Document:
        d = dict(r); d["metadata"] = json.loads(d["metadata"] or "{}")
        return Document(**d)

    def get_document(self, doc_id: str):
        r = self.conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        return self._doc(r) if r else None

    def list_documents(self) -> list[Document]:
        return [self._doc(r) for r in self.conn.execute(
            "SELECT * FROM documents ORDER BY filename, version").fetchall()]

    def versions(self, filename: str) -> list[Document]:
        return [self._doc(r) for r in self.conn.execute(
            "SELECT * FROM documents WHERE filename=? ORDER BY version", (filename,)).fetchall()]

    def delete_document(self, doc_id: str) -> bool:
        with self._lock:
            cur = self.conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
            self.conn.execute("DELETE FROM chunks WHERE document_id=?", (doc_id,))
            self.conn.commit()
            return cur.rowcount > 0

    def all_chunks(self) -> list[Chunk]:
        out = []
        for r in self.conn.execute("SELECT * FROM chunks").fetchall():
            d = dict(r); d["metadata"] = json.loads(d["metadata"] or "{}")
            out.append(Chunk(**d))
        return out

    def chunks_for(self, doc_id: str) -> list[Chunk]:
        out = []
        for r in self.conn.execute("SELECT * FROM chunks WHERE document_id=?", (doc_id,)).fetchall():
            d = dict(r); d["metadata"] = json.loads(d["metadata"] or "{}")
            out.append(Chunk(**d))
        return out

    # traces / reports --------------------------------------------------------
    def save_trace(self, query: str, payload: dict) -> str:
        tid = uuid.uuid4().hex[:16]
        with self._lock:
            self.conn.execute("INSERT INTO traces VALUES (?,?,?,?)",
                              (tid, query, json.dumps(payload, default=str), _now()))
            self.conn.commit()
        return tid

    def get_trace(self, tid: str):
        r = self.conn.execute("SELECT payload FROM traces WHERE id=?", (tid,)).fetchone()
        return json.loads(r[0]) if r else None

    def list_traces(self, limit: int = 20) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, query, payload, created_at FROM traces ORDER BY created_at DESC LIMIT ?",
            (max(1, min(limit, 100)),)).fetchall()
        out = []
        for tid, query, payload, created_at in rows:
            try:
                p = json.loads(payload)
            except Exception:
                p = {}
            out.append({"id": tid, "query": query, "created_at": created_at,
                        "strategy": p.get("strategy", ""), "abstained": bool(p.get("abstained")),
                        "retries": p.get("retries", 0),
                        "steps": len(p.get("trace") or [])})
        return out

    def save_contradictions(self, reports: list) -> str:
        cid = uuid.uuid4().hex[:16]
        with self._lock:
            self.conn.execute("INSERT INTO contradictions VALUES (?,?,?)",
                              (cid, json.dumps(reports, default=str), _now()))
            self.conn.commit()
        return cid

    def save_evaluation(self, payload: dict) -> str:
        eid = uuid.uuid4().hex[:16]
        with self._lock:
            self.conn.execute("INSERT INTO evaluations VALUES (?,?,?)",
                              (eid, json.dumps(payload, default=str), _now()))
            self.conn.commit()
        return eid

    def latest_evaluation(self):
        r = self.conn.execute("SELECT payload FROM evaluations ORDER BY created_at DESC LIMIT 1").fetchone()
        return json.loads(r[0]) if r else None

    def audit(self, action: str, actor: str, detail: str = ""):
        with self._lock:
            self.conn.execute("INSERT INTO audit_log VALUES (?,?,?,?,?)",
                              (uuid.uuid4().hex[:16], action, actor, detail[:500], _now()))
            self.conn.commit()
