"""customer_profile tool — wraps SELECT against the customers table.

Authorization model (post-refactor): the LLM never specifies a `customer_id`.
The tool reads the authenticated `customer_id` directly from `state`
(injected by LangGraph). Cross-customer prompt-injection is now impossible
by design — there is no LLM-controlled `customer_id` parameter to corrupt.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


@tool
def customer_profile(
    state: Annotated[dict, InjectedState],
) -> dict:
    """Look up the authenticated customer's profile (name, email, signup date).

    USE THIS WHEN the user asks about their own basic account info:
      - "Show my profile"
      - "What's my email on file?"
      - "When did I sign up?"
      - "My account details"

    DO NOT USE for:
    - Their orders → `list_orders` or `order_lookup`
    - Their complaints → `list_complaints`
    - Their preferences/history → `read_customer_memory`

    No arguments — the customer's identity is determined by the
    authenticated session, not by the LLM.

    Returns found=True with name/email/created_at, or found=False with
    `error="no_auth"` if no session.
    """
    customer_id = state.get("customer_id")
    if customer_id is None:
        return {
            "found": False,
            "error": "no_auth",
            "reason": "No authenticated customer in session.",
        }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT customer_id, name, email, created_at "
                "FROM customers WHERE customer_id = %s",
                (customer_id,),
            )
            row = cur.fetchone()
    if row is None:
        return {"found": False, "customer_id": customer_id}
    if row.get("created_at"):
        row["created_at"] = row["created_at"].isoformat()
    return {"found": True, **row}
