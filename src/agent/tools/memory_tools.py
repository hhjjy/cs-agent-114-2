"""Long-term memory tools — read/write the customer_memory table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def read_customer_memory(customer_id: int) -> dict:
    """Retrieve all stored memory entries for a customer.

    Use this when the user asks about their past issues, preferences, or history.
    Also call this when the user uses words like 'again' or 'still' to detect
    repeated issues. Returns a list of {mem_key, value, created_at} entries,
    newest first.
    """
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
def write_customer_memory(customer_id: int, key: str, value: str) -> dict:
    """Store a memory entry for a customer.

    Use this when the customer states a lasting preference (e.g. 'I prefer
    refunds over replacements') or asks to be remembered for something
    ('Remember that I ...'). Choose `key` to categorize the fact:
    'preference', 'contact', 'allergy', 'issue', etc.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO customer_memory (customer_id, mem_key, value) "
                "VALUES (%s, %s, %s)",
                (customer_id, key, value),
            )
            mem_id = cur.lastrowid
    return {"success": True, "id": mem_id}
