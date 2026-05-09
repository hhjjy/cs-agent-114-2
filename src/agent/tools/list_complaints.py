"""list_complaints tool — return all complaints filed by the authenticated customer.

The LLM doesn't supply a customer_id; the tool reads it from the
authenticated `state` (InjectedState). No way to list another customer's
complaints by design.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


@tool
def list_complaints(state: Annotated[dict, InjectedState]) -> dict:
    """List FORMALLY FILED complaints from the complaints table for the
    authenticated customer.

    USE THIS WHEN the user asks about complaints they've explicitly filed:
      - "Show my complaints"
      - "What complaints have I filed?"
      - "Do I have any open complaints?"
      - "List my complaints"

    DO NOT USE for:
    - Filing a NEW complaint → use `complaint_logger`
    - Broader narrative history (preferences, recurring issues observed by
      the system, "what problems have I had") → use `read_customer_memory`
      (that's the LTM/notes store; this only shows formal records).

    Returns (complaint_id, order_id, issue, status, created_at), newest
    first. Returns count=0 if customer has filed no complaints.
    """
    customer_id = state.get("customer_id")
    if customer_id is None:
        return {
            "complaints": [],
            "count": 0,
            "error": "no_auth",
            "reason": "No authenticated customer in session.",
        }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT complaint_id, order_id, issue, status, created_at "
                "FROM complaints WHERE customer_id = %s ORDER BY created_at DESC",
                (customer_id,),
            )
            rows = cur.fetchall()

    for r in rows:
        if r.get("created_at"):
            r["created_at"] = r["created_at"].isoformat()
    return {"customer_id": customer_id, "count": len(rows), "complaints": rows}
