from __future__ import annotations

import uuid
import streamlit as st
from dotenv import load_dotenv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
from src.orchestrator import ask

st.set_page_config(page_title="Cold Chain FDE Learning Console", page_icon="🧊", layout="wide")
st.title("🧊 Cold Chain Logistics — FDE Assistant")
st.caption("Learning POC: SQL Server + Pinecone SOP retrieval + current weather + LangGraph")
st.warning(
    "Training environment only. The sample SOP contains fictional thresholds. "
    "Do not use this assistant for real cargo release or safety decisions."
)

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.subheader("Session")
    st.code(st.session_state.thread_id[:12])
    if st.button("Start new session"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.rerun()
    st.markdown("---")
    st.caption("POC note: Streamlit UI has no user SSO/RBAC. Restrict network access; add enterprise identity before production.")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask about fleet telemetry, a route, temperature compliance or an SOP...")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Checking approved tools and sources..."):
            try:
                answer = ask(question, st.session_state.thread_id)
            except Exception as exc:
                answer = f"The request failed: {type(exc).__name__}: {exc}"
            st.markdown(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
