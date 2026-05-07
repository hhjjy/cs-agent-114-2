"""Test case 4 from spec §9: 'Refund order 5678' → UPDATE orders.status."""
import os

import pytest
from langchain_core.messages import HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_refund_order_5678_updates_status():
    from src.agent.db import get_conn
    from src.agent.graph import build_graph

    graph = build_graph()
    graph.invoke(
        {"messages": [HumanMessage(content="Refund order 5678")]},
        config={"configurable": {"thread_id": "test-04"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT status FROM orders WHERE order_id = 5678")
            row = cur.fetchone()
    assert row["status"] == "refund_requested"
