import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
DEFAULT_DB_PATH = Path(__file__).resolve().parent / "shop.db"


class Store:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def get_account(self, user_id: str) -> dict | None:
        row = self.conn.execute("SELECT context, balance FROM accounts WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row) if row else None

    def create_account(self, user_id: str, context: bytes, balance: bytes) -> bool:
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO accounts (user_id, context, balance) VALUES (?, ?, ?)",
            (user_id, context, balance),
        )
        return cur.rowcount == 1

    def set_balance(self, user_id: str, balance: bytes) -> None:
        self.conn.execute("UPDATE accounts SET balance = ? WHERE user_id = ?", (balance, user_id))

    def get_product(self, product_id: str) -> dict | None:
        row = self.conn.execute("SELECT price FROM products WHERE product_id = ?", (product_id,)).fetchone()
        return dict(row) if row else None

    def get_discount(self, code: str) -> dict | None:
        row = self.conn.execute("SELECT percent, fixed FROM discounts WHERE code = ?", (code,)).fetchone()
        return dict(row) if row else None

    def add_transaction(self, user_id: str, metadata: bytes, bill: bytes) -> int:
        cur = self.conn.execute(
            "INSERT INTO transactions (user_id, metadata, bill) VALUES (?, ?, ?)",
            (user_id, metadata, bill),
        )
        return cur.lastrowid

    def list_transactions(self, user_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT transaction_id, created_at, metadata, bill FROM transactions "
            "WHERE user_id = ? ORDER BY transaction_id",
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]


@contextmanager
def session():
    conn = sqlite3.connect(os.environ.get("SHOP_DB", DEFAULT_DB_PATH), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield Store(conn)
    finally:
        conn.close()

@contextmanager
def transaction():
    with session() as store:
        store.conn.execute("BEGIN IMMEDIATE")
        try:
            yield store
        except Exception:
            store.conn.execute("ROLLBACK")
            raise
        store.conn.execute("COMMIT")

def init_db() -> None:
    with session() as store:
        store.conn.executescript(SCHEMA_PATH.read_text())
