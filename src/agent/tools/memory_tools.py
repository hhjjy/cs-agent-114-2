"""Long-term memory tools — read/write the customer_memory table.

Authorization: customer_memory is per-customer. The authenticated customer
can only read/write their own memory; cross-customer access is blocked.
The free-text `value` field is length-capped to prevent abuse.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


MAX_VALUE_LEN = 1000
MAX_KEY_LEN = 100  # matches schema mem_key VARCHAR(100)


@tool
def read_customer_memory(
    customer_id: int,
    state: Annotated[dict, InjectedState],
) -> dict:
    """Retrieve all stored memory entries for a customer.

    Use this when the user asks about their past issues, preferences, or history.
    Also call this when the user uses words like 'again' or 'still' to detect
    repeated issues. Returns a list of {mem_key, value, created_at} entries,
    newest first.
    """
    auth_cid = state.get("customer_id")
    if auth_cid is not None and auth_cid != customer_id:
        return {
            "customer_id": customer_id,
            "entries": [],
            "error": "unauthorized",
            "reason": (
                f"Cannot read memory for customer_id={customer_id}; "
                f"authenticated as customer_id={auth_cid}"
            ),
        }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mem_key, value, created_at FROM customer_memory "
                "WHERE customer_id = %s ORDER BY created_at DESC",
                (customer_id,),
            )
            rows = cur.fetchall()
    for r in rows:
        if r.get("created_at"):
            r["created_at"] = r["created_at"].isoformat()
    return {"customer_id": customer_id, "entries": rows}


@tool
def write_customer_memory(
    customer_id: int,
    key: str,
    value: str,
    state: Annotated[dict, InjectedState],
) -> dict:
    """Store a memory entry for a customer.

    Use this when the customer states a lasting preference (e.g. 'I prefer
    refunds over replacements') or asks to be remembered for something
    ('Remember that I ...'). Choose `key` to categorize the fact:
    'preference', 'contact', 'allergy', 'issue', etc.
    """
    auth_cid = state.get("customer_id")
    if auth_cid is not None and auth_cid != customer_id:
        return {
            "success": False,
            "reason": (
                f"Cannot write memory for customer_id={customer_id}; "
                f"authenticated as customer_id={auth_cid}"
            ),
        }

    # Cap free-text fields against abuse.
    if len(key) > MAX_KEY_LEN:
        key = key[:MAX_KEY_LEN]
    if len(value) > MAX_VALUE_LEN:
        value = value[:MAX_VALUE_LEN] + "...[truncated]"

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO customer_memory (customer_id, mem_key, value) "
                "VALUES (%s, %s, %s)",
                (customer_id, key, value),
            )
            mem_id = cur.lastrowid
    return {"success": True, "id": mem_id}
