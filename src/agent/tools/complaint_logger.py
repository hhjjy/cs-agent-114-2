"""complaint_logger tool — INSERT into complaints table."""
from __future__ import annotations

from langchain_core.tools import tool

from src.agent.db import get_conn


@tool
def complaint_logger(customer_id: int, order_id: int, issue: str) -> dict:
    """Log a customer complaint against an order.

    Use this when the customer expresses dissatisfaction or wants to file a complaint.
    `issue` should be a concise description of the problem in the customer's words.
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO complaints (customer_id, order_id, issue, status) "
                "VALUES (%s, %s, %s, 'open')",
                (customer_id, order_id, issue),
            )
            complaint_id = cur.lastrowid
    return {"success": True, "complaint_id": complaint_id, "status": "open"}
