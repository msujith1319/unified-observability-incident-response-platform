"""PostgreSQL by default. SQLite is an explicit native smoke-test profile."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

MODE = os.getenv("DB_MODE", "postgres").lower()
if MODE not in {"postgres", "sqlite"}:
    raise RuntimeError("DB_MODE must be postgres or sqlite")

PRODUCTS = [
    ("P1001", "Wireless headphones", "Electronics", 5999),
    ("P1002", "Mechanical keyboard", "Electronics", 7999),
    ("P1003", "USB-C docking station", "Accessories", 4999),
    ("P1004", "Laptop stand", "Accessories", 2499),
    ("P1005", "Desk lamp", "Workspace", 3499),
    ("P1006", "Insulated water bottle", "Workspace", 1999),
]


def statement(sql):
    return sql.replace("?", "%s") if MODE == "postgres" else sql


@contextmanager
def connect():
    if MODE == "postgres":
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "orders"),
            user=os.getenv("DB_USER", "orders_app"),
            password=os.getenv("DB_PASSWORD", ""),
            connect_timeout=4,
            row_factory=dict_row,
        )
    else:
        path = Path(os.getenv("SQLITE_PATH", "data/orders.db"))
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price_pence INTEGER NOT NULL CHECK (price_pence >= 0)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id TEXT PRIMARY KEY,
                customer TEXT NOT NULL,
                product_id TEXT NOT NULL REFERENCES products(id),
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 100),
                unit_price_pence INTEGER NOT NULL CHECK (unit_price_pence >= 0),
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        for product in PRODUCTS:
            conn.execute(statement("""
                INSERT INTO products (id, name, category, price_pence)
                VALUES (?, ?, ?, ?) ON CONFLICT (id) DO NOTHING
            """), product)
        conn.execute("CREATE INDEX IF NOT EXISTS orders_created_at_idx ON orders(created_at)")
