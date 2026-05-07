"""Smoke test that the DB connection works and seed data is loaded."""
from dotenv import load_dotenv

load_dotenv()

from src.agent.db import get_conn


def test_get_conn_can_query_orders_table():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM orders")
            row = cur.fetchone()
    assert row["n"] >= 5  # at least the seeded rows
