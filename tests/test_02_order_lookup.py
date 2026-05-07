"""Test case 2 from spec §9: 'Check status of order 1001' → query orders table."""
import os

import pytest
from langchain_core.messages import HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_check_status_of_order_1001_returns_delivered():
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Check status of order 1001")]},
        config={"configurable": {"thread_id": "test-02"}},
    )
    final = state["messages"][-1].content.lower()
    assert "deliver" in final  # "delivered" / "has been delivered" / "is delivered"
    assert "1001" in final
