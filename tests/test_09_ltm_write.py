"""Test case 9: 'Remember I prefer refunds' → INSERT into customer_memory."""
import os

import pytest
from langchain_core.messages import HumanMessage, SystemMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_remember_preference_writes_to_memory():
    from src.agent.db import get_conn
    from src.agent.graph import build_graph

    graph = build_graph()
    graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 1."),
            HumanMessage(content="Remember that I prefer refunds over replacements"),
        ]},
        config={"configurable": {"thread_id": "test-09"}},
    )
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mem_key, value FROM customer_memory WHERE customer_id = 1"
            )
            rows = cur.fetchall()
    assert len(rows) >= 1
    combined = " ".join(f"{r['mem_key']} {r['value']}".lower() for r in rows)
    assert "refund" in combined and "prefer" in combined
