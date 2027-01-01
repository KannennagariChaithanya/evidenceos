"""Knowledge graph: entity/relationship extraction + multi-hop traversal.
In-memory graph by default; Neo4j adapter in adapters.py (fails clearly if unconfigured)."""
import re
from collections import defaultdict
from .textutil import content_tokens

ENTITY_RE = re.compile(r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})\b")
REL_PATTERNS = [
    (re.compile(r"(.+?)\s+(?:supersedes|replaces)\s+(.+)", re.I), "SUPERSEDES"),
    (re.compile(r"(.+?)\s+(?:is|are)\s+(?:responsible for|in charge of)\s+(.+)", re.I), "RESPONSIBLE_FOR"),
    (re.compile(r"(.+?)\s+(?:reports to|is managed by)\s+(.+)", re.I), "REPORTS_TO"),
    (re.compile(r"(.+?)\s+(?:depends on|requires)\s+(.+)", re.I), "DEPENDS_ON"),
    (re.compile(r"(.+?)\s+(?:is part of|belongs to)\s+(.+)", re.I), "PART_OF"),
]
STOP_ENT = {"The", "This", "That", "It", "In", "On", "For", "Section", "Version", "Policy"}

def extract_entities(text: str) -> list[str]:
    ents = []
    for m in ENTITY_RE.finditer(text):
        e = m.group(1).strip()
        if e.split()[0] not in STOP_ENT and len(e) > 2 and e not in ents:
            ents.append(e)
    return ents[:20]

class KnowledgeGraph:
    def __init__(self):
        self.edges: dict[str, list[dict]] = defaultdict(list)   # entity -> [{rel,target,chunk_id}]
        self.entity_chunks: dict[str, set] = defaultdict(set)
        self.chunk_entities: dict[str, list] = {}

    def build(self, chunks):
        self.__init__()
        for ch in chunks:
            ents = extract_entities(ch.text)
            self.chunk_entities[ch.id] = ents
            for e in ents:
                self.entity_chunks[e.lower()].add(ch.id)
            # co-occurrence edges
            for a in ents:
                for b in ents:
                    if a != b:
                        self.edges[a.lower()].append({"rel": "CO_OCCURS", "target": b, "chunk_id": ch.id})
            for sent in re.split(r"[.!?]\s+", ch.text):
                for pat, rel in REL_PATTERNS:
                    m = pat.search(sent)
                    if m:
                        src = extract_entities(m.group(1)) or [m.group(1).strip()[-40:]]
                        tgt = extract_entities(m.group(2)) or [m.group(2).strip()[:40]]
                        if src and tgt:
                            self.edges[src[0].lower()].append(
                                {"rel": rel, "target": tgt[0], "chunk_id": ch.id})
        return self

    def neighbours(self, entity: str, hops: int = 2) -> dict:
        seen, frontier, rels = set(), [entity.lower()], []
        for _ in range(hops):
            nxt = []
            for node in frontier:
                if node in seen: continue
                seen.add(node)
                for e in self.edges.get(node, []):
                    rels.append({"from": node, **e})
                    nxt.append(e["target"].lower())
            frontier = nxt
        return {"entities": sorted(seen), "relationships": rels[:50]}

    def chunk_ids_for_query(self, query: str, hops: int = 2) -> dict:
        """Multi-hop: query entities -> neighbour entities -> their chunks, scored by distance."""
        scores: dict[str, float] = {}
        q_ents = extract_entities(query)
        q_toks = set(content_tokens(query))
        seeds = [e.lower() for e in q_ents] + [e for e in self.entity_chunks
                                               if set(e.split()) & q_toks]
        for seed in set(seeds):
            for cid in self.entity_chunks.get(seed, set()):
                scores[cid] = max(scores.get(cid, 0), 1.0)
            if hops >= 2:
                for e in self.edges.get(seed, []):
                    for cid in self.entity_chunks.get(e["target"].lower(), set()):
                        scores[cid] = max(scores.get(cid, 0), 0.5)
                    if e["chunk_id"]:
                        scores[e["chunk_id"]] = max(scores.get(e["chunk_id"], 0), 0.7)
        return scores

    def stats(self):
        return {"entities": len(self.entity_chunks),
                "edges": sum(len(v) for v in self.edges.values())}
