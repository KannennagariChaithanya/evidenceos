"""Temporal knowledge: version status, as-of resolution, version diff."""
import difflib

def version_status(store, filename: str) -> list[dict]:
    versions = store.versions(filename)
    out = []
    for i, v in enumerate(versions):
        status = "current" if i == len(versions) - 1 else "superseded"
        out.append({**v.to_dict(), "validity": status,
                    "superseded_by": versions[i + 1].id if i + 1 < len(versions) else None})
    return out

def as_of_version(store, filename: str, date: str):
    cands = [v for v in store.versions(filename)
             if not v.effective_date or v.effective_date <= date]
    return cands[-1] if cands else None

def diff_versions(store, filename: str, v_from: int, v_to: int) -> dict:
    versions = {v.version: v for v in store.versions(filename)}
    if v_from not in versions or v_to not in versions:
        raise ValueError(f"Versions {v_from}/{v_to} not found for {filename}; have {sorted(versions)}")
    text_a = "\n".join(c.text for c in store.chunks_for(versions[v_from].id))
    text_b = "\n".join(c.text for c in store.chunks_for(versions[v_to].id))
    diff = list(difflib.unified_diff(text_a.split(". "), text_b.split(". "),
                                     fromfile=f"v{v_from}", tofile=f"v{v_to}", lineterm=""))
    added = [l[1:].strip() for l in diff if l.startswith("+") and not l.startswith("+++")]
    removed = [l[1:].strip() for l in diff if l.startswith("-") and not l.startswith("---")]
    return {"filename": filename, "from_version": v_from, "to_version": v_to,
            "added": added, "removed": removed,
            "effective_from": versions[v_from].effective_date,
            "effective_to": versions[v_to].effective_date}
