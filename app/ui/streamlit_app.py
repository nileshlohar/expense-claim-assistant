"""Streamlit chat UI (module M4):  streamlit run app/ui/streamlit_app.py

Talks to the FastAPI service at API_URL; if the API is not reachable it falls back to an in-process
dialogue manager so the demo still works. The sidebar shows the live dialogue state (stage, pending slot,
claim items, policy totals, citations) which is useful for explaining the architecture in the demo video.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import httpx
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.config import DATA_DIR  # noqa: E402

API_URL = os.environ.get("API_URL", "http://localhost:8000")
EMPLOYEES = json.loads((DATA_DIR / "employees.json").read_text())

st.set_page_config(page_title="ClaimBot - Expense Claim Assistant", page_icon="🧾", layout="wide")


@st.cache_resource
def _local_manager():
    from app.factory import build_manager
    return build_manager()


def call_backend(message: str, session_id: str | None, employee_id: str | None) -> dict:
    payload = {"message": message, "session_id": session_id, "employee_id": employee_id}
    try:
        r = httpx.post(f"{API_URL}/chat", json=payload, timeout=60)
        r.raise_for_status()
        st.session_state.mode = f"API ({API_URL})"
        return r.json()
    except (httpx.HTTPError, OSError):
        st.session_state.mode = "in-process (API not reachable)"
        res = _local_manager().handle(session_id, message, employee_id=employee_id)
        s = res.state
        return {"session_id": res.session_id, "reply": res.reply, "stage": s.stage.value, "intent": res.nlu.intent,
                "pending_slot": s.pending_slot, "claim": s.claim.model_dump(mode="json"),
                "assessment": s.last_assessment.model_dump(mode="json") if s.last_assessment else None,
                "citations": res.citations, "latency_ms": res.latency_ms}


def reset():
    for k in ("session_id", "messages", "last"):
        st.session_state.pop(k, None)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.title("🧾 ClaimBot")
    st.caption("Expense claim assistant - Phase I")
    labels = {f"{e['employee_id']} - {e['name']} ({e['grade']})": e["employee_id"] for e in EMPLOYEES}
    choice = st.selectbox("Signed in as (synthetic employee)", ["(let the bot ask me)"] + list(labels))
    employee_id = labels.get(choice)
    if st.button("New conversation"):
        reset()
        st.rerun()
    st.divider()
    st.subheader("Dialogue state")
    last = st.session_state.get("last")
    if last:
        st.write(f"**Stage:** {last['stage']}  \n**Intent:** {last['intent']}  \n**Awaiting:** {last['pending_slot'] or '-'}")
        items = last["claim"].get("items", [])
        if items:
            st.dataframe([{k: v for k, v in it.items() if k in ("category", "amount", "currency", "date", "nights", "receipt_ref")}
                          for it in items], hide_index=True)
        a = last.get("assessment")
        if a:
            st.metric("Reimbursable (INR)", f"{a['total_reimbursable_inr']:,.0f}", f"claimed {a['total_claimed_inr']:,.0f}", delta_color="off")
            st.caption(f"Approval: {a['approval_tier']}  |  Status: {a['status']}")
        if last.get("citations"):
            st.caption("Cited: " + ", ".join(last["citations"]))
        st.caption(f"Latency {last['latency_ms']} ms  |  Mode: {st.session_state.get('mode', '-')}")
    else:
        st.caption("Send a message to start.")

# ---------------------------------------------------------------- chat
st.header("Expense claim assistant")
st.session_state.setdefault("messages", [{"role": "assistant", "content":
    "Hi, I'm ClaimBot. Tell me what you'd like to claim, for example: **taxi ₹450 yesterday**."}])
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"].replace("\n", "  \n"))

if prompt := st.chat_input("Type your message..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    resp = call_backend(prompt, st.session_state.get("session_id"), employee_id if "session_id" not in st.session_state else None)
    st.session_state.session_id = resp["session_id"]
    st.session_state.last = resp
    st.session_state.messages.append({"role": "assistant", "content": resp["reply"]})
    st.rerun()
