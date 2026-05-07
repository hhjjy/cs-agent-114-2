"""Test case 8: 'What issues have I had before?' → read customer_memory."""
import os

import pytest
from langchain_core.messages import HumanMessage, SystemMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_what_issues_have_i_had_returns_prior_complaint():
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 3."),
            HumanMessage(content="What issues have I had before?"),
        ]},
        config={"configurable": {"thread_id": "test-08"}},
    )
    final = state["messages"][-1].content.lower()
    # Customer 3 has seeded entries about late delivery and damaged packaging
    assert "late" in final or "damaged" in final or "7890" in final
