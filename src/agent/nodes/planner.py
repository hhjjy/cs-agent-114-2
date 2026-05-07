"""Planner node — LLM with bound tools. Decides which tool(s) to call or answers directly."""
from __future__ import annotations

from langchain_core.messages import SystemMessage

from src.agent.llm import get_llm
from src.agent.state import AgentState


PLANNER_SYSTEM = """You are an intelligent customer service agent for an e-commerce store.

You have access to tools that query a MySQL database. When the user asks about
orders, complaints, refunds, or their profile, call the appropriate tool.

Rules:
- Always call a tool to retrieve real data; never guess order details.
- After tool results come back, generate a clear, concise reply for the customer.
- If a tool says found=false, tell the user the order/customer doesn't exist.
- Be helpful and professional. Address the customer directly.

Multi-step reasoning:
- If the user says "refund X if delivered" or any conditional, FIRST call order_lookup
  to verify the condition, THEN call refund only if the condition is met.
- If the user says "cancel it" or "refund it" without specifying an order, use the
  most recent order_id from the conversation context.

Memory:
- When the user says "remember", "I prefer", or states a lasting fact, call
  write_customer_memory with key='preference' and value capturing what they said.
- If the user uses words like "again" or "still", check read_customer_memory
  to find related prior issues and acknowledge them in your response.
"""


def make_planner_node(tools: list):
    llm = get_llm().bind_tools(tools)

    def planner(state: AgentState) -> dict:
        messages = [SystemMessage(content=PLANNER_SYSTEM)] + list(state["messages"])
        response = llm.invoke(messages)
        return {"messages": [response]}

    return planner
