"""order_lookup tool — wraps SELECT against the orders table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def order_lookup(order_id: int) -> dict:
    """Look up an order by its numeric order_id.

    Returns a dict with `found` (bool) and order fields if found.
    Use this whenever the user asks about an order's status, delivery,
    or any other order detail.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT order_id, customer_id, product_name, status, "
                "order_date, delivery_date FROM orders WHERE order_id = %s",
                (order_id,),
            )
            row = cur.fetchone()
    if row is None:
        return {"found": False, "order_id": order_id}
    if row.get("order_date"):
        row["order_date"] = row["order_date"].isoformat()
    if row.get("delivery_date"):
        row["delivery_date"] = row["delivery_date"].isoformat()
    return {"found": True, **row}
