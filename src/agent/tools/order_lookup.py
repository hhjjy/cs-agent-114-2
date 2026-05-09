"""order_lookup tool — wraps SELECT against the orders table.

Authorization: if `state.customer_id` is set, only orders belonging to that
customer can be returned. Tools without authenticated state (e.g. some unit
tests) operate permissively.
"""
from __future__ import annotations

from typing import Annotated

from langchain_core.tools import tool
from langgraph.prebuilt import InjectedState
from pydantic import Field

from src.agent.db import get_conn


@tool
def order_lookup(
    order_id: Annotated[int, Field(
        description="The numeric order ID (positive integer).",
    )],
    state: Annotated[dict, InjectedState],
) -> dict:
    """Look up ONE specific order by its numeric order_id.

    USE THIS WHEN the user mentions a specific order_id, e.g.
      - "Where is order 1001?"
      - "Status of 5678?"
      - "Has 12345 shipped yet?"

    DO NOT USE for browsing all the user's orders → use `list_orders` instead
    (no order_id required).

    Returns a dict with `found` (bool) and full order fields if found
    (status, product_name, dates). Returns found=False if the id doesn't
    exist or the order belongs to another customer.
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

    auth_cid = state.get("customer_id")
    if auth_cid is not None and row["customer_id"] != auth_cid:
        return {
            "found": False,
            "error": "unauthorized",
            "reason": (
                f"Order {order_id} belongs to a different customer; "
                f"authenticated as customer_id={auth_cid}"
            ),
        }

    if row.get("order_date"):
        row["order_date"] = row["order_date"].isoformat()
    if row.get("delivery_date"):
        row["delivery_date"] = row["delivery_date"].isoformat()
    return {"found": True, **row}
