"""Test case 7: STM — 'Cancel it' after a prior order query reuses the order_id.

Spec §9 row 7: 'Use previous order_id'. We verify the agent demonstrates
knowledge of order 5678 in its turn-2 response without re-asking — this
proves the checkpointer carried the prior turn's context. The agent's
choice to confirm before cancelling is good customer-service behavior;
what matters for STM is that 5678 is recalled.
"""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage


pytestmark = pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)


def test_cancel_it_uses_prior_order_id():
    from src.agent.graph import build_graph

    graph = build_graph()
    cfg = {"configurable": {"thread_id": "test-07"}}

    # Turn 1 — establish order context
    state1 = graph.invoke(
        {"messages": [HumanMessage(content="Check status of order 5678")]}, cfg
    )
    state2 = graph.invoke(
        {"messages": [HumanMessage(content="Cancel it")]}, cfg
    )

    # New messages produced by turn 2
    new_msgs = state2["messages"][len(state1["messages"]):]

    # Either the agent calls a tool with order_id=5678, OR mentions 5678 in text.
    # Both prove STM resolved "it" to the prior order.
    used_5678 = False
    for msg in new_msgs:
        if isinstance(msg, AIMessage):
            for tc in (msg.tool_calls or []):
                if tc.get("args", {}).get("order_id") == 5678:
                    used_5678 = True
            if "5678" in (msg.content or ""):
                used_5678 = True

    assert used_5678, (
        "Agent should reference order 5678 in turn 2 (proving STM). "
        f"Turn 2 messages: {[(type(m).__name__, getattr(m, 'content', '')[:200]) for m in new_msgs]}"
    )
