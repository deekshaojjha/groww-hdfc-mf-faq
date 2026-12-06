"""Streamlit chat UI: messages on top, input fixed at the bottom (like ChatGPT / Claude)."""
import html

import streamlit as st

from src import assistant, config, embedding

st.set_page_config(page_title="HDFC Mutual Fund FAQ", page_icon="📈", layout="centered")

st.markdown("""
<style>
.block-container {padding-top: 4.5rem; max-width: 760px;}
.fixed-note {position: fixed; top: 12px; left: 50%; transform: translateX(-50%); z-index: 999990;
  background: #E6F7F2; color: #00785C; border: 1px solid #00B386; border-radius: 999px;
  padding: 4px 14px; font-size: 13px; font-weight: 600; white-space: nowrap;}
.brand {font-size: 26px; font-weight: 700; color: #44475B; margin-bottom: 2px;}
.brand span {color: #00B386;}
.welcome {color: #7C7E8C; font-size: 16px; margin-bottom: 18px;}
.note {border-left: 4px solid #F5A623; background: #FFF8EC; padding: 10px 14px; border-radius: 6px;
  color: #44475B; margin-bottom: 6px;}
.ans {background: #F5F7FA; padding: 12px 14px; border-radius: 12px; color: #44475B; margin-bottom: 6px;}
.src a {color: #00B386; font-weight: 600; text-decoration: none;}
.foot {color: #9A9CA8; font-size: 12px; margin-top: 28px; text-align: center;}
div.stButton > button {border: 1px solid #E0E3EB; border-radius: 12px; background: #fff; color: #44475B;
  text-align: left; padding: 10px 12px; height: auto; min-height: 76px; width: 100%;}
div.stButton > button p {white-space: normal; text-align: left; line-height: 1.35;}
div.stButton > button:hover {border-color: #00B386; color: #00B386;}
</style>
<div class="fixed-note">Facts-only. No investment advice.</div>
""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="Getting ready (first start can take a minute)...")
def init() -> str:
    try:
        embedding.build_if_missing()
        return ""
    except Exception as e:  # e.g. model could not be downloaded
        return f"{type(e).__name__}: {e}"


def render_assistant(m: dict) -> None:
    css = "note" if m["kind"] in ("pii", "refusal", "returns", "out_of_scope", "clarify", "not_found", "error") else "ans"
    st.markdown(f'<div class="{css}">{html.escape(m["text"])}</div>', unsafe_allow_html=True)
    if m.get("url"):
        label = "Source" if m.get("date") else "Learn more"
        st.markdown(f'<div class="src">{label}: <a href="{m["url"]}" target="_blank">{m["url"]}</a></div>',
                    unsafe_allow_html=True)
    if m.get("date"):
        st.caption(f"Last updated from sources: {m['date']}")


err = init()
if err:
    st.error(f"The assistant could not start. {err}")
    st.stop()

if "messages" not in st.session_state:   # kept in memory only, never written to disk
    st.session_state.messages = []

st.markdown('<div class="brand">HDFC Mutual Fund <span>FAQ</span></div>', unsafe_allow_html=True)
st.markdown('<div class="welcome">Hi! Ask me facts about HDFC Large Cap, Flexi Cap, ELSS Tax Saver and Mid Cap '
            'funds. Every answer comes with its source.</div>', unsafe_allow_html=True)

pending = None
if not st.session_state.messages:
    cols = st.columns(3)
    for col, ex in zip(cols, config.EXAMPLES):
        if col.button(ex, key=f"ex-{ex}"):
            pending = ex

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            st.write(m["text"])
        else:
            render_assistant(m)

typed = st.chat_input("Ask about expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark...")
question = pending or typed
if question:
    with st.chat_message("user"):
        reply = None
        with st.spinner("Looking it up..."):
            reply = assistant.answer(question)
        shown = "Message hidden: it contained personal details." if reply.kind == "pii" else question
        st.write(shown)
    st.session_state.messages.append({"role": "user", "text": shown})
    m = {"role": "assistant", "text": reply.text, "url": reply.source_url, "date": reply.last_updated, "kind": reply.kind}
    st.session_state.messages.append(m)
    st.rerun()

st.markdown(f'<div class="foot">{config.DISCLAIMER_LONG}</div>', unsafe_allow_html=True)
