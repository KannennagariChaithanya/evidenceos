"""EVIDENCEOS Streamlit UI — talks to the FastAPI backend only."""
import os, requests
import streamlit as st

API = os.getenv("EVIDENCEOS_API", "http://localhost:8000")
st.set_page_config(page_title="EVIDENCEOS", layout="wide")
st.title("EVIDENCEOS — Don't just retrieve. Verify.")
api_key = st.sidebar.text_input("API key", value="dev-admin-key", type="password")
H = {"X-API-Key": api_key}
page = st.sidebar.radio("Page", ["Dashboard", "Document Management", "Intelligent Chat",
                                 "Retrieval Inspector", "Evidence Verification",
                                 "Contradiction Explorer", "Temporal Knowledge Explorer",
                                 "Agent Execution Monitor", "RAG Evaluation Dashboard",
                                 "System Settings"])

def get(path, **kw):
    r = requests.get(API + path, headers=H, timeout=30, **kw); return r
def post(path, **kw):
    r = requests.post(API + path, headers=H, timeout=120, **kw); return r

if page == "Dashboard":
    r = get("/health")
    st.json(r.json()) if r.ok else st.error(r.text)
    if st.button("Seed sample corpus"):
        st.json(post("/seed").json())
elif page == "Document Management":
    up = st.file_uploader("Upload document", type=["txt", "md", "csv", "html", "docx", "xlsx", "pdf"])
    eff = st.text_input("Effective date (YYYY-MM-DD, optional)")
    strategy = st.selectbox("Chunking strategy",
                            ["recursive", "semantic", "parent_child", "contextual", "table_aware"])
    if up and st.button("Ingest"):
        r = requests.post(API + "/documents/upload", headers=H,
                          files={"file": (up.name, up.getvalue())},
                          data={"effective_date": eff, "strategy": strategy}, timeout=60)
        st.json(r.json())
    r = get("/documents")
    if r.ok:
        st.dataframe([{k: d[k] for k in ("filename", "version", "effective_date", "status", "id")}
                      for d in r.json()])
elif page == "Intelligent Chat":
    q = st.text_input("Ask a question")
    as_of = st.text_input("As of date (optional, YYYY-MM-DD)")
    if st.button("Ask") and q:
        r = post("/query", json={"query": q, "as_of": as_of or None})
        if r.ok:
            d = r.json()
            st.write(d["answer"])
            st.caption(f"Strategy: {d['strategy']} | Abstained: {d['abstained']} | Retries: {d['retries']}")
            st.subheader("Claims & citations")
            for c in d["claims"]:
                st.write(("✅ " if c["verified"] else "⚠️ unverified ") + c["text"])
                for cit in c["citations"]:
                    st.caption(f"{cit['document_name']} v{cit['version']} p.{cit['page']} — {cit['passage'][:200]}")
            st.subheader("Agent trace"); st.json(d["trace"])
            if d["contradictions"]:
                st.subheader("Contradictions"); st.json(d["contradictions"])
        else:
            st.error(r.text)
elif page == "Retrieval Inspector":
    q = st.text_input("Query")
    if st.button("Inspect") and q:
        st.json(post("/retrieval/inspect", json={"query": q}).json())
elif page == "Evidence Verification":
    claim = st.text_input("Claim to verify")
    if st.button("Verify") and claim:
        st.json(post("/citations/verify", json={"claim": claim}).json())
elif page == "Contradiction Explorer":
    if st.button("Scan knowledge base"):
        st.json(get("/contradictions").json())
elif page == "Temporal Knowledge Explorer":
    fn = st.text_input("Filename", value="remote_work_policy.md")
    if st.button("Version history"):
        st.json(get(f"/documents/{fn}/versions").json())
    v1 = st.number_input("From version", 1, 10, 1); v2 = st.number_input("To version", 1, 10, 3)
    if st.button("Diff versions"):
        st.json(get(f"/documents/{fn}/diff", params={"v_from": int(v1), "v_to": int(v2)}).json())
elif page == "Agent Execution Monitor":
    tid = st.text_input("Trace ID (from a query response)")
    if st.button("Load trace") and tid:
        st.json(get(f"/traces/{tid}").json())
elif page == "RAG Evaluation Dashboard":
    if st.button("Run evaluation (200 questions)"):
        with st.spinner("Running..."):
            st.json(post("/evaluation/run", json={}).json()["systems"])
    if st.button("Latest evaluation"):
        st.json(get("/evaluation/latest").json())
elif page == "System Settings":
    st.write("API:", API)
    st.json(get("/health").json())
