"""Deal-desk agent demo — Streamlit app.

Live mode: set ANTHROPIC_API_KEY in the environment (or .streamlit/secrets.toml)
and questions are answered by a real Claude agent with the two tools.
Stub mode (no key): the UI, retrieval display, and refusal path still run so
you can verify structure before spending API credits.
"""
import json
import os
from pathlib import Path

import streamlit as st

from guardrails import check_answerable, format_citations
from retrieval import search as search_docs
from tools import draft_followup, lookup_crm

DATA_DIR = Path(__file__).parent / "sample_data"

# ---------- Live agent availability ----------
def _secrets_key():
    try:
        return st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        return None


API_KEY = os.environ.get("ANTHROPIC_API_KEY") or _secrets_key()
if API_KEY and not os.environ.get("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = API_KEY

if API_KEY:
    from agent import get_client, run_agent_turn
    CLIENT = get_client()
    LIVE = CLIENT is not None
else:
    CLIENT, LIVE = None, False

st.set_page_config(page_title="Deal-Desk Agent", page_icon="🍕", layout="wide")
st.title("Deal-Desk Agent")
st.caption("Answers sales-rep questions from product docs — with citations. Refuses to guess.")

# ---------- Sidebar ----------
with st.sidebar:
    st.subheader("Demo data")
    st.write(f"{len(list((DATA_DIR / 'docs').glob('*.md')))} product docs · CRM: 3 companies")
    if st.button("Reset conversation"):
        st.session_state.messages = []
        st.rerun()
    st.info("Guardrail: this agent answers ONLY from the product docs "
            "and shows a citation for every claim.")
    if not LIVE:
        st.warning("Stub mode: add `ANTHROPIC_API_KEY` (env var or "
                   "`.streamlit/secrets.toml`) to enable live agent answers.")

# ---------- Chat state ----------
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("citations"):
            st.markdown(format_citations(m["citations"]))
        if m.get("email_draft"):
            with st.expander("Draft follow-up email (review before sending)"):
                st.text(m["email_draft"])

# ---------- Turn handling ----------
user_input = st.chat_input("Ask about the product, a customer, or type 'follow up with <company>'")
if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    reply, citations, email = "", [], None
    with st.chat_message("assistant"):
        if user_input.lower().startswith("follow up with"):
            # Deterministic CRM + email path (good for demos: no LLM variance)
            company = user_input.split("with", 1)[1].strip().rstrip(".?!")
            record = lookup_crm(company, data_dir=DATA_DIR)
            if record is None:
                reply = f"No CRM record found for “{company}”."
            else:
                reply = f"Here's what I have on {record['company']}:\n\n" + "\n".join(
                    f"- **{k}:** {v}" for k, v in record.items() if k != "company")
                citations = [f"CRM record: {record['company']}"]
                email = draft_followup(record)
        elif LIVE:
            # Real agent turn: Claude decides between search_docs and lookup_crm
            history = [{"role": m["role"], "content": m["content"]}
                       for m in st.session_state.messages[:-1]
                       if m["role"] in ("user", "assistant") and m["content"]]
            try:
                with st.spinner("Searching docs…"):
                    turn = run_agent_turn(CLIENT, user_input, history, DATA_DIR)
                reply = turn["content"]
                citations = turn["citations"]
            except Exception as e:  # keep the demo alive on API errors
                reply = f"⚠️ Agent error: `{type(e).__name__}` — check the API key and try again."
        else:
            # Stub mode: honest placeholder + refusal path demo
            hits = search_docs(user_input, data_dir=DATA_DIR)
            answerable, reason = check_answerable(user_input, hits)
            if answerable:
                best = hits[0]
                reply = (f"Based on **{best['doc']}**, section “{best['section']}”:\n\n"
                         f"> {best['text']}\n\n"
                         "_Stub mode — add ANTHROPIC_API_KEY for live answers._")
                citations = [f"{h['doc']} — {h['section']}" for h in hits]
            else:
                reply = ("I can only answer from the product docs, and I didn't find "
                         "anything relevant to that. Try rephrasing, or ask about "
                         "pricing, integrations, security, or a customer.")
                citations = []
        st.markdown(reply)
        if citations:
            st.markdown(format_citations(citations))
        if email:
            with st.expander("Draft follow-up email (review before sending)"):
                st.text(email)

    st.session_state.messages.append({"role": "assistant", "content": reply,
                                      "citations": citations, "email_draft": email})
