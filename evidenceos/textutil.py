import re, math, hashlib
from collections import Counter

STOP = set("there about between what which who whom when where why how latest current please tell according based documents knowledge base answer evidence cite source include document version contradiction conflict changed change compare comparison versions version policy policies the a an and or of to in is are was were be been for on with as at by from this that it its into not no yes if then than so such can will would should may might must do does did have has had".split())

def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9][a-z0-9\-_]*", text.lower())]

def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in STOP and len(t) > 1]

def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text.replace("\n", " "))
    return [p.strip() for p in parts if len(p.strip()) > 15]

def cosine(a: dict, b: dict) -> float:
    if not a or not b: return 0.0
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    na = math.sqrt(sum(v*v for v in a.values())); nb = math.sqrt(sum(v*v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0

class HashingEmbedder:
    """Deterministic local embeddings: hashed TF with sublinear scaling.
    Real vector retrieval without external models; swap in SentenceTransformers
    via adapters.SentenceTransformerEmbedder when installed/configured."""
    def __init__(self, dim: int = 512):
        self.dim = dim
    def embed(self, text: str) -> dict:
        vec: dict[int, float] = {}
        toks = content_tokens(text)
        grams = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
        for g in grams:
            h = int(hashlib.md5(g.encode()).hexdigest()[:8], 16) % self.dim
            vec[h] = vec.get(h, 0.0) + 1.0
        return {k: 1 + math.log(v) for k, v in vec.items()}

def overlap_score(a: str, b: str) -> float:
    """Fraction of a's content tokens present in b (claim-support proxy)."""
    ta = set(content_tokens(a)); tb = set(content_tokens(b))
    return len(ta & tb) / len(ta) if ta else 0.0

def jaccard(a: str, b: str) -> float:
    ta, tb = set(content_tokens(a)), set(content_tokens(b))
    return len(ta & tb) / len(ta | tb) if ta | tb else 0.0
