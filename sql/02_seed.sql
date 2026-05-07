-- Seed data covering the 11 spec test cases.
-- Order IDs referenced by tests: 12345, 1001, 5678, 2222, 7890.
-- Order 0000 is intentionally NOT seeded (test 11 verifier rejection).
-- Customer 3 has prior memory entries for tests 8 (LTM read) and 10 (personalization).

INSERT INTO customers (customer_id, name, email) VALUES
    (1, 'Alice Chen', 'alice@example.com'),
    (2, 'Bob Lin',    'bob@example.com'),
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
