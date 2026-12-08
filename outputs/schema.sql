CREATE TABLE IF NOT EXISTS members (
    member_id       INTEGER PRIMARY KEY             -- the Member_number from the CSV
);

CREATE TABLE IF NOT EXISTS items (
    item_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name       TEXT    NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS transactions (            -- one row per basket
    transaction_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    basket_code     TEXT    NOT NULL UNIQUE,         -- e.g. '1808_20150721'
    member_id       INTEGER NOT NULL REFERENCES members(member_id) ON DELETE CASCADE,
    transaction_date TEXT   NOT NULL CHECK (date(transaction_date) IS NOT NULL),
    UNIQUE (member_id, transaction_date)
);

CREATE TABLE IF NOT EXISTS basket_items (            -- the items inside each basket
    basket_item_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id  INTEGER NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    item_id         INTEGER NOT NULL REFERENCES items(item_id),
    quantity        INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 1),
    UNIQUE (transaction_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_transactions_member ON transactions(member_id);
CREATE INDEX IF NOT EXISTS idx_transactions_date   ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_basket_items_item   ON basket_items(item_id);

-- Convenience view that flattens the normalised schema back into basket lines
CREATE VIEW IF NOT EXISTS v_basket_lines AS
SELECT bi.basket_item_id,
       t.transaction_id,
       t.basket_code,
       t.member_id,
       t.transaction_date,
       i.item_id,
       i.item_name,
       bi.quantity
FROM basket_items bi
JOIN transactions t ON t.transaction_id = bi.transaction_id
JOIN items i        ON i.item_id        = bi.item_id;
