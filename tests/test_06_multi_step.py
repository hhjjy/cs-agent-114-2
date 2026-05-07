"""Test case 6: 'Refund order 7890 if delivered' → check status, then refund."""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_refund_if_delivered_checks_first_then_refunds():
    from src.agent.db import get_conn
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Refund order 7890 if it has been delivered")]},
        config={"configurable": {"thread_id": "test-06"}},
    )
    tool_calls = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "order_lookup" in tool_calls, "Should look up order status first"
    assert "refund" in tool_calls, "Should refund after confirming delivered status"

    # Side effect should have happened
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM orders WHERE order_id = 7890")
            row = cur.fetchone()
    assert row["status"] == "refund_requested"
