"""Test case 3 from spec §9: 'Show my profile' → query customers table."""
import os

import pytest
from langchain_core.messages import HumanMessage, SystemMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_show_profile_returns_customer_info():
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 1."),
            HumanMessage(content="Show my profile"),
        ]},
        config={"configurable": {"thread_id": "test-03"}},
    )
    final = state["messages"][-1].content
    assert "Alice" in final
    assert "alice@example.com" in final
