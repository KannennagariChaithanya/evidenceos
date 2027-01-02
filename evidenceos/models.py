from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

@dataclass
class Segment:
    text: str
    heading: str = ""
    page: Optional[int] = None
    kind: str = "text"  # text|table|image
    metadata: dict = field(default_factory=dict)

@dataclass
class Document:
    id: str
    filename: str
    doc_type: str
    version: int
    source: str = "upload"
    content_hash: str = ""
    status: str = "processed"
    effective_date: Optional[str] = None
    created_at: Optional[str] = None
    uploaded_at: str = ""
    supersedes: Optional[str] = None
    authority: float = 0.5
    metadata: dict = field(default_factory=dict)
    def to_dict(self): return asdict(self)

@dataclass
class Chunk:
    id: str
    document_id: str
    text: str
    version: int = 1
    page: Optional[int] = None
    heading: str = ""
    parent_id: Optional[str] = None
    strategy: str = "recursive"
    effective_date: Optional[str] = None
    metadata: dict = field(default_factory=dict)
    def to_dict(self): return asdict(self)

@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float
    method: str = ""
    def to_dict(self):
        d = self.chunk.to_dict(); d["score"] = round(self.score, 6); d["method"] = self.method; return d

@dataclass
class Citation:
    document_id: str
    document_name: str
    version: int
    page: Optional[int]
    section: str
    passage: str
    chunk_id: str
    verified: bool = False
    support_score: float = 0.0
    def to_dict(self): return asdict(self)

@dataclass
class Claim:
    text: str
    citations: list = field(default_factory=list)
    verified: bool = False
    def to_dict(self):
        return {"text": self.text, "verified": self.verified,
                "citations": [c.to_dict() if hasattr(c, "to_dict") else c for c in self.citations]}

@dataclass
class AgentState:
    query: str
    as_of: Optional[str] = None
    plan: dict = field(default_factory=dict)
    strategy: str = ""
    evidence: list = field(default_factory=list)       # ScoredChunk
    graph_context: dict = field(default_factory=dict)
    verification: dict = field(default_factory=dict)
    contradictions: list = field(default_factory=list)
    claims: list = field(default_factory=list)          # Claim
    answer: str = ""
    abstained: bool = False
    critic: dict = field(default_factory=dict)
    retries: int = 0
    failure_class: Optional[str] = None
    generation_mode: str = "extractive"
    trace: list = field(default_factory=list)
    def log(self, agent: str, action: str, detail: Any = None, ms: float = 0.0):
        self.trace.append({"agent": agent, "action": action, "detail": detail, "duration_ms": round(ms, 2)})
