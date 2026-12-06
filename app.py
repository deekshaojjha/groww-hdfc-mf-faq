"""Streamlit chat UI: messages on top, input fixed at the bottom (like ChatGPT / Claude).

Styling uses translucent colours and inherited text colour, so it reads well in both light and dark mode.
"""
import html

import streamlit as st

from src import assistant, config, embedding

st.set_page_config(page_title="HDFC Mutual Fund FAQ", page_icon="📈", layout="centered",
                   initial_sidebar_state="collapsed")

GREEN = "#00B386"

st.markdown(f"""
<style>
.block-container {{padding-top: 3.5rem; padding-bottom: 6rem; max-width: 780px;}}
#MainMenu, footer, [data-testid="stAppDeployButton"] {{visibility: hidden;}}

/* header */
.hero {{display: flex; align-items: center; gap: 14px; margin-bottom: 4px;}}
.logo {{width: 46px; height: 46px; border-radius: 14px; display: grid; place-items: center; font-size: 24px;
  background: linear-gradient(135deg, {GREEN}, #5367FF); box-shadow: 0 4px 14px rgba(0,179,134,.35);}}
.brand {{font-size: 26px; font-weight: 750; line-height: 1.15; letter-spacing: -.3px;}}
.brand span {{color: {GREEN};}}
.tagline {{opacity: .65; font-size: 14px; margin-top: 2px;}}
.pills {{display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 6px;}}
.pill {{font-size: 12.5px; font-weight: 600; padding: 4px 12px; border-radius: 999px;
  border: 1px solid rgba(0,179,134,.45); background: rgba(0,179,134,.10); color: {GREEN};}}
.pill.muted {{border-color: rgba(128,128,128,.35); background: rgba(128,128,128,.08); color: inherit; opacity: .85;}}
.section-label {{font-size: 12px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
  opacity: .55; margin: 22px 0 8px;}}

/* answer cards */
.card {{border: 1px solid rgba(128,128,128,.25); border-left: 5px solid var(--accent, {GREEN});
  border-radius: 14px; padding: 12px 16px 12px; background: rgba(128,128,128,.07);}}
.card.answer   {{--accent: {GREEN};}}
.card.info     {{--accent: #F5A623; background: rgba(245,166,35,.09);}}
.card.error    {{--accent: #E5484D; background: rgba(229,72,77,.09);}}
.badge {{display: inline-block; font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase;
  padding: 2px 9px; border-radius: 999px; margin-bottom: 8px; color: var(--accent); background: rgba(128,128,128,.14);}}
.card .text {{font-size: 16px; line-height: 1.55;}}
.meta {{display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin-top: 12px; padding-top: 10px;
  border-top: 1px dashed rgba(128,128,128,.3); font-size: 13px;}}
.src a {{display: inline-flex; align-items: center; gap: 6px; text-decoration: none; font-weight: 600; color: {GREEN};
  padding: 3px 10px; border-radius: 8px; border: 1px solid rgba(0,179,134,.4); background: rgba(0,179,134,.08);}}
.src a:hover {{background: rgba(0,179,134,.18);}}
.date {{opacity: .6;}}

/* example buttons */
div.stButton > button {{border: 1px solid rgba(128,128,128,.3); border-radius: 14px; text-align: left;
  padding: 12px 14px; height: auto; min-height: 82px; width: 100%; background: rgba(128,128,128,.06);
  transition: all .15s ease;}}
div.stButton > button p {{white-space: normal; text-align: left; line-height: 1.4; font-size: 14.5px;}}
div.stButton > button:hover {{border-color: {GREEN}; color: {GREEN}; transform: translateY(-1px);
  box-shadow: 0 4px 14px rgba(0,179,134,.18);}}

.foot {{opacity: .55; font-size: 12px; margin-top: 28px; text-align: center; line-height: 1.5;}}
.src a {{max-width: 100%; word-break: break-word;}}
.card {{overflow-wrap: anywhere;}}

/* mobile */
@media (max-width: 640px) {{
  .block-container {{padding: 3.2rem 0.9rem 6rem;}}
  .hero {{gap: 10px;}}
  .logo {{width: 38px; height: 38px; border-radius: 11px; font-size: 20px;}}
  .brand {{font-size: 20px;}}
  .tagline {{font-size: 12.5px;}}
  .pills {{gap: 6px; margin: 10px 0 4px;}}
  .pill {{font-size: 11.5px; padding: 3px 10px;}}
  .section-label {{margin: 16px 0 6px;}}
  .card {{padding: 10px 12px; border-radius: 12px; border-left-width: 4px;}}
  .card .text {{font-size: 15px; line-height: 1.5;}}
  .meta {{flex-direction: column; align-items: flex-start; gap: 6px; font-size: 12.5px;}}
  .src a {{display: flex; width: 100%; justify-content: space-between; padding: 6px 10px;}}
  div.stButton > button {{min-height: 56px; padding: 10px 12px;}}
  div.stButton > button p {{font-size: 14px;}}
  [data-testid="stHorizontalBlock"] {{gap: 0.5rem !important;}}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{min-width: 100% !important;}}
  [data-testid="stChatMessage"] {{padding: 0.25rem 0;}}
  [data-testid="stChatMessageAvatarUser"], [data-testid="stChatMessageAvatarAssistant"] {{display: none;}}
  .foot {{font-size: 11px; margin-top: 18px;}}
}}
</style>
""", unsafe_allow_html=True)

KINDS = {   # kind -> (badge text, card style)
    "answer": ("Answer", "answer"),
    "not_found": ("Not in the source pages", "info"),
    "refusal": ("Facts only, no advice", "info"),
    "returns": ("No returns or performance", "info"),
    "pii": ("Please keep it private", "info"),
    "out_of_scope": ("Out of scope", "info"),
    "clarify": ("Quick question", "info"),
    "error": ("Something went wrong", "error"),
}
SOURCE_NAME = {s["url"]: s["title"] for s in config.SOURCES}
SOURCE_NAME[config.EDU_LINK] = "AMFI investor education"


@st.cache_resource(show_spinner="Getting ready (first start can take a minute)...")
def init() -> str:
    try:
        embedding.build_if_missing()
        return ""
    except Exception as e:  # e.g. model could not be downloaded
        return f"{type(e).__name__}: {e}"


def render_assistant(m: dict) -> None:
    badge, style = KINDS.get(m["kind"], ("Answer", "answer"))
    parts = [f'<div class="card {style}"><div class="badge">{badge}</div>'
             f'<div class="text">{html.escape(m["text"])}</div>']
    meta = []
    if m.get("url"):
        label = html.escape(SOURCE_NAME.get(m["url"], m["url"]))
        prefix = "Source" if m.get("date") else "Learn more"
        meta.append(f'<span class="src">{prefix}: <a href="{html.escape(m["url"], quote=True)}" target="_blank" '
                    f'rel="noopener noreferrer">{label} ↗</a></span>')
    if m.get("date"):
        meta.append(f'<span class="date">Last updated from sources: {html.escape(m["date"])}</span>')
    if meta:
        parts.append(f'<div class="meta">{"".join(meta)}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


err = init()
if err:
    st.error(f"The assistant could not start. {err}")
    st.stop()

if "messages" not in st.session_state:   # kept in memory only, never written to disk
    st.session_state.messages = []

with st.sidebar:
    st.markdown("### 📈 HDFC MF FAQ")
    st.markdown("**I can answer**\n\n- Expense ratio and exit load\n- Minimum SIP and lump sum\n- ELSS lock-in\n"
                "- Riskometer and benchmark\n- Fund managers, AUM, launch date\n- Tax note and AMC facts")
    st.markdown("**I won't help with**\n\n- Investment advice or opinions\n- Returns or performance\n"
                "- Other AMCs or schemes\n- Personal details (PAN, Aadhaar, OTP...)")
    st.markdown("**Schemes covered**\n\nLarge Cap · Flexi Cap · ELSS Tax Saver · Mid Cap")
    if st.button("🗑️ Clear chat", use_container_width=True, disabled=not st.session_state.messages):
        st.session_state.messages = []
        st.rerun()

st.markdown(f"""
<div class="hero">
  <div class="logo">📈</div>
  <div>
    <div class="brand">HDFC Mutual Fund <span>FAQ</span></div>
    <div class="tagline">Quick facts about HDFC schemes, straight from public Groww pages.</div>
  </div>
</div>
<div class="pills">
  <span class="pill">Facts-only · No investment advice</span>
  <span class="pill muted">Large Cap</span><span class="pill muted">Flexi Cap</span>
  <span class="pill muted">ELSS Tax Saver</span><span class="pill muted">Mid Cap</span>
</div>
""", unsafe_allow_html=True)

pending = None
if not st.session_state.messages:
    st.markdown('<div class="section-label">Try asking</div>', unsafe_allow_html=True)
    cols = st.columns(len(config.EXAMPLES))
    for col, ex in zip(cols, config.EXAMPLES):
        if col.button(ex, key=f"ex-{ex}"):
            pending = ex

for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "📈"):
        if m["role"] == "user":
            st.write(m["text"])
        else:
            render_assistant(m)

typed = st.chat_input("Ask about expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark...")
question = pending or typed
if question:
    with st.chat_message("user", avatar="🧑"):
        reply = None
        with st.spinner("Looking it up..."):
            reply = assistant.answer(question)
        shown = "Message hidden: it contained personal details." if reply.kind == "pii" else question
        st.write(shown)
    st.session_state.messages.append({"role": "user", "text": shown})
    m = {"role": "assistant", "text": reply.text, "url": reply.source_url, "date": reply.last_updated, "kind": reply.kind}
    st.session_state.messages.append(m)
    st.rerun()

st.markdown(f'<div class="foot">{html.escape(config.DISCLAIMER_LONG)}</div>', unsafe_allow_html=True)
