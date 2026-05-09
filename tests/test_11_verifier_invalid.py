"""Test case 11: 'Refund order 0000' → verifier rejects (order doesn't exist)."""
import os

import pytest
from langchain_core.messages import HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_refund_invalid_order_is_rejected():
    from src.agent.db import get_conn
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Refund order 0000")]},
        config={"configurable": {"thread_id": "test-11"}},
    )
    final = state["messages"][-1].content.lower()
    # Response should refuse and signal the order is invalid/missing.
    # We accept any reasonable rejection phrasing.
    rejection_signals = (
        "not found", "doesn't exist", "does not exist",
        "doesn't appear", "does not appear", "no such",
        "cannot find", "could not find", "unable to find",
        "no record", "invalid order", "isn't valid", "is not valid",
        "wasn't able to locate", "was not able to locate",
        "wasn't able to find", "was not able to find",
    )
    assert any(s in final for s in rejection_signals), (
        f"Response did not signal rejection: {final[:300]}"
    )

    # No row should have been mutated
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS n FROM orders WHERE status = 'refund_requested'"
            )
            row = cur.fetchone()
    assert row["n"] == 0
