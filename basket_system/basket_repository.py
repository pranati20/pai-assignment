"""All SQL access: CRUD, searches, filters and summary queries."""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

import pandas as pd

from .activity_logger import ActivityLogger
from .data_cleaner import DataCleaner
from .database_manager import DatabaseManager


@dataclass
class BasketFilter:
    """Optional filter criteria; any combination may be set."""

    member_id: int | None = None
    item_name: str | None = None        # exact item
    item_contains: str | None = None    # partial text match
    start_date: date | None = None
    end_date: date | None = None
    year: int | None = None
    month: int | None = None
    min_basket_size: int | None = None
    max_basket_size: int | None = None


# Named, reusable summary queries (also shown on the "SQL" page as examples)
SUMMARY_QUERIES: dict[str, str] = {
    "Dataset totals": """
        SELECT (SELECT COUNT(*)            FROM basket_items) AS basket_lines,
               (SELECT SUM(quantity)       FROM basket_items) AS total_units,
               (SELECT COUNT(*)            FROM members)      AS unique_members,
               (SELECT COUNT(*)            FROM items)        AS unique_items,
               (SELECT COUNT(*)            FROM transactions) AS baskets""",
    "Top 10 items by number of baskets": """
        SELECT i.item_name, COUNT(*) AS baskets, SUM(bi.quantity) AS units
        FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
        GROUP BY i.item_id ORDER BY baskets DESC LIMIT 10""",
    "10 least purchased items": """
        SELECT i.item_name, COUNT(*) AS baskets, SUM(bi.quantity) AS units
        FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
        GROUP BY i.item_id ORDER BY baskets ASC, i.item_name LIMIT 10""",
    "Most active members": """
        SELECT t.member_id, COUNT(DISTINCT t.transaction_id) AS baskets,
               SUM(bi.quantity) AS units
        FROM transactions t JOIN basket_items bi ON bi.transaction_id = t.transaction_id
        GROUP BY t.member_id ORDER BY baskets DESC, units DESC LIMIT 10""",
    "Monthly basket activity": """
        SELECT strftime('%Y-%m', t.transaction_date) AS month,
               COUNT(DISTINCT t.transaction_id) AS baskets,
               COUNT(DISTINCT t.member_id)      AS active_members,
               SUM(bi.quantity)                 AS units
        FROM transactions t JOIN basket_items bi ON bi.transaction_id = t.transaction_id
        GROUP BY month ORDER BY month""",
    "Basket size distribution": """
        SELECT basket_size, COUNT(*) AS baskets
        FROM (SELECT transaction_id, COUNT(*) AS basket_size
              FROM basket_items GROUP BY transaction_id)
        GROUP BY basket_size ORDER BY basket_size""",
    "Most common item pairs (self-join)": """
        SELECT a.item_name AS item_a, b.item_name AS item_b, COUNT(*) AS baskets_together
        FROM v_basket_lines a
        JOIN v_basket_lines b
          ON a.transaction_id = b.transaction_id AND a.item_name < b.item_name
        GROUP BY a.item_name, b.item_name
        ORDER BY baskets_together DESC LIMIT 10""",
    "Activity by weekday": """
        SELECT CASE strftime('%w', transaction_date)
                 WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue'
                 WHEN '3' THEN 'Wed' WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri'
                 ELSE 'Sat' END AS weekday,
               COUNT(*) AS baskets
        FROM transactions GROUP BY strftime('%w', transaction_date)
        ORDER BY strftime('%w', transaction_date)""",
}


class BasketRepository:
    """Repository pattern: the only class that writes SQL against the tables."""

    MAX_QUERY_ROWS = 5000

    def __init__(self, db: DatabaseManager, logger: ActivityLogger | None = None) -> None:
        self.db = db
        self.logger = logger

    def _log(self, msg: str) -> None:
        if self.logger:
            self.logger.info(msg)

    def _df(self, sql: str, params: tuple | list = ()) -> pd.DataFrame:
        with self.db.connect(read_only=True) as conn:
            return pd.read_sql_query(sql, conn, params=params)

    # ------------------------------------------------------------- validation
    @staticmethod
    def validate_member_id(member_id) -> int:
        try:
            value = int(str(member_id).strip())
        except (TypeError, ValueError):
            raise ValueError("Member number must be a whole number.") from None
        if value <= 0:
            raise ValueError("Member number must be positive.")
        return value

    @staticmethod
    def validate_date(value) -> str:
        if isinstance(value, datetime):
            value = value.date()
        if isinstance(value, date):
            return value.isoformat()
        for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
            try:
                return datetime.strptime(str(value).strip(), fmt).date().isoformat()
            except ValueError:
                continue
        raise ValueError("Date must be YYYY-MM-DD or DD-MM-YYYY.")

    @staticmethod
    def validate_item(name) -> str:
        cleaned = DataCleaner.standardise_item(name or "")
        if not cleaned:
            raise ValueError("Item description cannot be empty.")
        if len(cleaned) > 100:
            raise ValueError("Item description is too long (max 100 characters).")
        return cleaned

    @staticmethod
    def validate_quantity(qty) -> int:
        try:
            value = int(qty)
        except (TypeError, ValueError):
            raise ValueError("Quantity must be a whole number.") from None
        if value < 1:
            raise ValueError("Quantity must be at least 1.")
        return value

    # ------------------------------------------------------------------ CREATE
    def add_basket_item(self, member_id, purchase_date, item_name, quantity=1) -> int:
        """Add an item to a member's basket for a date (creating what is needed).

        If the item is already in that basket its quantity is increased.
        Returns the basket_item_id.
        """
        member_id = self.validate_member_id(member_id)
        iso = self.validate_date(purchase_date)
        item_name = self.validate_item(item_name)
        quantity = self.validate_quantity(quantity)
        code = f"{member_id}_{iso.replace('-', '')}"
        with self.db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO members(member_id) VALUES (?)", (member_id,))
            conn.execute("INSERT OR IGNORE INTO items(item_name) VALUES (?)", (item_name,))
            conn.execute(
                "INSERT OR IGNORE INTO transactions(basket_code, member_id, transaction_date) "
                "VALUES (?,?,?)", (code, member_id, iso))
            tx_id = conn.execute("SELECT transaction_id FROM transactions WHERE basket_code=?",
                                 (code,)).fetchone()[0]
            item_id = conn.execute("SELECT item_id FROM items WHERE item_name=?",
                                   (item_name,)).fetchone()[0]
            conn.execute(
                """INSERT INTO basket_items(transaction_id, item_id, quantity) VALUES (?,?,?)
                   ON CONFLICT(transaction_id, item_id)
                   DO UPDATE SET quantity = quantity + excluded.quantity""",
                (tx_id, item_id, quantity))
            row_id = conn.execute(
                "SELECT basket_item_id FROM basket_items WHERE transaction_id=? AND item_id=?",
                (tx_id, item_id)).fetchone()[0]
        self._log(f"CREATE basket item #{row_id}: member {member_id}, {iso}, '{item_name}' x{quantity}")
        return row_id

    # -------------------------------------------------------------------- READ
    def get_basket_item(self, basket_item_id: int) -> dict | None:
        df = self._df("SELECT * FROM v_basket_lines WHERE basket_item_id = ?", (int(basket_item_id),))
        return None if df.empty else df.iloc[0].to_dict()

    def get_basket(self, basket_code: str) -> pd.DataFrame:
        return self._df("SELECT * FROM v_basket_lines WHERE basket_code = ? ORDER BY item_name",
                        (basket_code.strip(),))

    def all_lines(self) -> pd.DataFrame:
        return self._df("SELECT * FROM v_basket_lines ORDER BY transaction_date, member_id, item_name")

    def search_by_member(self, member_id) -> pd.DataFrame:
        return self.filter(BasketFilter(member_id=self.validate_member_id(member_id)))

    def search_by_item(self, text: str) -> pd.DataFrame:
        return self.filter(BasketFilter(item_contains=text))

    def search_by_date(self, day) -> pd.DataFrame:
        d = date.fromisoformat(self.validate_date(day))
        return self.filter(BasketFilter(start_date=d, end_date=d))

    def search_by_date_range(self, start, end) -> pd.DataFrame:
        s = date.fromisoformat(self.validate_date(start))
        e = date.fromisoformat(self.validate_date(end))
        return self.filter(BasketFilter(start_date=s, end_date=e))

    def filter(self, f: BasketFilter) -> pd.DataFrame:
        """Parameterised, combinable filter over basket lines (+ basket size)."""
        where, params = [], []
        if f.member_id is not None:
            where.append("l.member_id = ?"); params.append(int(f.member_id))
        if f.item_name:
            where.append("l.item_name = ?"); params.append(DataCleaner.standardise_item(f.item_name))
        if f.item_contains:
            where.append("l.item_name LIKE ?"); params.append(f"%{f.item_contains.strip().lower()}%")
        if f.start_date:
            where.append("l.transaction_date >= ?"); params.append(f.start_date.isoformat())
        if f.end_date:
            where.append("l.transaction_date <= ?"); params.append(f.end_date.isoformat())
        if f.year:
            where.append("strftime('%Y', l.transaction_date) = ?"); params.append(f"{int(f.year):04d}")
        if f.month:
            where.append("strftime('%m', l.transaction_date) = ?"); params.append(f"{int(f.month):02d}")
        if f.min_basket_size:
            where.append("s.basket_size >= ?"); params.append(int(f.min_basket_size))
        if f.max_basket_size:
            where.append("s.basket_size <= ?"); params.append(int(f.max_basket_size))
        sql = """
            SELECT l.basket_item_id, l.basket_code, l.member_id, l.transaction_date,
                   l.item_name, l.quantity, s.basket_size
            FROM v_basket_lines l
            JOIN (SELECT transaction_id, COUNT(*) AS basket_size
                  FROM basket_items GROUP BY transaction_id) s
              ON s.transaction_id = l.transaction_id
        """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY l.transaction_date, l.member_id, l.item_name"
        return self._df(sql, params)

    def item_names(self) -> list[str]:
        return self._df("SELECT item_name FROM items ORDER BY item_name")["item_name"].tolist()

    def baskets(self) -> pd.DataFrame:
        """One row per basket: code, member, date, item list (used by the algorithms)."""
        df = self._df("""SELECT basket_code, member_id, transaction_date, item_name
                         FROM v_basket_lines ORDER BY basket_code, item_name""")
        return (df.groupby(["basket_code", "member_id", "transaction_date"])["item_name"]
                  .agg(list).reset_index(name="items"))

    # ------------------------------------------------------------------ UPDATE
    def update_basket_item(self, basket_item_id: int, quantity=None, item_name=None) -> None:
        """Change the quantity and/or the product of one basket line."""
        current = self.get_basket_item(basket_item_id)
        if current is None:
            raise LookupError(f"Basket item #{basket_item_id} does not exist.")
        changes = []
        with self.db.connect() as conn:
            if item_name is not None:
                new_name = self.validate_item(item_name)
                conn.execute("INSERT OR IGNORE INTO items(item_name) VALUES (?)", (new_name,))
                new_item_id = conn.execute("SELECT item_id FROM items WHERE item_name=?",
                                           (new_name,)).fetchone()[0]
                try:
                    conn.execute("UPDATE basket_items SET item_id=? WHERE basket_item_id=?",
                                 (new_item_id, int(basket_item_id)))
                except sqlite3.IntegrityError:
                    raise ValueError(f"'{new_name}' is already in this basket; "
                                     "update that line's quantity instead.") from None
                changes.append(f"item '{current['item_name']}' -> '{new_name}'")
            if quantity is not None:
                qty = self.validate_quantity(quantity)
                conn.execute("UPDATE basket_items SET quantity=? WHERE basket_item_id=?",
                             (qty, int(basket_item_id)))
                changes.append(f"quantity {current['quantity']} -> {qty}")
        self._log(f"UPDATE basket item #{basket_item_id}: {', '.join(changes) or 'no change'}")

    # ------------------------------------------------------------------ DELETE
    def delete_basket_item(self, basket_item_id: int) -> None:
        """Delete one line; an emptied basket is removed as well."""
        current = self.get_basket_item(basket_item_id)
        if current is None:
            raise LookupError(f"Basket item #{basket_item_id} does not exist.")
        with self.db.connect() as conn:
            conn.execute("DELETE FROM basket_items WHERE basket_item_id=?", (int(basket_item_id),))
            conn.execute("""DELETE FROM transactions WHERE transaction_id=? AND NOT EXISTS
                            (SELECT 1 FROM basket_items WHERE transaction_id=?)""",
                         (int(current["transaction_id"]), int(current["transaction_id"])))
        self._log(f"DELETE basket item #{basket_item_id} ('{current['item_name']}' "
                  f"from {current['basket_code']})")

    def delete_basket(self, basket_code: str) -> int:
        """Delete a whole basket (its lines go via ON DELETE CASCADE). Returns lines removed."""
        with self.db.connect() as conn:
            row = conn.execute("SELECT transaction_id FROM transactions WHERE basket_code=?",
                               (basket_code.strip(),)).fetchone()
            if row is None:
                raise LookupError(f"Basket '{basket_code}' does not exist.")
            n = conn.execute("SELECT COUNT(*) FROM basket_items WHERE transaction_id=?",
                             (row[0],)).fetchone()[0]
            conn.execute("DELETE FROM transactions WHERE transaction_id=?", (row[0],))
        self._log(f"DELETE basket {basket_code} ({n} lines)")
        return n

    # ------------------------------------------------------------- SQL console
    @staticmethod
    def _scan_sql(sql: str):
        """Yield (char, in_quotes) for SQL text with -- and /* */ comments removed."""
        i, n, quote = 0, len(sql), None
        while i < n:
            ch = sql[i]
            if quote:
                yield ch, True
                if ch == quote:
                    if i + 1 < n and sql[i + 1] == quote:  # doubled quote = escaped quote
                        i += 1
                        yield sql[i], True
                    else:
                        quote = None
            elif ch in ("'", '"'):
                quote = ch
                yield ch, True
            elif sql.startswith("--", i):
                end = sql.find("\n", i)
                i = n if end == -1 else end - 1
                yield " ", False
            elif sql.startswith("/*", i):
                end = sql.find("*/", i + 2)
                i = n if end == -1 else end + 1
                yield " ", False
            else:
                yield ch, False
            i += 1

    @classmethod
    def _strip_sql_comments(cls, sql: str) -> str:
        """Remove comments (outside string literals) so the query can be wrapped safely."""
        return "".join(ch for ch, _ in cls._scan_sql(sql))

    @classmethod
    def _has_semicolon_outside_quotes(cls, sql: str) -> bool:
        return any(ch == ";" and not quoted for ch, quoted in cls._scan_sql(sql))

    def run_select(self, sql: str) -> pd.DataFrame:
        """Run a user-supplied read-only query (SELECT/WITH only, one statement)."""
        statement = self._strip_sql_comments(sql).strip().rstrip(";").strip()
        if not statement:
            raise ValueError("Query is empty.")
        if self._has_semicolon_outside_quotes(statement):
            raise ValueError("Only a single statement is allowed.")
        if not re.match(r"^(select|with)\b", statement, re.IGNORECASE):
            raise ValueError("Only SELECT (or WITH ... SELECT) queries are allowed here.")
        try:
            df = self._df(f"SELECT * FROM ({statement}) LIMIT {self.MAX_QUERY_ROWS}")
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise ValueError(f"SQL error: {exc}") from exc
        self._log(f"SQL query ({len(df)} rows): {' '.join(statement.split())[:200]}")
        return df

    def summary(self, name: str) -> pd.DataFrame:
        return self._df(SUMMARY_QUERIES[name])
