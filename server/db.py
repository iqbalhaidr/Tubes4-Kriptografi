import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB_PATH = Path(__file__).resolve().parent / "shop.db"

@contextmanager
def connection():
    conn = sqlite3.connect(os.environ.get("SHOP_DB", DEFAULT_DB_PATH), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()

@contextmanager
def transaction ():
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
        except Exception:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")

def init_db() -> None:
    with connection() as conn:
        conn.executescript(SCHEMA_PATH.read_text())

def get_account(conn: sqlite3.Connection, user_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT context, balance FROM accounts WHERE user_id = ?", (user_id,)).fetchone()

def create_account(conn: sqlite3.Connection, user_id: str, context: bytes, balance: bytes) -> bool:
    cur = conn.execute(
        "INSERT OR IGNORE INTO accounts (user_id, context, balance) VALUES (?, ?, ?)",
        (user_id, context, balance),
    )
    return cur.rowcount == 1

def set_balance(conn: sqlite3.Connection, user_id: str, balance: bytes) -> None:
    conn.execute("UPDATE accounts SET balance = ? WHERE user_id = ?", (balance, user_id))

def get_product(conn: sqlite3.Connection, product_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT price FROM products WHERE product_id = ?", (product_id,)).fetchone()

def get_discount(conn: sqlite3.Connection, code: str) -> sqlite3.Row | None:
    return conn.execute("SELECT percent, fixed FROM discounts WHERE code = ?", (code,)).fetchone()

def add_transaction(conn: sqlite3.Connection, user_id: str, metadata: bytes, bill: bytes) -> int:
    cur = conn.execute(
        "INSERT INTO transactions (user_id, metadata, bill) VALUES (?, ?, ?)",
        (user_id, metadata, bill),
    )
    return cur.lastrowid

def list_transactions(conn: sqlite3.Connection, user_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT transaction_id, created_at, metadata, bill FROM transactions "
        "WHERE user_id = ? ORDER BY transaction_id",
        (user_id,),
    ).fetchall()
