"""LangGraph wiring."""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from src.agent.nodes.planner import make_planner_node
from src.agent.nodes.respond import respond
from src.agent.nodes.verifier import verifier
from src.agent.state import AgentState
from src.agent.tools.complaint_logger import complaint_logger
from src.agent.tools.customer_profile import customer_profile
from src.agent.tools.memory_tools import read_customer_memory, write_customer_memory
from src.agent.tools.order_lookup import order_lookup
from src.agent.tools.refund import refund


def build_graph(checkpointer=None):
    """Compile the agent graph: planner ↔ tools loop, then respond.

    Pass a checkpointer for persistence across invocations sharing a thread_id;
    defaults to in-memory.
    """
    tools = [
        order_lookup,
        customer_profile,
        refund,
        complaint_logger,
        read_customer_memory,
        write_customer_memory,
    ]

    g = StateGraph(AgentState)
    g.add_node("planner", make_planner_node(tools))
    g.add_node("tools", ToolNode(tools))
    g.add_node("verifier", verifier)
    g.add_node("respond", respond)

    g.add_edge(START, "planner")
    g.add_conditional_edges(
        "planner",
        tools_condition,
        {"tools": "tools", END: "respond"},
    )
    g.add_edge("tools", "verifier")
    g.add_edge("verifier", "planner")
    g.add_edge("respond", END)

    return g.compile(checkpointer=checkpointer or MemorySaver())
