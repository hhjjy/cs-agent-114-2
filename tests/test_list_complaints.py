"""Tests for the list_complaints tool."""
import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from src.agent.tools.complaint_logger import complaint_logger
from src.agent.tools.list_complaints import list_complaints


# ---------- Direct tool invocation ----------


class TestListComplaintsDirect:
    def test_empty_when_no_complaints_filed(self):
        """A customer with no filed complaints returns count=0."""
        result = list_complaints.invoke({"state": {"customer_id": 1}})
        assert result["count"] == 0
        assert len(result["complaints"]) == 0

    def test_returns_filed_complaints(self):
        """File a complaint, then list — it should appear."""
        # Bob (customer 2) files a complaint about order 2222
        complaint_logger.invoke({
            "order_id": 2222,
            "issue": "Test complaint for list test",
            "state": {"customer_id": 2},
        })

        result = list_complaints.invoke({"state": {"customer_id": 2}})
        assert result["count"] >= 1
        bobs_complaints = [c for c in result["complaints"] if c["order_id"] == 2222]
        assert len(bobs_complaints) >= 1

    def test_other_customers_complaints_excluded(self):
        """Bob's complaint should not appear when listing as customer 1."""
        complaint_logger.invoke({
            "order_id": 2222,
            "issue": "Bob complaint, isolation test",
            "state": {"customer_id": 2},
        })
        result = list_complaints.invoke({"state": {"customer_id": 1}})
        assert result["count"] == 0

    def test_no_auth_returns_error(self):
        result = list_complaints.invoke({"state": {}})
        assert result["count"] == 0
        assert result["error"] == "no_auth"


# ---------- End-to-end via the graph ----------


@pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)
def test_show_my_complaints_triggers_list_complaints():
    """When the user asks 'show my complaints' the LLM should pick
    list_complaints rather than read_customer_memory."""
    from src.agent.graph import build_graph

    # Seed: Bob (customer 2) files a complaint
    complaint_logger.invoke({
        "order_id": 2222,
        "issue": "End-to-end test complaint",
        "state": {"customer_id": 2},
    })

    graph = build_graph()
    state = graph.invoke(
        {
            "messages": [HumanMessage(content="Show me all my complaints")],
            "customer_id": 2,
        },
        config={"configurable": {"thread_id": "test-list-complaints"}},
    )
    tools_called = [
        tc["name"]
        for msg in state["messages"]
        if isinstance(msg, AIMessage)
        for tc in (msg.tool_calls or [])
    ]
    assert "list_complaints" in tools_called
