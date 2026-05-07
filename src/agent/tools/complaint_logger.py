"""complaint_logger tool — INSERT into complaints table.

Authorization: complaints can only be filed by the authenticated customer
against their own orders. The `issue` text is capped to prevent abuse.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


# Hard cap on free-text issue field (defense against disk-fill abuse).
# Must match or be smaller than the schema's column capacity.
MAX_ISSUE_LEN = 1000


@tool
def complaint_logger(
    customer_id: int,
    order_id: int,
    issue: str,
    state: Annotated[dict, InjectedState],
) -> dict:
    """Log a customer complaint against an order.

    Use this when the customer expresses dissatisfaction or wants to file a complaint.
    `issue` should be a concise description of the problem in the customer's words.
    """
    auth_cid = state.get("customer_id")
    if auth_cid is not None and auth_cid != customer_id:
        return {
            "success": False,
            "reason": (
                f"Cannot file complaint as customer_id={customer_id}; "
                f"authenticated as customer_id={auth_cid}"
            ),
        }

    if len(issue) > MAX_ISSUE_LEN:
        issue = issue[:MAX_ISSUE_LEN] + "...[truncated]"

    with get_conn() as conn:
        with conn.cursor() as cur:
            # Verify the order exists and (if authenticated) belongs to the caller.
            cur.execute(
                "SELECT customer_id FROM orders WHERE order_id = %s",
                (order_id,),
            )
            order_row = cur.fetchone()
            if order_row is None:
                return {"success": False, "reason": f"Order {order_id} not found"}
            if auth_cid is not None and order_row["customer_id"] != auth_cid:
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
                (customer_id, order_id, issue, ),
            )
            complaint_id = cur.lastrowid
    return {"success": True, "complaint_id": complaint_id, "status": "open"}
