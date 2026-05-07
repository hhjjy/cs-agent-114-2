"""Shared pytest fixtures. The `db` fixture truncates and re-seeds before each test."""
from __future__ import annotations

import pytest
from dotenv import load_dotenv

load_dotenv()

from src.agent.db import get_conn


SEED_SQL = """
DELETE FROM customer_memory;
DELETE FROM complaints;
DELETE FROM orders;
DELETE FROM customers;

INSERT INTO customers (customer_id, name, email) VALUES
    (1, 'Alice Chen', 'alice@example.com'),
    (2, 'Bob Lin', 'bob@example.com'),
    (3, 'Carol Wang', 'carol@example.com');

INSERT INTO orders (order_id, customer_id, product_name, status, order_date, delivery_date) VALUES
    (12345, 1, 'Wireless Headphones', 'shipped',   '2026-04-30 10:00:00', NULL),
    (1001,  1, 'USB-C Cable',         'delivered', '2026-04-15 09:00:00', '2026-04-18 14:00:00'),
    (5678,  2, 'Mechanical Keyboard', 'delivered', '2026-04-20 11:00:00', '2026-04-23 16:00:00'),
    (2222,  2, 'Desk Lamp',           'delivered', '2026-04-10 08:00:00', '2026-04-14 12:00:00'),
    (7890,  3, 'Standing Desk',       'delivered', '2026-04-05 07:00:00', '2026-04-09 10:00:00');

INSERT INTO customer_memory (customer_id, mem_key, value) VALUES
    (3, 'late_delivery', 'order_7890 delivered 2 days late'),
    (3, 'complaint',     'order_7890: damaged packaging');
"""


@pytest.fixture(autouse=True)
def db():
    """Reset DB to seed state before each test."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            for stmt in [s.strip() for s in SEED_SQL.split(";") if s.strip()]:
                cur.execute(stmt)
    yield
