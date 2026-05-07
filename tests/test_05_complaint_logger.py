"""Test case 5: 'I want to complain about order 2222' → INSERT into complaints."""
import os

import pytest
from langchain_core.messages import HumanMessage, SystemMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_complaint_about_order_2222_inserts_record():
    from src.agent.db import get_conn
    from src.agent.graph import build_graph

    graph = build_graph()
    graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 2."),
            HumanMessage(content="I want to complain about order 2222 — the lamp arrived broken"),
        ]},
        config={"configurable": {"thread_id": "test-05"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT customer_id, order_id, issue, status FROM complaints "
                "WHERE order_id = 2222"
            )
            row = cur.fetchone()
    assert row is not None
    assert row["customer_id"] == 2
    assert row["status"] == "open"
    assert "broken" in row["issue"].lower() or "lamp" in row["issue"].lower()
