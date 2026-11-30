CREATE TABLE IF NOT EXISTS accounts (
    user_id TEXT PRIMARY KEY,
    context BLOB NOT NULL,
    balance BLOB NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        TEXT NOT NULL REFERENCES accounts(user_id),
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    metadata       BLOB NOT NULL,
    bill           BLOB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id);

CREATE TABLE IF NOT EXISTS products (
    product_id TEXT PRIMARY KEY,
    price      REAL NOT NULL CHECK (price >= 0)
);

CREATE TABLE IF NOT EXISTS discounts (
    code    TEXT PRIMARY KEY,
    percent REAL NOT NULL DEFAULT 0 CHECK (percent BETWEEN 0 AND 1),
    fixed   REAL NOT NULL DEFAULT 0 CHECK (fixed >= 0)
);

INSERT OR IGNORE INTO products (product_id, price) VALUES
    ('P001', 12500),
    ('P002', 5000),
    ('P003', 75000);

INSERT OR IGNORE INTO discounts (code, percent, fixed) VALUES
    ('DISKON10',  0.1, 0),
    ('POTONG500', 0,   500),
    ('COMBO',     0.1, 500);
