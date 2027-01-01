"""Evidence verification, citation checking, contradiction detection."""
import re
from .models import Citation, Claim
from .textutil import sentences, overlap_score, content_tokens

NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(%|percent|days?|hours?|weeks?|months?|years?|usd|dollars?|\$|inr|rupees?)?", re.I)
NEG = {"not", "no", "never", "prohibited", "forbidden", "disallowed", "banned"}

def extract_claims(text: str) -> list[str]:
    return [s for s in sentences(text) if len(content_tokens(s)) >= 4]

def verify_claim(claim: str, evidence) -> dict:
    """evidence: list[ScoredChunk]. Support = best token-overlap + numeric agreement."""
    best, best_sc = 0.0, None
    claim_nums = set(NUM_RE.findall(claim.lower()))
    for sc in evidence:
        s = overlap_score(claim, sc.chunk.text)
        ev_nums = set(NUM_RE.findall(sc.chunk.text.lower()))
        if claim_nums and not (claim_nums & ev_nums):
            s *= 0.4  # numbers in claim not found in evidence
        if s > best: best, best_sc = s, sc
    return {"claim": claim, "support_score": round(best, 4),
            "verified": best >= 0.45,
            "best_chunk_id": best_sc.chunk.id if best_sc else None}

def make_citations(claim: str, evidence, docs: dict, threshold=0.35) -> list[Citation]:
    cites = []
    for sc in evidence:
        v = verify_claim(claim, [sc])
        if v["support_score"] >= threshold:
            doc = docs.get(sc.chunk.document_id)
            cites.append(Citation(
                document_id=sc.chunk.document_id,
                document_name=doc.filename if doc else sc.chunk.metadata.get("filename", "?"),
                version=sc.chunk.version, page=sc.chunk.page, section=sc.chunk.heading,
                passage=sc.chunk.text[:400], chunk_id=sc.chunk.id,
                verified=v["verified"], support_score=v["support_score"]))
    return sorted(cites, key=lambda c: -c.support_score)[:3]

def _subject_key(sent: str) -> set:
    return set(content_tokens(sent)) - NEG

def detect_contradictions(chunks, docs: dict) -> list[dict]:
    """Find claim pairs on the same subject with conflicting numbers or negation.
    Preserves both sources; classifies genuine vs historical (different effective dates/versions)."""
    claims = []
    for ch in chunks:
        for s in extract_claims(ch.text):
            claims.append((s, ch))
    reports, seen = [], set()
    for i in range(len(claims)):
        for j in range(i + 1, len(claims)):
            (s1, c1), (s2, c2) = claims[i], claims[j]
            if c1.id == c2.id: continue
            k1, k2 = _subject_key(s1), _subject_key(s2)
            if not k1 or not k2: continue
            jac = len(k1 & k2) / len(k1 | k2)
            if jac < 0.55: continue
            n1 = {(a, b) for a, b in NUM_RE.findall(s1.lower()) if a}
            n2 = {(a, b) for a, b in NUM_RE.findall(s2.lower()) if a}
            units1 = {b for _, b in n1}; units2 = {b for _, b in n2}
            numeric_conflict = bool(n1 and n2 and n1 != n2 and (units1 & units2 or not units1 or not units2))
            neg1 = bool(set(s1.lower().split()) & NEG); neg2 = bool(set(s2.lower().split()) & NEG)
            negation_conflict = neg1 != neg2
            if not (numeric_conflict or negation_conflict): continue
            key = tuple(sorted([s1[:80], s2[:80]]))
            if key in seen: continue
            seen.add(key)
            d1, d2 = docs.get(c1.document_id), docs.get(c2.document_id)
            historical = (c1.effective_date and c2.effective_date and c1.effective_date != c2.effective_date) \
                or (d1 and d2 and d1.filename == d2.filename and d1.version != d2.version)
            reports.append({
                "type": "numeric" if numeric_conflict else "negation",
                "classification": "historical_change" if historical else "genuine_contradiction",
                "subject_overlap": round(jac, 3),
                "claim_a": {"text": s1, "document": d1.filename if d1 else "?", "version": c1.version,
                            "effective_date": c1.effective_date, "page": c1.page, "chunk_id": c1.id,
                            "authority": d1.authority if d1 else None},
                "claim_b": {"text": s2, "document": d2.filename if d2 else "?", "version": c2.version,
                            "effective_date": c2.effective_date, "page": c2.page, "chunk_id": c2.id,
                            "authority": d2.authority if d2 else None},
                "resolution": ("Later effective version supersedes earlier; both preserved."
                               if historical else
                               "Unresolved: both sources preserved; higher-authority source should be preferred by a human reviewer."),
            })
    return reports
