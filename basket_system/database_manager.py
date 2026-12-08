"""SQLite schema creation, connections and bulk loading."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pandas as pd

from .activity_logger import ActivityLogger

SCHEMA_SQL = """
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
"""


class DatabaseManager:
    """Owns the SQLite file: schema, connections and the initial bulk load.

    A fresh connection is opened per unit of work. This keeps the class safe to
    use from Streamlit, which may run callbacks on different threads.
    """

    def __init__(self, db_path: Path | str, logger: ActivityLogger | None = None) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.logger = logger

    @contextmanager
    def connect(self, read_only: bool = False) -> Iterator[sqlite3.Connection]:
        if read_only:
            conn = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        else:
            conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            if not read_only:
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------ schema
    def create_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def drop_all(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                DROP VIEW  IF EXISTS v_basket_lines;
                DROP TABLE IF EXISTS basket_items;
                DROP TABLE IF EXISTS transactions;
                DROP TABLE IF EXISTS items;
                DROP TABLE IF EXISTS members;
                """
            )

    def is_populated(self) -> bool:
        if not self.db_path.exists():
            return False
        try:
            with self.connect(read_only=True) as conn:
                return conn.execute("SELECT COUNT(*) FROM basket_items").fetchone()[0] > 0
        except sqlite3.Error:
            return False

    @staticmethod
    def schema_sql() -> str:
        return SCHEMA_SQL.strip()

    # --------------------------------------------------------------- bulk load
    def load_clean_data(self, clean: pd.DataFrame) -> dict[str, int]:
        """Rebuild the database from a cleaned DataFrame (see DataCleaner)."""
        self.drop_all()
        self.create_schema()
        with self.connect() as conn:
            conn.executemany("INSERT INTO members(member_id) VALUES (?)",
                             [(int(m),) for m in sorted(clean["member_number"].unique())])
            conn.executemany("INSERT INTO items(item_name) VALUES (?)",
                             [(i,) for i in sorted(clean["item"].unique())])
            item_ids = dict(conn.execute("SELECT item_name, item_id FROM items").fetchall())

            baskets = clean.drop_duplicates("basket_id")[["basket_id", "member_number", "date"]]
            conn.executemany(
                "INSERT INTO transactions(basket_code, member_id, transaction_date) VALUES (?,?,?)",
                [(b, int(m), d.strftime("%Y-%m-%d")) for b, m, d in baskets.itertuples(index=False)],
            )
            tx_ids = dict(conn.execute("SELECT basket_code, transaction_id FROM transactions").fetchall())

            conn.executemany(
                "INSERT INTO basket_items(transaction_id, item_id, quantity) VALUES (?,?,?)",
                [(tx_ids[b], item_ids[i], int(q))
                 for b, i, q in clean[["basket_id", "item", "quantity"]].itertuples(index=False)],
            )
            counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                      for t in ("members", "items", "transactions", "basket_items")}
        if self.logger:
            self.logger.info(f"Database rebuilt at {self.db_path.name}: {counts}")
        return counts
