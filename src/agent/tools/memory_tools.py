"""Long-term memory tools — read/write the customer_memory table.

Authorization model (post-refactor): the LLM never sees `customer_id`. Both
tools operate on the authenticated customer in `state`. Cross-customer
prompt injection is impossible by design.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import Field

from src.agent.db import get_conn


MAX_VALUE_LEN = 1000
MAX_KEY_LEN = 100  # matches schema mem_key VARCHAR(100)


@tool
def read_customer_memory(
    state: Annotated[dict, InjectedState],
) -> dict:
    """Retrieve all NARRATIVE memory entries for the authenticated customer.

    USE THIS WHEN the user references their broader history or recurring
    patterns:
      - "What problems have I had before?"
      - "My order is late again"
      - "Why is this still happening?"
      - Any phrasing with "again" / "still" / "before" / "as usual"

    DO NOT USE for:
    - Formally filed complaint records → use `list_complaints` instead
      (the complaints table is for structured incident records; this LTM
      store is for free-form preferences and observed patterns)
    - Looking up specific orders → use `order_lookup` or `list_orders`

    Returns a list of {mem_key, value, created_at} entries, newest first.
    Scoped automatically to the logged-in customer.
    """
    customer_id = state.get("customer_id")
    if customer_id is None:
        return {
            "entries": [],
            "error": "no_auth",
            "reason": "No authenticated customer in session.",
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
    key: Annotated[str, Field(
        description=(
            "Short category label for the memory. Prefer common keys: "
            "'preference', 'allergy', 'contact', 'late_delivery', 'complaint'. "
            f"Aim for under {MAX_KEY_LEN} chars; longer keys are truncated."
        ),
    )],
    value: Annotated[str, Field(
        description=(
            f"The fact or preference to remember, in the customer's own words. "
            f"Aim for under {MAX_VALUE_LEN} chars; longer values are truncated."
        ),
    )],
    state: Annotated[dict, InjectedState],
) -> dict:
    """Store a narrative memory entry for the authenticated customer.

    USE THIS WHEN the user expresses a lasting preference or asks to be
    remembered for something:
      - "Remember that I prefer email contact"
      - "I always want refunds, not replacements"
      - "Note that I'm allergic to peanuts"

    DO NOT USE for:
    - Formal complaints (which need a record + status) → use `complaint_logger`
    - Transient queries (just answering "where is order 1001?")

    The entry is automatically associated with the logged-in customer.
    Returns success=True with the new entry id.
    """
    customer_id = state.get("customer_id")
    if customer_id is None:
        return {"success": False, "reason": "No authenticated customer in session."}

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
