"""refund tool — sets order status to 'refund_requested' if eligible.

Authorization: if `state.customer_id` is set, only the owner of the order may
trigger a refund. Without state-side auth (some unit tests), the tool runs
permissively but still enforces the status precondition.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


@tool
def refund(
    order_id: int,
    state: Annotated[dict, InjectedState],
) -> dict:
    """Initiate a refund for a delivered or shipped order.

    Returns success=True if status was updated, otherwise success=False with a reason.
    Refunds are only allowed on orders with status 'delivered' or 'shipped'.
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
