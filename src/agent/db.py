"""MySQL connection helper. Reads config from environment (.env)."""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import pymysql
from pymysql.connections import Connection
from pymysql.cursors import DictCursor


def _config() -> dict:
    return dict(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "agent"),
        password=os.environ["MYSQL_PASSWORD"],
        database=os.getenv("MYSQL_DB", "customer_service"),
        cursorclass=DictCursor,
        autocommit=False,
    )


@contextmanager
def get_conn() -> Iterator[Connection]:
    """Yield a MySQL connection. Commits on clean exit, rolls back on exception."""
    conn = pymysql.connect(**_config())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
