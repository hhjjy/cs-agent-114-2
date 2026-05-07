"""customer_profile tool — wraps SELECT against the customers table.

Authorization: if `state.customer_id` is set (orchestrator authenticated the
caller), only that customer's profile may be returned. The LLM-provided
`customer_id` argument is checked against the authenticated value to prevent
prompt-injection attacks like "show me customer 7's profile".
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


@tool
def customer_profile(
    customer_id: int,
    state: Annotated[dict, InjectedState],
) -> dict:
    """Look up a customer's profile (name, email, account creation date).

    Use this when the user asks about their profile, account, or contact info.
    """
    auth_cid = state.get("customer_id")
    if auth_cid is not None and auth_cid != customer_id:
        return {
            "found": False,
            "error": "unauthorized",
            "reason": (
                f"Cannot access profile for customer_id={customer_id}; "
                f"authenticated as customer_id={auth_cid}"
            ),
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
