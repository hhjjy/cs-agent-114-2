"""LangGraph state shape."""
from __future__ import annotations

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    messages: Annotated[list[BaseMessage], add_messages]
    customer_id: int | None
    last_order_id: int | None
    verifier_verdict: Literal["pass", "fail"] | None
    verifier_reason: str | None
