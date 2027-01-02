"""EVIDENCEOS — premium Streamlit interface.

Talks only to the FastAPI backend (default http://localhost:8000).
Design: dark glass theme, metric cards, status pills, proper chat UI,
citation cards and collapsed agent traces. No raw JSON by default.
"""
import html
import os
import re

import requests
import streamlit as st

st.set_page_config(page_title="EVIDENCEOS — Verify, don't just retrieve",
                   page_icon=None, layout="wide",
                   initial_sidebar_state="expanded")

# --------------------------------------------------------------------------- #
# Theme
# --------------------------------------------------------------------------- #
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
:root{
  --bg:#070b16; --panel:rgba(255,255,255,.045); --panel2:rgba(255,255,255,.07);
  --border:rgba(148,163,255,.16); --text:#e8ecf8; --muted:#9aa6c7;
  --accent:#6d7cff; --accent2:#22d3ee; --green:#34d399; --amber:#fbbf24;
  --red:#f87171; --violet:#a78bfa;
}
html,body,[class*="css"]{font-family:'Inter',system-ui,sans-serif;color:var(--text);}
.stApp{background:
  radial-gradient(1100px 500px at 85% -10%, rgba(109,124,255,.22), transparent 60%),
  radial-gradient(900px 480px at -10% 0%, rgba(34,211,238,.14), transparent 55%),
  linear-gradient(180deg,#0a0f22 0%, var(--bg) 340px);}
header[data-testid="stHeader"]{background:transparent;}
.block-container{padding-top:2.2rem;max-width:1280px;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#0c1226,#080d1c);
  border-right:1px solid var(--border);}
section[data-testid="stSidebar"] *{color:var(--text);}
h1,h2,h3{letter-spacing:-.02em;}
code,pre{font-family:'JetBrains Mono',monospace !important;}

/* brand */
.evo-brand{display:flex;align-items:center;gap:.7rem;margin:.2rem 0 .1rem;}
.evo-logo{width:42px;height:42px;border-radius:12px;flex:0 0 42px;
  background:linear-gradient(135deg,var(--accent),var(--accent2));
  display:flex;align-items:center;justify-content:center;
  font-weight:800;font-size:1.25rem;color:#fff;
  box-shadow:0 8px 24px rgba(109,124,255,.45);}
.evo-brand-name{font-size:1.28rem;font-weight:800;letter-spacing:.14em;line-height:1.05;}
.evo-brand-sub{font-size:.72rem;color:var(--muted);letter-spacing:.04em;}
.evo-hero{padding:1.6rem 1.8rem;border:1px solid var(--border);border-radius:20px;
  background:linear-gradient(120deg,rgba(109,124,255,.16),rgba(34,211,238,.07) 55%,rgba(167,139,250,.12));
  margin-bottom:1.1rem;}
.evo-hero h1{margin:0;font-size:2.05rem;font-weight:800;
  background:linear-gradient(90deg,#fff,#aebaff 55%,#7deffc);
  -webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent;}
.evo-hero p{margin:.45rem 0 0;color:var(--muted);font-size:.98rem;max-width:820px;}
.evo-page-title{font-size:1.65rem;font-weight:800;margin:.1rem 0 .15rem;}
.evo-page-sub{color:var(--muted);margin:0 0 1.1rem;font-size:.94rem;}

/* cards / metrics / badges */
.evo-card{background:var(--panel);border:1px solid var(--border);border-radius:16px;
  padding:1rem 1.15rem;margin-bottom:.8rem;backdrop-filter:blur(6px);}
.evo-metric{background:linear-gradient(160deg,var(--panel2),var(--panel));
  border:1px solid var(--border);border-radius:16px;padding:1rem 1.1rem;height:100%;}
.evo-metric .label{font-size:.72rem;font-weight:700;letter-spacing:.12em;
  text-transform:uppercase;color:var(--muted);}
.evo-metric .value{font-size:1.9rem;font-weight:800;line-height:1.15;margin-top:.15rem;}
.evo-metric .hint{font-size:.8rem;color:var(--muted);}
.evo-badge{display:inline-block;padding:.14rem .55rem;border-radius:999px;font-size:.72rem;
  font-weight:700;letter-spacing:.03em;border:1px solid var(--border);
  background:rgba(109,124,255,.14);color:#c3cbff;margin-right:.35rem;white-space:nowrap;}
.evo-badge.green{background:rgba(52,211,153,.14);color:#7dedc3;border-color:rgba(52,211,153,.35);}
.evo-badge.amber{background:rgba(251,191,36,.13);color:#ffd97a;border-color:rgba(251,191,36,.35);}
.evo-badge.red{background:rgba(248,113,113,.13);color:#ffb1b1;border-color:rgba(248,113,113,.35);}
.evo-badge.cyan{background:rgba(34,211,238,.12);color:#8fecff;border-color:rgba(34,211,238,.32);}
.evo-badge.violet{background:rgba(167,139,250,.14);color:#d3c2ff;border-color:rgba(167,139,250,.35);}
.evo-pill{display:inline-flex;align-items:center;gap:.4rem;padding:.22rem .65rem;
  border-radius:999px;font-size:.78rem;font-weight:600;border:1px solid var(--border);
  background:var(--panel);}
.evo-dot{width:8px;height:8px;border-radius:50%;background:var(--red);display:inline-block;}
.evo-dot.on{background:var(--green);box-shadow:0 0 8px rgba(52,211,153,.9);}
.evo-kv{display:flex;justify-content:space-between;gap:1rem;padding:.55rem 0;
  border-bottom:1px dashed rgba(148,163,255,.14);font-size:.92rem;}
.evo-kv:last-child{border-bottom:none;}
.evo-kv .k{color:var(--muted);} .evo-kv .v{font-weight:600;text-align:right;}
.evo-passage{border-left:3px solid var(--accent);background:rgba(109,124,255,.07);
  padding:.65rem .85rem;border-radius:0 10px 10px 0;color:#dbe2ff;font-size:.9rem;
  line-height:1.55;margin:.45rem 0;}
.evo-claim{font-weight:600;font-size:.96rem;line-height:1.5;}
.evo-source{color:var(--muted);font-size:.82rem;}
.evo-step{display:flex;gap:.75rem;padding:.55rem 0;border-bottom:1px dashed rgba(148,163,255,.14);}
.evo-step:last-child{border-bottom:none;}
.evo-step-num{flex:0 0 26px;width:26px;height:26px;border-radius:50%;text-align:center;
  line-height:26px;font-size:.75rem;font-weight:800;color:#fff;
  background:linear-gradient(135deg,var(--accent),var(--accent2));}
.evo-step-agent{font-weight:700;text-transform:capitalize;}
.evo-step-detail{color:var(--muted);font-size:.86rem;line-height:1.5;word-break:break-word;}
.evo-added{color:#7dedc3;} .evo-removed{color:#ffb1b1;text-decoration:line-through;}

/* widgets */
.stButton>button{border-radius:12px;border:1px solid var(--border);
  background:linear-gradient(135deg,rgba(109,124,255,.85),rgba(34,211,238,.65));
  color:#fff;font-weight:700;padding:.5rem 1.05rem;transition:all .15s ease;}
.stButton>button:hover{transform:translateY(-1px);border-color:rgba(255,255,255,.4);
  box-shadow:0 8px 22px rgba(109,124,255,.4);color:#fff;}
.stButton>button[kind="secondary"]{background:var(--panel2);color:var(--text);}
div[data-testid="stChatMessage"]{background:var(--panel);border:1px solid var(--border);
  border-radius:16px;padding:.4rem .6rem;}
/* ChatGPT-style pill search bar with + upload in the corner */
div[data-testid="stChatInput"]{background:transparent;border:none;}
div[data-testid="stChatInput"]>div{background:linear-gradient(160deg,#121a3a,#0d1430);
  border:1px solid rgba(148,163,255,.35);border-radius:28px;
  box-shadow:0 14px 40px rgba(0,0,0,.45),0 0 0 1px rgba(109,124,255,.08),
  0 0 28px rgba(109,124,255,.14);padding:.35rem .45rem;}
div[data-testid="stChatInput"]>div:focus-within{border-color:var(--accent2);
  box-shadow:0 14px 40px rgba(0,0,0,.45),0 0 0 3px rgba(34,211,238,.22);}
div[data-testid="stChatInput"] textarea{background:transparent !important;
  color:var(--text);border:none !important;box-shadow:none !important;
  font-size:1rem;padding:.55rem .4rem;}
div[data-testid="stChatInput"] textarea::placeholder{color:var(--muted);}
button[data-testid="stChatInputFileUploadButton"]{width:38px;height:38px;
  min-width:38px;border-radius:50% !important;align-self:flex-end;
  background:linear-gradient(135deg,var(--accent),var(--accent2)) !important;
  color:#fff !important;border:none !important;position:relative;
  box-shadow:0 6px 18px rgba(109,124,255,.45);transition:all .15s ease;}
button[data-testid="stChatInputFileUploadButton"]:hover{transform:scale(1.08);
  box-shadow:0 8px 24px rgba(34,211,238,.55);}
button[data-testid="stChatInputFileUploadButton"] svg{display:none;}
button[data-testid="stChatInputFileUploadButton"]::after{content:"+";
  font-size:1.55rem;font-weight:600;line-height:1;color:#fff;
  position:absolute;inset:0;display:flex;align-items:center;justify-content:center;}
button[data-testid="stChatInputSubmitButton"]{width:38px;height:38px;border-radius:50% !important;
  background:linear-gradient(135deg,var(--accent),var(--accent2)) !important;
  color:#fff !important;border:none !important;align-self:flex-end;}
div[data-testid="stChatInputFile"]{background:rgba(109,124,255,.16);
  border:1px solid var(--border);border-radius:12px;color:var(--text);}
.evo-attach-hint{color:var(--muted);font-size:.8rem;margin:.35rem .4rem 0;}
.stTextInput input,.stNumberInput input,.stTextArea textarea,.stDateInput input{
  background:#0d1430 !important;color:var(--text) !important;
  border:1px solid var(--border) !important;border-radius:10px !important;}
div[data-baseweb="select"]>div{background:#0d1430;border-color:var(--border);border-radius:10px;}
div[data-testid="stExpander"]{border:1px solid var(--border);border-radius:14px;
  background:rgba(255,255,255,.025);}
div[data-testid="stDataFrame"]{border:1px solid var(--border);border-radius:14px;overflow:hidden;}
div[role="radiogroup"] label{padding:.34rem .55rem;border-radius:10px;}
div[role="radiogroup"] label:hover{background:rgba(109,124,255,.12);}
hr{border-color:var(--border);}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

DEMO_QUESTIONS = [
    "What is the latest remote work policy?",
    "What was the remote work policy in 2025?",
    "How many days of annual leave do employees receive?",
    "What is the minimum password length?",
    "What changed in the data retention policy?",
]

PAGES = [
    "Dashboard", "Intelligent Chat", "Document Management", "Retrieval Inspector",
    "Evidence Verification", "Contradiction Explorer", "Temporal Explorer",
    "Agent Monitor", "Evaluation", "Settings",
]
PAGE_ICONS = {
    "Dashboard": "◈", "Intelligent Chat": "✦", "Document Management": "▤",
    "Retrieval Inspector": "◎", "Evidence Verification": "✓",
    "Contradiction Explorer": "⚖", "Temporal Explorer": "◷",
    "Agent Monitor": "⬡", "Evaluation": "▦", "Settings": "⚙",
}

# --------------------------------------------------------------------------- #
# Session / API client
# --------------------------------------------------------------------------- #
ss = st.session_state
ss.setdefault("api_base", os.getenv("EVIDENCEOS_API", "http://localhost:8000"))
ss.setdefault("api_key", os.getenv("EVIDENCEOS_UI_KEY", "dev-admin-key"))
ss.setdefault("nav_page", "Dashboard")
ss.setdefault("chat", [])            # [{role, content, payload?}]
ss.setdefault("pending_question", None)
ss.setdefault("pending_as_of", None)


class ApiResult:
    def __init__(self, ok, data=None, error="", status=None):
        self.ok, self.data, self.error, self.status = ok, data, error, status


def api(method, path, timeout=60, **kw):
    url = ss.api_base.rstrip("/") + path
    headers = {"X-API-Key": ss.api_key}
    try:
        r = requests.request(method, url, headers=headers, timeout=timeout, **kw)
    except requests.ConnectionError:
        return ApiResult(False, error="connection")
    except requests.RequestException as e:
        return ApiResult(False, error=str(e))
    try:
        data = r.json()
    except ValueError:
        data = {"detail": r.text[:300]}
    if r.ok:
        return ApiResult(True, data=data, status=r.status_code)
    detail = data.get("detail", r.text[:300]) if isinstance(data, dict) else r.text[:300]
    return ApiResult(False, data=data, error=str(detail), status=r.status_code)


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def badge(text, kind=""):
    return f'<span class="evo-badge {kind}">{esc(text)}</span>'


def page_header(title, sub):
    st.markdown(f'<div class="evo-page-title">{esc(title)}</div>'
                f'<p class="evo-page-sub">{esc(sub)}</p>', unsafe_allow_html=True)


def api_down_banner():
    st.error("Cannot reach the EVIDENCEOS API. The interface is up, but the "
             "backend is not responding.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Windows (PowerShell, one command at a time)**")
        st.code(".venv\\Scripts\\activate\n"
                "python -m evidenceos.cli seed\n"
                "python -m evidenceos.cli serve", language="powershell")
    with c2:
        st.markdown("**Linux / macOS**")
        st.code("source .venv/bin/activate\n"
                "python -m evidenceos.cli seed\n"
                "python -m evidenceos.cli serve", language="bash")
    st.caption("Or just double-click run_windows.bat / run run_linux.sh — "
               "they start the API and this UI together. "
               "Check the API URL in Settings if you changed the port.")


def show_error(res: ApiResult):
    if res.error == "connection":
        api_down_banner()
    elif res.status == 401:
        st.error("Invalid API key. Use dev-admin-key (admin) or dev-reader-key "
                 "(reader), or set your own in Settings.")
    elif res.status == 403:
        st.error("This action needs the admin role. Switch the API key to "
                 "dev-admin-key in Settings.")
    else:
        st.error(f"Request failed ({res.status}): {res.error}")


def metric_card(col, label, value, hint=""):
    col.markdown(
        f'<div class="evo-metric"><div class="label">{esc(label)}</div>'
        f'<div class="value">{esc(value)}</div>'
        f'<div class="hint">{esc(hint)}</div></div>', unsafe_allow_html=True)


def kv_rows(pairs):
    rows = "".join(
        f'<div class="evo-kv"><span class="k">{esc(k)}</span>'
        f'<span class="v">{v}</span></div>' for k, v in pairs)
    st.markdown(f'<div class="evo-card">{rows}</div>', unsafe_allow_html=True)


def pill(on: bool, on_text="Active", off_text="Not configured"):
    dot = "on" if on else ""
    return (f'<span class="evo-pill"><span class="evo-dot {dot}"></span>'
            f'{esc(on_text if on else off_text)}</span>')


def goto_chat(question, as_of=None):
    ss.pending_question = question
    ss.pending_as_of = as_of
    ss.nav_page = "Intelligent Chat"


# --------------------------------------------------------------------------- #
# Shared renderers
# --------------------------------------------------------------------------- #
def adapter_rows(adapters: dict):
    """Clean component status — never a raw JSON dump."""
    if not adapters:
        return []
    llm = adapters.get("llm") or {}
    qdrant = adapters.get("qdrant") or {}
    neo4j = adapters.get("neo4j") or {}
    llm_label = (f"{llm.get('provider')}: {llm.get('model')}"
                 if llm.get("configured") else "not configured — extractive fallback")
    return [
        ("LLM generation", f"{esc(llm_label)} "
         + pill(bool(llm.get("configured")), "Live", "Extractive")),
        ("Embedder", f"{esc(adapters.get('default_embedder', '—'))} "
         + pill(adapters.get("embedder") == "sentence-transformers",
                "Neural", "Hashing")),
        ("Vector store", f"{esc(adapters.get('default_vector_store', '—'))} "
         + pill(bool(qdrant.get("connected")), "Qdrant live", "Local")),
        ("Knowledge graph", f"{esc(adapters.get('default_graph', '—'))} "
         + pill(bool(neo4j.get("connected")), "Neo4j live", "Local")),
        ("Sentence Transformers",
         pill(bool(adapters.get("sentence_transformers_installed")), "Installed")),
        ("Qdrant configured", pill(bool(adapters.get("qdrant_configured")))),
        ("Neo4j configured", pill(bool(adapters.get("neo4j_configured")))),
        ("LangGraph", pill(bool(adapters.get("langgraph_installed")), "Installed")),
    ]


def detail_summary(detail) -> str:
    if detail is None:
        return ""
    if isinstance(detail, str):
        return detail
    if isinstance(detail, dict):
        parts = []
        for k, v in detail.items():
            if isinstance(v, (dict, list)):
                if isinstance(v, list) and v and all(
                        isinstance(i, (str, int, float)) for i in v):
                    v = ", ".join(str(i) for i in v[:6])
                elif isinstance(v, dict) and v:
                    v = ", ".join(f"{kk}: {vv}" for kk, vv in list(v.items())[:4]
                                  if not isinstance(vv, (dict, list)))
                else:
                    continue
            parts.append(f"{k.replace('_', ' ')}: {v}")
        return " · ".join(parts[:6])
    return str(detail)


def render_trace(trace):
    if not trace:
        st.caption("No trace recorded.")
        return
    steps = ""
    for i, step in enumerate(trace, 1):
        agent = str(step.get("agent", "agent")).replace("_", " ")
        action = str(step.get("action", "")).replace("_", " ")
        detail = detail_summary(step.get("detail"))
        steps += (
            f'<div class="evo-step"><div class="evo-step-num">{i}</div><div>'
            f'<span class="evo-step-agent">{esc(agent)}</span> '
            f'{badge(action, "cyan") if action else ""}'
            f'<div class="evo-step-detail">{esc(detail)}</div></div></div>')
    st.markdown(f'<div class="evo-card">{steps}</div>', unsafe_allow_html=True)


def render_claims(claims):
    if not claims:
        return
    st.markdown("**Claims & citations**")
    for claim in claims:
        verified = bool(claim.get("verified"))
        head = (badge("Verified", "green") if verified
                else badge("Unverified", "amber"))
        cites = ""
        for cit in claim.get("citations") or []:
            page = f" · page {cit['page']}" if cit.get("page") else ""
            section = f" · {cit['section']}" if cit.get("section") else ""
            score = cit.get("support_score")
            score_txt = f" · support {score:.2f}" if isinstance(score, (int, float)) else ""
            cites += (
                f'<div class="evo-source">{badge(cit.get("document_name", "?"), "violet")}'
                f'v{esc(cit.get("version", "?"))}{esc(page)}{esc(section)}{esc(score_txt)}</div>'
                f'<div class="evo-passage">{esc(cit.get("passage", ""))}</div>')
        st.markdown(
            f'<div class="evo-card">{head}'
            f'<div class="evo-claim">{esc(claim.get("text", ""))}</div>{cites}</div>',
            unsafe_allow_html=True)


def render_answer(payload: dict):
    abstained = bool(payload.get("abstained"))
    badges = badge(f"Strategy: {payload.get('strategy') or '—'}", "cyan")
    badges += (badge("Abstained — insufficient evidence", "amber") if abstained
               else badge("Evidence-grounded", "green"))
    badges += badge(f"Retries: {payload.get('retries', 0)}")
    gen = payload.get("generation_mode") or "extractive"
    badges += badge(f"Generated: {gen}",
                    "violet" if gen.startswith(("groq", "openai")) else "")
    if payload.get("as_of"):
        badges += badge(f"As of {payload['as_of']}", "violet")
    st.markdown(badges, unsafe_allow_html=True)
    st.markdown(payload.get("answer") or "_(no answer returned)_")
    render_claims(payload.get("claims") or [])
    contradictions = payload.get("contradictions") or []
    if contradictions:
        with st.expander(f"Contradictions found ({len(contradictions)})"):
            for rep in contradictions:
                render_contradiction(rep)
    trace = payload.get("trace") or []
    if trace:
        with st.expander(f"Agent trace — {len(trace)} steps"):
            render_trace(trace)
    if payload.get("trace_id"):
        st.caption(f"Trace ID: {payload['trace_id']} · see Agent Monitor")


def render_contradiction(rep: dict):
    genuine = rep.get("classification") == "genuine_contradiction"
    head = (badge("Genuine contradiction", "red") if genuine
            else badge("Historical change", "amber"))
    head += badge(str(rep.get("type", "")).replace("_", " "), "cyan")
    if rep.get("subject_overlap") is not None:
        head += badge(f"subject overlap {rep['subject_overlap']:.2f}")
    st.markdown(head, unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    for col, key, label in ((c1, "claim_a", "Source A"), (c2, "claim_b", "Source B")):
        claim = rep.get(key) or {}
        page = f" · page {claim['page']}" if claim.get("page") else ""
        eff = f" · effective {claim['effective_date']}" if claim.get("effective_date") else ""
        col.markdown(
            f'<div class="evo-card"><div class="evo-source">{esc(label)}</div>'
            f'<div class="evo-claim">{esc(claim.get("text", ""))}</div>'
            f'<div class="evo-source" style="margin-top:.45rem">'
            f'{badge(claim.get("document", "?"), "violet")}'
            f'v{esc(claim.get("version", "?"))}{esc(page)}{esc(eff)}</div></div>',
            unsafe_allow_html=True)
    if rep.get("resolution"):
        st.caption(rep["resolution"])


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
def page_dashboard():
    st.markdown(
        '<div class="evo-hero"><h1>Don\'t just retrieve. Verify.</h1>'
        '<p>EVIDENCEOS is an autonomous, self-auditing, temporal &amp; multimodal '
        'Agentic RAG platform. Seven agents plan, retrieve, verify every claim '
        'against its citations, surface contradictions between versions, and '
        'abstain instead of guessing.</p></div>', unsafe_allow_html=True)

    res = api("GET", "/health", timeout=10)
    if not res.ok:
        show_error(res)
        return
    h = res.data
    graph = h.get("graph") or {}
    c1, c2, c3, c4, c5 = st.columns(5)
    metric_card(c1, "Documents", h.get("documents", 0), "versioned, provenance-tracked")
    metric_card(c2, "Chunks", h.get("chunks", 0), "indexed for retrieval")
    metric_card(c3, "Graph entities", graph.get("entities", 0), "knowledge graph")
    metric_card(c4, "Graph edges", graph.get("edges", 0), "relationships")
    metric_card(c5, "System status", str(h.get("status", "—")).upper(), "API responding")

    st.write("")
    left, right = st.columns([1.15, 1])
    with left:
        st.markdown("### Try a demo question")
        st.caption("Runs through all seven agents with citations and a full trace.")
        for i, q in enumerate(DEMO_QUESTIONS):
            st.button(q, key=f"demo_{i}", use_container_width=True,
                      on_click=goto_chat, args=(q,))
        st.write("")
        if st.button("Seed / refresh sample corpus", type="secondary"):
            r = api("POST", "/seed", timeout=120)
            if r.ok:
                st.success(f"Sample corpus ready: {r.data.get('documents')} documents, "
                           f"{r.data.get('chunks')} chunks.")
                st.rerun()
            else:
                show_error(r)
    with right:
        st.markdown("### System components")
        kv_rows(adapter_rows(h.get("adapters") or {}))
        st.caption("Local defaults run with zero external services. Optional "
                   "adapters activate via environment variables — see Settings.")


# --------------------------------------------------------------------------- #
# Intelligent Chat
# --------------------------------------------------------------------------- #
GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|yo|hola|namaste|good\s+(morning|afternoon|evening)|"
    r"thanks?(\s+you)?|thank\s+you|ok(ay)?|bye|who\s+are\s+you|"
    r"what\s+(can|do)\s+you\s+do|help|what\s+is\s+evidenceos)\s*[!.?]*\s*$",
    re.IGNORECASE)

GREETING_REPLY = (
    "Hello — I'm **EVIDENCEOS**, an evidence-grounded knowledge assistant. "
    "I answer only from the documents in the knowledge base, verify every "
    "claim against its cited passage, flag contradictions between document "
    "versions, and abstain rather than guess when evidence is weak.\n\n"
    "Try one of the suggested questions below, tap the **+** button in the "
    "search bar to upload your own document, or ask me anything about the "
    "loaded policies."
)

CHAT_FILE_TYPES = ["pdf", "docx", "xlsx", "csv", "txt", "md", "html", "htm",
                   "png", "jpg", "jpeg"]


def upload_chat_files(files):
    """Index files attached via the + button; report each in chat."""
    for f in files:
        with st.spinner(f"Indexing {f.name}…"):
            res = api("POST", "/documents/upload", timeout=180,
                      files={"file": (f.name, f.getvalue())},
                      data={"effective_date": "", "strategy": "recursive",
                            "authority": 0.5})
        if res.ok:
            d = res.data or {}
            if d.get("duplicate"):
                msg = (f"**{f.name}** is already in the knowledge base "
                       "(identical content — duplicate skipped). "
                       "Ask me anything about it.")
            else:
                doc = d.get("document") or {}
                msg = (f"Indexed **{f.name}** — {d.get('chunks', '?')} chunks, "
                       f"version {doc.get('version', '?')}. "
                       "Ask me anything about it.")
            ss.chat.append({"role": "assistant", "content": msg})
        elif res.error == "connection":
            ss.chat.append({"role": "assistant", "content":
                            "I can't reach the EVIDENCEOS API, so "
                            f"**{f.name}** was not indexed. Start the backend "
                            "and attach it again."})
        elif res.status == 403:
            ss.chat.append({"role": "assistant", "content":
                            f"Uploading **{f.name}** needs the admin role — "
                            "switch the API key to dev-admin-key in Settings."})
        else:
            ss.chat.append({"role": "assistant", "content":
                            f"Could not index **{f.name}** "
                            f"({res.status}): {res.error}"})


def ask_question(question: str, as_of=None, append_user=True):
    if append_user:
        ss.chat.append({"role": "user", "content": question})
    if GREETING_RE.match(question):
        ss.chat.append({"role": "assistant", "content": GREETING_REPLY})
        return
    with st.spinner("Agents working — planning, retrieving, verifying…"):
        res = api("POST", "/query", timeout=180,
                  json={"query": question, "as_of": as_of or None})
    if res.ok:
        ss.chat.append({"role": "assistant", "content": "", "payload": res.data})
    elif res.error == "connection":
        ss.chat.append({"role": "assistant", "content":
                        "I can't reach the EVIDENCEOS API right now. Start the "
                        "backend (`python -m evidenceos.cli serve`, or "
                        "run_windows.bat / run_linux.sh) and ask again."})
    else:
        ss.chat.append({"role": "assistant",
                        "content": f"That request failed ({res.status}): {res.error}"})


def page_chat():
    page_header("Intelligent Chat",
                "Seven agents answer from evidence — every claim cited and verified, "
                "or an honest abstention.")
    with st.expander("Options"):
        as_of = st.date_input("Answer as of date (temporal retrieval)",
                              value=None, key="chat_as_of")
        if st.button("Clear conversation", type="secondary"):
            ss.chat = []
            st.rerun()
    if not ss.chat:
        st.markdown('<div class="evo-card"><b>Ask about the knowledge base.</b> '
                    'Suggested questions:</div>', unsafe_allow_html=True)
        cols = st.columns(2)
        for i, q in enumerate(DEMO_QUESTIONS):
            cols[i % 2].button(q, key=f"suggest_{i}", use_container_width=True,
                               on_click=goto_chat, args=(q,))
    for msg in ss.chat:
        with st.chat_message(msg["role"]):
            if msg.get("payload"):
                render_answer(msg["payload"])
            else:
                st.markdown(msg["content"])
    st.markdown('<div class="evo-attach-hint">Tap <b>+</b> to attach a file '
                '(PDF, DOCX, XLSX, CSV, TXT, MD, HTML, image) — it is indexed '
                'instantly, then ask questions about it. Enter to send.</div>',
                unsafe_allow_html=True)
    prompt = st.chat_input("Ask anything about your documents…",
                           accept_file="multiple",
                           file_type=CHAT_FILE_TYPES,
                           max_upload_size=25)
    pending = ss.pending_question
    if pending:
        ss.pending_question = None
        as_of_val = ss.pending_as_of or (
            as_of.isoformat() if as_of else None)
        ss.pending_as_of = None
        ask_question(pending, as_of_val)
        st.rerun()
    if prompt:
        text = (prompt.text or "").strip()
        files = list(prompt.files or [])
        if files:
            names = ", ".join(f"**{f.name}**" for f in files)
            ss.chat.append({"role": "user",
                            "content": (text + "\n\n" if text else "")
                                       + f"📎 Attached: {names}"})
            upload_chat_files(files)
            if text:
                ask_question(text, as_of.isoformat() if as_of else None,
                             append_user=False)
        elif text:
            ask_question(text, as_of.isoformat() if as_of else None)
        st.rerun()


# --------------------------------------------------------------------------- #
# Document Management
# --------------------------------------------------------------------------- #
def fetch_documents():
    res = api("GET", "/documents", timeout=30)
    if not res.ok:
        show_error(res)
        return None
    return res.data or []


def page_documents():
    page_header("Document Management",
                "Ingest PDF, DOCX, XLSX, CSV, HTML, Markdown or TXT. Re-uploading "
                "a changed file creates a new version — history is never overwritten.")
    with st.expander("Upload a document", expanded=True):
        up = st.file_uploader("Choose a file",
                              type=["pdf", "docx", "xlsx", "csv", "html", "md", "txt"])
        c1, c2, c3 = st.columns(3)
        eff = c1.date_input("Effective date (optional)", value=None)
        strategy = c2.selectbox(
            "Chunking strategy",
            ["recursive", "semantic", "parent_child", "contextual", "table_aware"],
            format_func=lambda s: s.replace("_", "-").title())
        authority = c3.slider("Source authority", 0.0, 1.0, 0.5, 0.05,
                              help="Used when weighing conflicting sources.")
        if up and st.button("Ingest document"):
            with st.spinner("Parsing, chunking and indexing…"):
                res = api("POST", "/documents/upload", timeout=180,
                          files={"file": (up.name, up.getvalue())},
                          data={"effective_date": eff.isoformat() if eff else "",
                                "strategy": strategy, "authority": authority})
            if res.ok:
                d = res.data
                if d.get("duplicate"):
                    st.info("Identical content already in the knowledge base — "
                            "duplicate skipped by content hash.")
                else:
                    doc = d.get("document") or {}
                    st.success(f"Ingested **{up.name}** as version "
                               f"{doc.get('version', '?')} "
                               f"({d.get('chunks', '?')} chunks).")
                st.rerun()
            else:
                show_error(res)

    docs = fetch_documents()
    if docs is None:
        return
    if not docs:
        st.info("No documents yet. Upload one above, or seed the sample corpus "
                "from the Dashboard.")
        return
    st.markdown(f"### Knowledge base — {len(docs)} document versions")
    rows = [{
        "Document": d.get("filename", ""),
        "Version": d.get("version"),
        "Type": str(d.get("doc_type", "")).upper(),
        "Effective date": d.get("effective_date") or "—",
        "Status": d.get("status", ""),
        "Chunks": d.get("chunk_count", "—"),
        "Authority": d.get("authority"),
        "Uploaded": str(d.get("uploaded_at", ""))[:10],
    } for d in docs]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    filenames = sorted({d["filename"] for d in docs})
    st.markdown("### Version history & diff")
    fn = st.selectbox("Document", filenames, key="doc_fn")
    versions = sorted([d for d in docs if d["filename"] == fn],
                      key=lambda d: d["version"])
    for d in versions:
        latest = d["version"] == versions[-1]["version"]
        head = badge("Current", "green") if latest else badge("Superseded", "amber")
        head += badge(f"v{d['version']}", "cyan")
        if d.get("effective_date"):
            head += badge(f"effective {d['effective_date']}", "violet")
        st.markdown(
            f'<div class="evo-card">{head}<div class="evo-source" '
            f'style="margin-top:.4rem">{esc(d.get("chunk_count", "—"))} chunks · '
            f'status {esc(d.get("status", ""))} · uploaded '
            f'{esc(str(d.get("uploaded_at", ""))[:10])}</div></div>',
            unsafe_allow_html=True)
    if len(versions) >= 2:
        c1, c2, c3 = st.columns([1, 1, 1])
        v_from = c1.selectbox("From version", [d["version"] for d in versions],
                              index=0, key="diff_from")
        v_to = c2.selectbox("To version", [d["version"] for d in versions],
                            index=len(versions) - 1, key="diff_to")
        if c3.button("Compare versions") and v_from != v_to:
            res = api("GET", f"/documents/{fn}/diff",
                      params={"v_from": v_from, "v_to": v_to})
            if res.ok:
                render_diff(res.data)
            else:
                show_error(res)

    with st.expander("Delete a document version"):
        labels = {f"{d['filename']} · v{d['version']}": d["id"] for d in docs}
        choice = st.selectbox("Version to delete", list(labels), key="del_choice")
        st.caption("Deleting removes that version and its chunks from retrieval. "
                   "Other versions are kept.")
        if st.button("Delete selected version", type="secondary"):
            res = api("DELETE", f"/documents/{labels[choice]}")
            if res.ok:
                st.success(f"Deleted {choice}.")
                st.rerun()
            else:
                show_error(res)


def render_diff(diff: dict):
    st.markdown(
        f"**{esc(diff.get('filename', ''))}** · v{diff.get('from_version')} "
        f"({esc(diff.get('effective_from') or '—')}) → v{diff.get('to_version')} "
        f"({esc(diff.get('effective_to') or '—')})")
    added, removed = diff.get("added") or [], diff.get("removed") or []
    if not added and not removed:
        st.info("No textual differences between these versions.")
        return
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(badge(f"Added ({len(added)})", "green"), unsafe_allow_html=True)
        for line in added:
            st.markdown(f'<div class="evo-passage evo-added">+ {esc(line)}</div>',
                        unsafe_allow_html=True)
    with c2:
        st.markdown(badge(f"Removed ({len(removed)})", "red"), unsafe_allow_html=True)
        for line in removed:
            st.markdown(f'<div class="evo-passage evo-removed">− {esc(line)}</div>',
                        unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Retrieval Inspector
# --------------------------------------------------------------------------- #
def page_retrieval():
    page_header("Retrieval Inspector",
                "See exactly what the retrieval engine returns — strategy chosen, "
                "ranked evidence and scores — before any answer is generated.")
    c1, c2 = st.columns([3, 1])
    q = c1.text_input("Query", placeholder="e.g. minimum password length")
    as_of = c2.date_input("As of (optional)", value=None, key="retr_as_of")
    if st.button("Inspect retrieval") and q.strip():
        with st.spinner("Retrieving…"):
            res = api("POST", "/retrieval/inspect", timeout=120,
                      json={"query": q, "as_of": as_of.isoformat() if as_of else None})
        if not res.ok:
            show_error(res)
            return
        strat = res.data.get("strategy") or {}
        if isinstance(strat, dict):
            head = badge(f"Strategy: {strat.get('name', '—')}", "cyan")
            for m in strat.get("methods") or []:
                head += badge(str(m), "violet")
            if strat.get("temporal"):
                head += badge("temporal filter", "amber")
            st.markdown(head, unsafe_allow_html=True)
            if strat.get("reason"):
                st.caption(strat["reason"])
        results = res.data.get("results") or []
        if not results:
            st.warning("No evidence retrieved for this query.")
            return
        st.markdown(f"### Ranked evidence — {len(results)} chunks")
        for i, r in enumerate(results, 1):
            meta = r.get("metadata") or {}
            name = meta.get("filename") or r.get("document_id", "?")
            page = f" · page {r['page']}" if r.get("page") else ""
            heading = f" · {r['heading']}" if r.get("heading") else ""
            eff = f" · effective {r['effective_date']}" if r.get("effective_date") else ""
            score = r.get("score")
            st.markdown(
                f'<div class="evo-card">'
                f'{badge(f"#{i}", "cyan")}{badge(name, "violet")}'
                f"{badge('v' + str(r.get('version', '?')))}" 
                f'{badge(f"score {score:.4f}", "green") if isinstance(score, (int, float)) else ""}'
                f'{badge(r.get("method", ""), "amber") if r.get("method") else ""}'
                f'<div class="evo-source" style="margin-top:.35rem">'
                f'{esc(page + heading + eff)}</div>'
                f'<div class="evo-passage">{esc((r.get("text") or "")[:600])}</div></div>',
                unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# Evidence Verification
# --------------------------------------------------------------------------- #
def page_verification():
    page_header("Evidence Verification",
                "Check any claim against the knowledge base. Support combines "
                "passage overlap with numeric agreement — a claim whose numbers "
                "appear nowhere in the evidence is penalised.")
    claim = st.text_area("Claim to verify", height=90,
                         placeholder="e.g. Employees receive 25 days of annual leave.")
    query = st.text_input("Evidence search query (optional — defaults to the claim)")
    if st.button("Verify claim") and claim.strip():
        with st.spinner("Searching evidence and scoring support…"):
            res = api("POST", "/citations/verify", timeout=120,
                      json={"claim": claim, "query": query or None})
        if not res.ok:
            show_error(res)
            return
        d = res.data
        score = d.get("support_score") or 0
        verified = bool(d.get("verified"))
        verdict = (badge("Verified — supported by evidence", "green") if verified
                   else badge("Not verified — weak or missing support", "red"))
        st.markdown(
            f'<div class="evo-card">{verdict}'
            f'<div class="evo-claim" style="margin-top:.5rem">{esc(d.get("claim", claim))}</div>'
            f'</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        metric_card(c1, "Support score", f"{score:.2f}", "threshold 0.45 to verify")
        metric_card(c2, "Verdict", "SUPPORTED" if verified else "UNSUPPORTED",
                    "best-matching passage in the knowledge base")
        st.progress(min(max(float(score), 0.0), 1.0))
        if not verified:
            st.caption("Try rephrasing with the document's own terms, or check "
                       "whether the source document is loaded in Document Management.")


# --------------------------------------------------------------------------- #
# Contradiction Explorer
# --------------------------------------------------------------------------- #
def page_contradictions():
    page_header("Contradiction Explorer",
                "Conflicting claims across sources and versions, side by side. "
                "Genuine contradictions stay unresolved with both sources preserved; "
                "historical changes are classified by effective date.")
    if st.button("Scan knowledge base"):
        with st.spinner("Comparing claims across all documents…"):
            res = api("GET", "/contradictions", timeout=180)
        if not res.ok:
            show_error(res)
            return
        reports = res.data.get("reports") or []
        genuine = sum(1 for r in reports
                      if r.get("classification") == "genuine_contradiction")
        c1, c2, c3 = st.columns(3)
        metric_card(c1, "Conflicts found", len(reports), "claim pairs compared")
        metric_card(c2, "Genuine contradictions", genuine, "need human resolution")
        metric_card(c3, "Historical changes", len(reports) - genuine,
                    "later version supersedes earlier")
        st.write("")
        if not reports:
            st.success("No contradictions detected in the current knowledge base.")
        for rep in reports:
            with st.container():
                render_contradiction(rep)
                st.divider()
    else:
        st.info("Run a scan to compare every claim in the knowledge base. "
                "With the sample corpus you should find the password-length "
                "conflict (12 vs 8 characters).")


# --------------------------------------------------------------------------- #
# Temporal Explorer
# --------------------------------------------------------------------------- #
def page_temporal():
    page_header("Temporal Explorer",
                "Knowledge has a timeline. See which version was valid when, "
                "what changed between versions, and ask questions as of a past date.")
    docs = fetch_documents()
    if docs is None:
        return
    if not docs:
        st.info("No documents yet — seed the sample corpus from the Dashboard.")
        return
    filenames = sorted({d["filename"] for d in docs})
    fn = st.selectbox("Document", filenames, key="temp_fn")
    res = api("GET", f"/documents/{fn}/versions")
    if not res.ok:
        show_error(res)
        return
    versions = sorted(res.data or [], key=lambda d: d["version"])
    st.markdown("### Version timeline")
    rows = [{
        "Version": d.get("version"),
        "Validity": str(d.get("validity", "")).title(),
        "Effective date": d.get("effective_date") or "—",
        "Status": d.get("status", ""),
        "Uploaded": str(d.get("uploaded_at", ""))[:10],
        "Authority": d.get("authority"),
    } for d in versions]
    st.dataframe(rows, use_container_width=True, hide_index=True)
    for d in versions:
        current = d.get("validity") == "current"
        head = badge("Current", "green") if current else badge("Superseded", "amber")
        head += badge(f"v{d['version']}", "cyan")
        if d.get("effective_date"):
            head += badge(f"effective {d['effective_date']}", "violet")
        st.markdown(f'<div class="evo-card">{head}</div>', unsafe_allow_html=True)

    if len(versions) >= 2:
        st.markdown("### What changed?")
        c1, c2, c3 = st.columns([1, 1, 1])
        v_from = c1.selectbox("From", [d["version"] for d in versions], index=0,
                              key="temp_from")
        v_to = c2.selectbox("To", [d["version"] for d in versions],
                            index=len(versions) - 1, key="temp_to")
        if c3.button("Show changes") and v_from != v_to:
            r = api("GET", f"/documents/{fn}/diff",
                    params={"v_from": v_from, "v_to": v_to})
            if r.ok:
                render_diff(r.data)
            else:
                show_error(r)

    st.markdown("### Ask as of a date")
    c1, c2 = st.columns([2, 1])
    q = c1.text_input("Question", value=f"What does {fn} say?",
                      key="temp_q")
    as_of = c2.date_input("As of", value=None, key="temp_as_of")
    if st.button("Ask with temporal filter") and q.strip():
        goto_chat(q, as_of.isoformat() if as_of else None)
        st.rerun()


# --------------------------------------------------------------------------- #
# Agent Monitor
# --------------------------------------------------------------------------- #
def page_agents():
    page_header("Agent Monitor",
                "Every query leaves a trace: planner → retrieval → graph → "
                "verification → contradiction → answer → critic, with retries "
                "and self-correction visible.")
    res = api("GET", "/traces", params={"limit": 20})
    if not res.ok:
        show_error(res)
        return
    traces = res.data.get("traces") or []
    if not traces:
        st.info("No traces yet. Ask a question in Intelligent Chat first.")
    else:
        st.markdown(f"### Recent executions — {len(traces)}")
        rows = [{
            "When": str(t.get("created_at", ""))[:19].replace("T", " "),
            "Question": t.get("query", ""),
            "Strategy": t.get("strategy", ""),
            "Steps": t.get("steps"),
            "Retries": t.get("retries"),
            "Abstained": "Yes" if t.get("abstained") else "No",
            "Trace ID": t.get("id", ""),
        } for t in traces]
        st.dataframe(rows, use_container_width=True, hide_index=True)
        labels = {f"{t['query'][:70]} · {t['id']}": t["id"] for t in traces}
        choice = st.selectbox("Inspect a trace", list(labels), key="trace_choice")
        if st.button("Load trace"):
            r = api("GET", f"/traces/{labels[choice]}")
            if r.ok:
                payload = r.data
                head = badge(f"Strategy: {payload.get('strategy') or '—'}", "cyan")
                head += (badge("Abstained", "amber") if payload.get("abstained")
                         else badge("Answered", "green"))
                head += badge(f"Retries: {payload.get('retries', 0)}")
                st.markdown(head, unsafe_allow_html=True)
                st.markdown(payload.get("answer") or "")
                render_trace(payload.get("trace") or [])
            else:
                show_error(r)
    with st.expander("Load by trace ID"):
        tid = st.text_input("Trace ID")
        if st.button("Fetch", type="secondary") and tid.strip():
            r = api("GET", f"/traces/{tid.strip()}")
            if r.ok:
                st.markdown(r.data.get("answer") or "")
                render_trace(r.data.get("trace") or [])
            else:
                show_error(r)


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #
SYSTEM_LABELS = {
    "basic_vector": "Basic vector RAG",
    "hybrid": "Hybrid (dense+BM25)",
    "hybrid_rerank": "Hybrid + reranking",
    "graph_augmented": "Graph-augmented",
    "agentic": "Complete Agentic RAG",
}
METRIC_LABELS = {
    "context_recall": "Context recall",
    "context_precision": "Context precision",
    "faithfulness_proxy": "Faithfulness (proxy)",
    "citation_accuracy": "Citation accuracy",
    "answer_contains_expected_rate": "Answer contains expected",
    "abstention_accuracy": "Abstention accuracy",
    "mean_latency_ms": "Mean latency (ms)",
}


def render_evaluation(report: dict):
    systems = report.get("systems") or {}
    if not systems:
        st.warning("Evaluation returned no system metrics.")
        return
    cats = report.get("categories") or {}
    c1, c2, c3 = st.columns(3)
    metric_card(c1, "Benchmark questions", report.get("benchmark_size", "—"),
                "factual · multi-doc · temporal · comparison · contradiction · unanswerable")
    best = max(systems.items(),
               key=lambda kv: kv[1].get("context_recall") or 0)
    metric_card(c2, "Best context recall",
                f"{(best[1].get('context_recall') or 0):.3f}",
                SYSTEM_LABELS.get(best[0], best[0]))
    agentic = systems.get("agentic") or {}
    metric_card(c3, "Agentic abstention",
                f"{(agentic.get('abstention_accuracy') or 0):.2f}",
                "unanswerable questions correctly refused")
    if cats:
        st.caption("Categories: " + " · ".join(
            f"{k.replace('_', ' ')} {v}" for k, v in sorted(cats.items())))

    rows = []
    for name, metrics in systems.items():
        row = {"System": SYSTEM_LABELS.get(name, name)}
        for key, label in METRIC_LABELS.items():
            val = metrics.get(key)
            row[label] = round(val, 3) if isinstance(val, (int, float)) else "—"
        rows.append(row)
    st.markdown("### System comparison")
    st.dataframe(rows, use_container_width=True, hide_index=True)

    try:
        import pandas as pd
        chart = pd.DataFrame({
            SYSTEM_LABELS.get(name, name): {
                "Context recall": m.get("context_recall") or 0,
                "Context precision": m.get("context_precision") or 0,
                "Citation accuracy": m.get("citation_accuracy") or 0,
                "Abstention accuracy": m.get("abstention_accuracy") or 0,
            } for name, m in systems.items()})
        st.markdown("### Quality by system")
        st.bar_chart(chart.T, height=340)
    except Exception:
        pass

    failures = report.get("failures") or []
    if failures:
        with st.expander(f"Failure analysis — {len(failures)} sampled misses"):
            for f in failures[:15]:
                st.markdown(
                    f'<div class="evo-card">'
                    f'{badge(SYSTEM_LABELS.get(f.get("system", ""), f.get("system", "")), "red")}'
                    f'{badge(str(f.get("category", "")).replace("_", " "), "amber")}'
                    f'<div class="evo-claim" style="margin-top:.4rem">'
                    f'{esc(f.get("question", ""))}</div>'
                    f'<div class="evo-source">Expected evidence: '
                    f'{esc(f.get("expected", ""))}</div></div>',
                    unsafe_allow_html=True)
    if report.get("notes"):
        st.caption(report["notes"])


def page_evaluation():
    page_header("RAG Evaluation Dashboard",
                "A 200-question benchmark across five retrieval configurations. "
                "Every number below is computed from an actual run — nothing is hardcoded.")
    c1, c2 = st.columns(2)
    if c1.button("Run full evaluation (200 questions)", use_container_width=True):
        with st.spinner("Running 200 questions × 5 systems — this takes a moment…"):
            res = api("POST", "/evaluation/run", timeout=600, json={})
        if res.ok:
            ss.last_evaluation = res.data
        else:
            show_error(res)
    if c2.button("Load latest evaluation", type="secondary",
                 use_container_width=True):
        res = api("GET", "/evaluation/latest")
        if res.ok:
            ss.last_evaluation = res.data
        elif res.status == 404:
            st.info("No evaluation has been run yet — run the full evaluation.")
        else:
            show_error(res)
    report = ss.get("last_evaluation")
    if report:
        render_evaluation(report)


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
def page_settings():
    page_header("Settings",
                "Connection, credentials and optional adapter status.")
    st.markdown("### API connection")
    base = st.text_input("API base URL", value=ss.api_base)
    key = st.text_input("API key", value=ss.api_key, type="password",
                        help="dev-admin-key = admin, dev-reader-key = reader. "
                             "Override via EVIDENCEOS_API_KEYS on the backend.")
    if st.button("Save & test connection"):
        ss.api_base = base.strip() or ss.api_base
        ss.api_key = key.strip() or ss.api_key
        res = api("GET", "/health", timeout=10)
        if res.ok:
            st.success(f"Connected to {ss.api_base} — "
                       f"{res.data.get('documents')} documents, "
                       f"{res.data.get('chunks')} chunks.")
        else:
            show_error(res)
    res = api("GET", "/health", timeout=10)
    st.markdown("### Components & adapters")
    if res.ok:
        kv_rows([("API status", pill(True, "Online")),
                 ("Documents", esc(res.data.get("documents", 0))),
                 ("Chunks", esc(res.data.get("chunks", 0)))]
                + adapter_rows(res.data.get("adapters") or {}))
        st.caption("Live adapters activate through environment variables on the "
                   "backend: GROQ_API_KEY (LLM), EMBEDDER=sentence-transformers, "
                   "QDRANT_URL, NEO4J_URI — see .env.example and the README. "
                   "Without them, local extractive/hashing/in-memory defaults run.")
    else:
        show_error(res)
    st.markdown("### Run commands")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Windows** — double-click `run_windows.bat`, or:")
        st.code("py -m venv .venv\n"
                ".venv\\Scripts\\activate\n"
                "pip install -r requirements.txt\n"
                "python -m evidenceos.cli seed\n"
                "python -m evidenceos.cli serve\n"
                "streamlit run frontend\\streamlit_app.py",
                language="powershell")
    with c2:
        st.markdown("**Linux / macOS** — `./run_linux.sh`, or:")
        st.code("python3 -m venv .venv\n"
                "source .venv/bin/activate\n"
                "pip install -r requirements.txt\n"
                "python -m evidenceos.cli seed\n"
                "python -m evidenceos.cli serve\n"
                "streamlit run frontend/streamlit_app.py",
                language="bash")


# --------------------------------------------------------------------------- #
# Shell
# --------------------------------------------------------------------------- #
PAGE_FUNCS = {
    "Dashboard": page_dashboard,
    "Intelligent Chat": page_chat,
    "Document Management": page_documents,
    "Retrieval Inspector": page_retrieval,
    "Evidence Verification": page_verification,
    "Contradiction Explorer": page_contradictions,
    "Temporal Explorer": page_temporal,
    "Agent Monitor": page_agents,
    "Evaluation": page_evaluation,
    "Settings": page_settings,
}


def main():
    with st.sidebar:
        st.markdown(
            '<div class="evo-brand"><div class="evo-logo">E</div><div>'
            '<div class="evo-brand-name">EVIDENCEOS</div>'
            '<div class="evo-brand-sub">Autonomous · Self-auditing · Temporal</div>'
            '</div></div>', unsafe_allow_html=True)
        st.caption("Don't just retrieve information. Understand, verify, "
                   "challenge, and continuously evolve knowledge.")
        st.divider()
        st.radio("Navigate", PAGES, key="nav_page",
                 format_func=lambda p: f"{PAGE_ICONS.get(p, '·')}  {p}",
                 label_visibility="collapsed")
        st.divider()
        health = api("GET", "/health", timeout=5)
        if health.ok:
            st.markdown(
                f'<span class="evo-pill"><span class="evo-dot on"></span>'
                f'API online · {esc(health.data.get("documents", 0))} docs</span>',
                unsafe_allow_html=True)
        else:
            st.markdown(
                '<span class="evo-pill"><span class="evo-dot"></span>'
                'API offline — see Settings</span>', unsafe_allow_html=True)
        st.caption(f"Backend: {ss.api_base}")
    PAGE_FUNCS[ss.nav_page]()


if __name__ == "__main__":
    main()
