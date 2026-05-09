"""list_orders tool — return all orders for the authenticated customer.

The LLM doesn't supply a customer_id; the tool reads it from the
authenticated `state` (InjectedState). No way to list another customer's
orders by design.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState

from src.agent.db import get_conn


@tool
def list_orders(state: Annotated[dict, InjectedState]) -> dict:
    """List ALL orders belonging to the authenticated customer.

    USE THIS WHEN the user wants an overview/exploration without naming an id:
      - "Show me all my orders"
      - "What have I ordered?"
      - "Do I have any active orders?"
      - "List my recent purchases"

    DO NOT USE when the user mentions a specific order_id (e.g. "where is
    order 1001?") → use `order_lookup` instead — single-order lookup is
    cheaper and more focused.

    Returns a list of orders (order_id, product_name, status, order_date,
    delivery_date), newest first. Returns count=0 if customer has no orders.
    """
    customer_id = state.get("customer_id")
    if customer_id is None:
        return {
            "orders": [],
            "count": 0,
            "error": "no_auth",
            "reason": "No authenticated customer in session.",
        }

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT order_id, product_name, status, order_date, delivery_date "
                "FROM orders WHERE customer_id = %s ORDER BY order_date DESC",
                (customer_id,),
            )
            rows = cur.fetchall()

    for r in rows:
        if r.get("order_date"):
            r["order_date"] = r["order_date"].isoformat()
        if r.get("delivery_date"):
            r["delivery_date"] = r["delivery_date"].isoformat()
    return {"customer_id": customer_id, "count": len(rows), "orders": rows}
