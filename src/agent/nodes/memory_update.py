"""Memory Update node — observes recent tool results and flags memory-affecting ops.

Spec §2.2 places this node between Tool Node and Verifier Node:

    User Input → Planner → Tool → Memory Update → Verifier → Final Response

In our design, the actual memory writes happen through the
`write_customer_memory` tool (LLM-driven, see PLANNER_SYSTEM rules) and
short-term memory is auto-checkpointed by LangGraph. This node is the
observability layer that the spec architecture calls for: it tags whether
a memory-affecting tool was just executed so the Streamlit reasoning trace
can surface it, and so a future iteration could hook in auto-LTM logging
(e.g. record every refund as a customer_memory entry without the LLM
having to ask).
"""
from __future__ import annotations

from langchain_core.messages import ToolMessage

from src.agent.state import AgentState


# Tools that touch memory directly, plus tools whose effects are worth
# remembering for personalization (refund history, prior complaints).
MEMORY_AFFECTING_TOOLS: set[str] = {
    "write_customer_memory",
    "read_customer_memory",
    "refund",
    "complaint_logger",
}


def memory_update(state: AgentState) -> dict:
    """Tag whether the latest tool execution affected memory."""
    recent_tools = [m for m in state["messages"][-5:] if isinstance(m, ToolMessage)]
    affected = [tm.name for tm in recent_tools if tm.name in MEMORY_AFFECTING_TOOLS]
    if affected:
        return {
            "memory_updated": True,
            "memory_update_reason": f"Memory-affecting tools: {', '.join(affected)}",
        }
    return {"memory_updated": False, "memory_update_reason": None}
