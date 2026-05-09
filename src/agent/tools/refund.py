"""refund tool — sets order status to 'refund_requested' if eligible.

Authorization: if `state.customer_id` is set, only the owner of the order may
trigger a refund. Without state-side auth (some unit tests), the tool runs
permissively but still enforces the status precondition.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import Field

from src.agent.db import get_conn


@tool
def refund(
    order_id: Annotated[int, Field(
        description="The numeric order ID to refund (positive integer).",
    )],
    state: Annotated[dict, InjectedState],
) -> dict:
    """Initiate a refund for one of the authenticated customer's orders.

    USE THIS WHEN the user wants to refund a specific order:
      - "Refund order 5678"
      - "I want my money back for 1001"
      - "Cancel and refund 7890"

    For CONDITIONAL refunds like "refund X if delivered", FIRST call
    `order_lookup(X)` to verify the status, THEN call this tool only if
    the precondition is met.

    DO NOT USE for browsing orders or filing complaints (use `list_orders`
    / `complaint_logger` instead).

    PRECONDITIONS:
    - Only orders with status 'delivered' or 'shipped' can be refunded
    - Order must belong to the authenticated customer

    Returns success=True with new_status='refund_requested' on success,
    or success=False with `reason` if the precondition fails.
    """
    auth_cid = state.get("customer_id")
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT customer_id, status FROM orders WHERE order_id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if row is None:
                return {"success": False, "reason": f"Order {order_id} not found"}
            if auth_cid is not None and row["customer_id"] != auth_cid:
                return {
                    "success": False,
                    "reason": (
                        f"Order {order_id} belongs to a different customer; "
                        f"authenticated as customer_id={auth_cid}"
                    ),
                }
            if row["status"] not in ("delivered", "shipped"):
                return {
                    "success": False,
                    "reason": f"Order {order_id} has status '{row['status']}' — refund not allowed",
                }
            cur.execute(
                "UPDATE orders SET status = 'refund_requested' WHERE order_id = %s",
                (order_id,),
            )
    return {"success": True, "order_id": order_id, "new_status": "refund_requested"}
