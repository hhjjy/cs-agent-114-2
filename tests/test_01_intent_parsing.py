"""Test case 1: 'Where is my order 12345?' → planner emits order_lookup with order_id=12345."""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_intent_extracts_order_id_12345():
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {"messages": [HumanMessage(content="Where is my order 12345?")]},
        config={"configurable": {"thread_id": "test-01"}},
    )

    tool_call = None
    for msg in state["messages"]:
        if isinstance(msg, AIMessage) and msg.tool_calls:
            tool_call = msg.tool_calls[0]
            break
    assert tool_call is not None, "Planner did not emit any tool call"
    assert tool_call["name"] == "order_lookup"
    assert tool_call["args"]["order_id"] == 12345

    # Final response should mention shipped status (12345 is shipped, not delivered)
    final = state["messages"][-1].content.lower()
    assert "ship" in final
