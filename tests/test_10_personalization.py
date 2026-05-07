"""Test case 10: 'My order is late again' (customer 3 has prior late_delivery memory)
  → agent acknowledges this is a repeat issue."""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_my_order_is_late_again_detects_repeated_issue():
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [
            SystemMessage(content="The current customer_id is 3."),
            HumanMessage(content="My order is late again"),
        ]},
        config={"configurable": {"thread_id": "test-10"}},
    )
    # Verify read_customer_memory was called
    tools_called = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "read_customer_memory" in tools_called

    final = state["messages"][-1].content.lower()
    # Should acknowledge the repeat / pattern
    assert any(w in final for w in ("again", "previous", "before", "repeat", "pattern", "history"))
