"""Cleaning, standardising and basket-building."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import pandas as pd

from .activity_logger import ActivityLogger


@dataclass
class CleaningReport:
    """Audit record of every change the cleaner made (shown in the dashboard)."""

    raw_rows: int = 0
    missing_values: dict[str, int] = field(default_factory=dict)
    rows_dropped_missing: int = 0
    invalid_member_numbers: int = 0
    invalid_dates: int = 0
    items_standardised: int = 0          # rows whose item text changed at all
    items_whitespace_fixed: int = 0      # e.g. 'cream cheese ' -> 'cream cheese'
    items_case_fixed: int = 0            # e.g. 'UHT-milk' -> 'uht-milk'
    exact_duplicate_rows: int = 0
    duplicate_strategy: str = "aggregate"
    clean_rows: int = 0
    baskets: int = 0
    members: int = 0
    items: int = 0
    date_min: str | None = None
    date_max: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


class DataCleaner:
    """Turns raw rows into one row per (member, date, item) with a quantity.

    Output columns: ``member_number`` (int), ``date`` (datetime64),
    ``item`` (lower-case, trimmed), ``quantity`` (int >= 1), ``basket_id`` (str).

    Duplicate handling
    ------------------
    The source has no quantity column, so a repeated member-date-item row is
    ambiguous: it may be a double-scanned entry *or* two units of the same
    product. With ``duplicate_strategy='aggregate'`` (default) repeats are
    collapsed into one line with ``quantity = number of repeats``: basket
    membership is de-duplicated (so pair counts are not inflated) while no
    purchase information is thrown away. ``'drop'`` treats them as entry
    errors and keeps quantity = 1.
    """

    def __init__(self, date_format: str = "%d-%m-%Y", duplicate_strategy: str = "aggregate",
                 logger: ActivityLogger | None = None) -> None:
        if duplicate_strategy not in {"aggregate", "drop"}:
            raise ValueError("duplicate_strategy must be 'aggregate' or 'drop'")
        self.date_format = date_format
        self.duplicate_strategy = duplicate_strategy
        self.logger = logger
        self.report = CleaningReport(duplicate_strategy=duplicate_strategy)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def standardise_item(name: str) -> str:
        """Trim, collapse internal whitespace and lower-case an item name."""
        return " ".join(str(name).split()).lower()

    @staticmethod
    def make_basket_id(member_number: int, date: pd.Timestamp) -> str:
        """Basket/transaction identifier = member number + ISO date."""
        return f"{int(member_number)}_{date.strftime('%Y%m%d')}"

    # --------------------------------------------------------------------- main
    def clean(self, raw: pd.DataFrame) -> pd.DataFrame:
        r = CleaningReport(duplicate_strategy=self.duplicate_strategy, raw_rows=len(raw))
        df = raw[["Member_number", "Date", "itemDescription"]].copy()
        df = df.rename(columns={"Member_number": "member_number", "Date": "date",
                                "itemDescription": "item"})
        raw_item = df["item"].astype("string")  # kept to report what standardisation changed

        # 1. Missing values (blank strings count as missing too)
        for col in df.columns:
            df[col] = df[col].astype("string").str.strip()
            df.loc[df[col] == "", col] = pd.NA
        r.missing_values = {c: int(n) for c, n in df.isna().sum().items()}
        before = len(df)
        df = df.dropna()
        r.rows_dropped_missing = before - len(df)

        # 2. Member numbers must be positive integers
        members = pd.to_numeric(df["member_number"], errors="coerce")
        valid_member = members.notna() & (members > 0) & (members % 1 == 0)
        r.invalid_member_numbers = int((~valid_member).sum())
        df = df[valid_member].copy()
        df["member_number"] = members[valid_member].astype("int64")

        # 3. Dates: strict format first, then a day-first fallback for odd separators
        parsed = pd.to_datetime(df["date"], format=self.date_format, errors="coerce")
        fallback = parsed.isna()
        if fallback.any():
            parsed[fallback] = pd.to_datetime(df.loc[fallback, "date"], dayfirst=True,
                                              errors="coerce")
        r.invalid_dates = int(parsed.isna().sum())
        df["date"] = parsed
        df = df[df["date"].notna()].copy()

        # 4. Item names: consistent casing/whitespace
        original = raw_item.loc[df.index].astype(str)
        spaced = original.map(lambda s: " ".join(s.split()))
        df["item"] = original.map(self.standardise_item)
        r.items_whitespace_fixed = int((original != spaced).sum())
        r.items_case_fixed = int((spaced != df["item"]).sum())
        r.items_standardised = int((original != df["item"]).sum())

        # 5. Duplicates: identical member/date/item lines
        key = ["member_number", "date", "item"]
        r.exact_duplicate_rows = int(df.duplicated(subset=key).sum())
        if self.duplicate_strategy == "aggregate":
            df = df.groupby(key, as_index=False).size().rename(columns={"size": "quantity"})
        else:
            df = df.drop_duplicates(subset=key).assign(quantity=1)

        # 6. Basket identifier (member + date)
        df["basket_id"] = [self.make_basket_id(m, d) for m, d in zip(df["member_number"], df["date"])]
        df = df.sort_values(["date", "member_number", "item"]).reset_index(drop=True)
        df["quantity"] = df["quantity"].astype("int64")

        r.clean_rows = len(df)
        r.baskets = df["basket_id"].nunique()
        r.members = df["member_number"].nunique()
        r.items = df["item"].nunique()
        if len(df):
            r.date_min = df["date"].min().strftime("%Y-%m-%d")
            r.date_max = df["date"].max().strftime("%Y-%m-%d")
        self.report = r
        if self.logger:
            self.logger.info(
                f"Cleaned data: {r.raw_rows:,} raw -> {r.clean_rows:,} lines, "
                f"{r.exact_duplicate_rows} duplicates ({r.duplicate_strategy}), "
                f"{r.invalid_dates} invalid dates, {r.rows_dropped_missing} missing"
            )
        return df

    @staticmethod
    def to_baskets(clean: pd.DataFrame) -> pd.DataFrame:
        """One row per basket with its item list and size (distinct items)."""
        grouped = clean.groupby(["basket_id", "member_number", "date"])
        baskets = grouped.agg(items=("item", lambda s: sorted(s)),
                              basket_size=("item", "nunique"),
                              total_quantity=("quantity", "sum")).reset_index()
        return baskets
