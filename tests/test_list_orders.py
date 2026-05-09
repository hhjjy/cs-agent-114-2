"""Tests for the list_orders tool — both direct invocation and end-to-end."""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from src.agent.tools.list_orders import list_orders


# ---------- Direct tool invocation (no LLM, deterministic) ----------


class TestListOrdersDirect:
    def test_returns_authenticated_customers_orders(self):
        """Customer 1 (Alice) has 2 seeded orders: 12345 and 1001."""
        result = list_orders.invoke({"state": {"customer_id": 1}})
        assert result["count"] == 2
        order_ids = {o["order_id"] for o in result["orders"]}
        assert order_ids == {12345, 1001}

    def test_other_customers_orders_excluded(self):
        """Customer 1 should not see Bob's or Carol's orders."""
        result = list_orders.invoke({"state": {"customer_id": 1}})
        order_ids = {o["order_id"] for o in result["orders"]}
        assert 5678 not in order_ids  # Bob's
        assert 7890 not in order_ids  # Carol's

    def test_empty_when_customer_has_no_orders(self):
        """A customer with no orders returns count=0."""
        result = list_orders.invoke({"state": {"customer_id": 9999}})
        assert result["count"] == 0
        assert len(result["orders"]) == 0

    def test_no_auth_returns_error(self):
        """Without authenticated session, tool fails closed."""
        result = list_orders.invoke({"state": {}})
        assert result["count"] == 0
        assert result["error"] == "no_auth"


# ---------- End-to-end via the graph (LLM picks the tool) ----------


@pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)
def test_show_my_orders_triggers_list_orders():
    """When the user asks for their orders generically, the LLM should pick
    list_orders rather than asking for an order_id."""
    from src.agent.graph import build_graph

    graph = build_graph()
    state = graph.invoke(
        {
            "messages": [HumanMessage(content="Show me all my orders")],
            "customer_id": 1,
        },
        config={"configurable": {"thread_id": "test-list-orders"}},
    )
    tools_called = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "list_orders" in tools_called

    final = state["messages"][-1].content.lower()
    # Alice has 2 orders — "Wireless Headphones" (12345) and "USB-C Cable" (1001)
    assert "12345" in final or "1001" in final or "headphones" in final or "usb" in final
