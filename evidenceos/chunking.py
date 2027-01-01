"""Five chunking strategies: recursive, semantic, parent-child, contextual, table-aware."""
import uuid
from .models import Chunk, Segment, Document
from .textutil import sentences, HashingEmbedder, cosine

STRATEGIES = ["recursive", "semantic", "parent_child", "contextual", "table_aware"]

def _mk(doc, text, seg, strategy, parent_id=None):
    return Chunk(id=uuid.uuid4().hex[:16], document_id=doc.id, text=text.strip(),
                 version=doc.version, page=seg.page if seg else None,
                 heading=seg.heading if seg else "", parent_id=parent_id,
                 strategy=strategy, effective_date=doc.effective_date,
                 metadata={"filename": doc.filename, "kind": seg.kind if seg else "text"})

def _recursive_split(text: str, size: int, overlap: int) -> list[str]:
    if len(text) <= size: return [text]
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind(". ", start, end), text.rfind(" ", start, end))
            if cut > start + size // 2: end = cut + 1
        out.append(text[start:end].strip())
        if end >= len(text): break
        start = max(end - overlap, start + 1)
    return [c for c in out if c]

def chunk_segments(segments: list[Segment], doc: Document, strategy="recursive",
                   chunk_size=800, overlap=120) -> list[Chunk]:
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown chunking strategy {strategy}; choose {STRATEGIES}")
    chunks: list[Chunk] = []
    if strategy == "table_aware":
        for seg in segments:
            if seg.kind == "table":
                chunks.append(_mk(doc, seg.text, seg, strategy))  # rows never split
            else:
                for part in _recursive_split(seg.text, chunk_size, overlap):
                    chunks.append(_mk(doc, part, seg, strategy))
        return chunks
    if strategy == "parent_child":
        for seg in segments:
            parent = _mk(doc, seg.text, seg, strategy)
            chunks.append(parent)
            for part in _recursive_split(seg.text, max(200, chunk_size // 3), overlap // 2):
                if part != seg.text:
                    chunks.append(_mk(doc, part, seg, strategy, parent_id=parent.id))
        return chunks
    if strategy == "semantic":
        emb = HashingEmbedder()
        for seg in segments:
            sents = sentences(seg.text) or [seg.text]
            groups, cur, cur_vec = [], [], {}
            for s in sents:
                v = emb.embed(s)
                if cur and cosine(cur_vec, v) < 0.15 and len(" ".join(cur)) > 200:
                    groups.append(" ".join(cur)); cur, cur_vec = [], {}
                cur.append(s)
                for k, val in v.items(): cur_vec[k] = cur_vec.get(k, 0) + val
                if len(" ".join(cur)) >= chunk_size:
                    groups.append(" ".join(cur)); cur, cur_vec = [], {}
            if cur: groups.append(" ".join(cur))
            for g in groups:
                chunks.append(_mk(doc, g, seg, strategy))
        return chunks
    # recursive + contextual
    for seg in segments:
        for part in _recursive_split(seg.text, chunk_size, overlap):
            text = f"[{doc.filename} v{doc.version} — {seg.heading}] {part}" \
                if strategy == "contextual" and seg.heading else part
            chunks.append(_mk(doc, text, seg, strategy))
    return chunks

def compare_strategies(segments, doc, chunk_size=800) -> dict:
    """Interface to compare chunking strategies on the same document."""
    out = {}
    for s in STRATEGIES:
        cs = chunk_segments(segments, doc, strategy=s, chunk_size=chunk_size)
        out[s] = {"chunks": len(cs),
                  "avg_chars": round(sum(len(c.text) for c in cs) / max(len(cs), 1), 1),
                  "with_heading": sum(1 for c in cs if c.heading),
                  "children": sum(1 for c in cs if c.parent_id)}
    return out
