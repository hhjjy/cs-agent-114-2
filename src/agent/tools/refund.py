"""refund tool — sets order status to 'refund_requested' if eligible."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def refund(order_id: int) -> dict:
    """Initiate a refund for a delivered or shipped order.

    Returns success=True if status was updated, otherwise success=False with a reason.
    Refunds are only allowed on orders with status 'delivered' or 'shipped'.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status FROM orders WHERE order_id = %s",
                (order_id,),
            )
            row = cur.fetchone()
            if row is None:
                return {"success": False, "reason": f"Order {order_id} not found"}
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
