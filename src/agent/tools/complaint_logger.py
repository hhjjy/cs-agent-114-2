"""complaint_logger tool — INSERT into complaints table.

Authorization model (post-refactor): the LLM only supplies the `order_id` and
`issue` text. The `customer_id` is read from authenticated `state`. The order
must belong to that customer; cross-customer attacks are blocked at the DB
join, not at an LLM-arg comparison.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import Field

from src.agent.db import get_conn


# Hard cap on free-text issue field (defense against disk-fill abuse).
# Must match or be smaller than the schema's column capacity.
MAX_ISSUE_LEN = 1000


@tool
def complaint_logger(
    order_id: Annotated[int, Field(
        description="The numeric order ID being complained about (positive integer).",
    )],
    issue: Annotated[str, Field(
        description=(
            f"Concise description of the problem in the customer's own words. "
            f"Aim for under {MAX_ISSUE_LEN} characters; longer text will be "
            f"silently truncated by the tool."
        ),
    )],
    state: Annotated[dict, InjectedState],
) -> dict:
    """File a NEW complaint against one of the authenticated customer's orders.

    USE THIS WHEN the user wants to formally record a problem:
      - "I want to complain about order 2222"
      - "Order 5678 came damaged"
      - "Please file a complaint about my last order"

    DO NOT USE for:
    - Browsing existing complaints → use `list_complaints` instead
    - Storing a casual preference or fact → use `write_customer_memory` instead
    - Looking up the customer's general history → use `read_customer_memory`

    The complaint is automatically associated with the logged-in customer.
    The order must belong to the customer or this fails closed.

    Returns success=True with complaint_id, or success=False with `reason`
    if the order doesn't exist, doesn't belong to the customer, or no auth.
    """
    auth_cid = state.get("customer_id")
    if auth_cid is None:
        return {"success": False, "reason": "No authenticated customer in session."}

    if len(issue) > MAX_ISSUE_LEN:
        issue = issue[:MAX_ISSUE_LEN] + "...[truncated]"

    with get_conn() as conn:
        with conn.cursor() as cur:
            # Verify the order exists and belongs to the authenticated caller.
            cur.execute(
                "SELECT customer_id FROM orders WHERE order_id = %s",
                (order_id,),
            )
            order_row = cur.fetchone()
            if order_row is None:
                return {"success": False, "reason": f"Order {order_id} not found"}
            if order_row["customer_id"] != auth_cid:
                return {
                    "success": False,
                    "reason": (
                        f"Order {order_id} belongs to a different customer; "
                        f"cannot file complaint"
                    ),
                }
            cur.execute(
                "INSERT INTO complaints (customer_id, order_id, issue, status) "
                "VALUES (%s, %s, %s, 'open')",
                (auth_cid, order_id, issue),
            )
            complaint_id = cur.lastrowid
    return {"success": True, "complaint_id": complaint_id, "status": "open"}
