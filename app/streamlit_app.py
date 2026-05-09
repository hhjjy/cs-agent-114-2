"""Streamlit chat interface for the customer service agent.

Two columns: chat on the left, reasoning trace on the right.
Sidebar: customer selector, reset button, current thread_id.
"""
from __future__ import annotations

import json
import uuid

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from langchain_core.messages import (  # noqa: E402
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from src.agent.db import get_conn  # noqa: E402
from src.agent.graph import build_graph  # noqa: E402


st.set_page_config(page_title="Customer Service Agent", layout="wide")


def build_greeting(customer_name: str) -> str:
    """Static welcome message shown when chat history is empty.

    Pure UI sugar — not sent to the LLM, costs nothing per session. Lists
    what the agent can actually do so users aren't staring at an empty box
    wondering what to type.
    """
    return (
        f"Hi {customer_name}! 👋 I'm your customer service assistant. "
        f"Here's what I can help you with:\n\n"
        "📦 **Track orders** — *\"Where is my order 1001?\"*\n\n"
        "💰 **Process refunds** — *\"Refund order 5678 if it has been delivered\"*\n\n"
        "📝 **File complaints** — *\"I want to complain about order 2222\"*\n\n"
        "👤 **Look up your profile** — *\"Show my profile\"*\n\n"
        "🧠 **Remember preferences** — *\"Remember I prefer email contact\"*\n\n"
        "📜 **Recall past issues** — *\"What problems have I had before?\"*\n\n"
        "Just type your question below — I'll figure out the rest."
    )


@st.cache_resource
def _graph():
    return build_graph()


@st.cache_data(ttl=60)
def _list_customers() -> list[dict]:
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT customer_id, name FROM customers ORDER BY customer_id")
            return cur.fetchall()


# ---------- Sidebar ----------
st.sidebar.title("Session")
customers = _list_customers()
if not customers:
    st.sidebar.error("No customers seeded — check Docker Compose.")
    st.stop()

opts = {f"{c['customer_id']} — {c['name']}": c["customer_id"] for c in customers}
choice = st.sidebar.selectbox("Customer", list(opts.keys()))
customer_id = opts[choice]
customer_name = next(
    (c["name"] for c in customers if c["customer_id"] == customer_id),
    "there",
)

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "history" not in st.session_state:
    st.session_state.history = []
if "trace" not in st.session_state:
    st.session_state.trace = []

# When the user switches customer in the sidebar, start a fresh conversation.
# A stale greeting addressed to the previous customer would be confusing, and
# the LangGraph thread state belongs to that customer's session anyway.
prev_customer = st.session_state.get("prev_customer_id")
if prev_customer is not None and prev_customer != customer_id:
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.history = []
    st.session_state.trace = []
st.session_state.prev_customer_id = customer_id

# Seed the welcoming first turn whenever there's no conversation yet.
if not st.session_state.history:
    st.session_state.history.append(("assistant", build_greeting(customer_name)))

st.sidebar.write(f"**thread_id:** `{st.session_state.thread_id[:8]}…`")
if st.sidebar.button("🔄 Reset session"):
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.history = []
    st.session_state.trace = []
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.caption(
    "Try queries like:\n"
    "- Where is my order 12345?\n"
    "- Refund order 5678\n"
    "- I want to complain about order 2222\n"
    "- Refund order 7890 if delivered\n"
    "- What issues have I had before?\n"
    "- Refund order 0000  *(should reject)*"
)


# ---------- Layout ----------
col_chat, col_trace = st.columns([3, 2])

with col_chat:
    st.title("Customer Service Agent")
    for role, content in st.session_state.history:
        with st.chat_message(role):
            st.markdown(content)
    user_input = st.chat_input("Ask anything…")

with col_trace:
    st.title("Reasoning trace")
    if not st.session_state.trace:
        st.caption("Tool calls, results, and verifier verdict will appear here.")
    for entry in st.session_state.trace:
        with st.expander(entry["title"], expanded=False):
            st.code(entry["body"], language=entry.get("lang", "json"))


# ---------- Handle input ----------
# F02 mitigation: cap user input length to bound prompt size and cost.
MAX_USER_INPUT_LEN = 2000

if user_input:
    if len(user_input) > MAX_USER_INPUT_LEN:
        st.warning(f"Message truncated to {MAX_USER_INPUT_LEN} characters.")
        user_input = user_input[:MAX_USER_INPUT_LEN]

    st.session_state.history.append(("user", user_input))
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}

    # The planner node now injects "customer_id = X" directly into its system
    # prompt on every turn (see nodes/planner.py), so we no longer need to
    # send a separate SystemMessage from Streamlit. Just the user input.
    initial_msgs = [HumanMessage(content=user_input)]

    # F01 mitigation: pass customer_id in state so tools enforce auth via
    # InjectedState — immune to prompt injection because the LLM never sees
    # this state field.
    invoke_input = {"messages": initial_msgs, "customer_id": customer_id}

    with st.spinner("Thinking…"):
        state = _graph().invoke(invoke_input, cfg)

    # Build trace from this turn
    new_trace: list[dict] = []
    for msg in state["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            for tc in msg.tool_calls:
                new_trace.append({
                    "title": f"🛠 Tool call: {tc['name']}",
                    "body": json.dumps(tc["args"], indent=2),
                })
        elif isinstance(msg, ToolMessage):
            try:
                pretty = json.dumps(json.loads(str(msg.content)), indent=2)
            except (ValueError, TypeError):
                pretty = str(msg.content)
            new_trace.append({
                "title": f"📥 Tool result: {msg.name}",
                "body": pretty[:2000],
            })

    if state.get("memory_updated"):
        new_trace.append({
            "title": "🧠 Memory Update",
            "body": state.get("memory_update_reason") or "(no reason recorded)",
            "lang": "text",
        })

    verdict = state.get("verifier_verdict")
    if verdict:
        emoji = "✅" if verdict == "pass" else "🚫"
        new_trace.append({
            "title": f"{emoji} Verifier: {verdict}",
            "body": state.get("verifier_reason") or "(no reason recorded)",
            "lang": "text",
        })

    st.session_state.trace = new_trace

    final = state["messages"][-1].content
    st.session_state.history.append(("assistant", final))
    st.rerun()
