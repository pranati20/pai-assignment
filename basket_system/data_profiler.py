"""Data profiling: describe a dataset's quality before and after cleaning.

Kept in the package (not in the notebook) so the notebook, the tests and any
other caller share one implementation.
"""
from __future__ import annotations

import pandas as pd


def profile_raw(raw: pd.DataFrame) -> dict:
    """Profile the raw CSV (all columns read as text, original column names)."""
    items = raw["itemDescription"].astype("string")
    stripped = items.str.strip()
    dates = pd.to_datetime(raw["Date"], format="%d-%m-%Y", errors="coerce")
    members = pd.to_numeric(raw["Member_number"], errors="coerce")
    return {
        "rows": len(raw),
        "columns": list(raw.columns),
        "missing_by_column": {c: int(n) for c, n in raw.isna().sum().items()},
        "exact_duplicate_rows": int(raw.duplicated().sum()),
        "unparseable_dates": int(dates.isna().sum()),
        "invalid_member_numbers": int(members.isna().sum() + (members <= 0).sum()),
        "unique_members": int(raw["Member_number"].nunique()),
        "unique_items_as_written": int(items.nunique()),
        "unique_items_after_lower_strip": int(stripped.str.lower().nunique()),
        "items_with_extra_whitespace": int((items != stripped).sum()),
        "items_with_uppercase": int((stripped != stripped.str.lower()).sum()),
        "date_range": (
            dates.min().strftime("%Y-%m-%d") if dates.notna().any() else None,
            dates.max().strftime("%Y-%m-%d") if dates.notna().any() else None,
        ),
    }


def profile_clean(clean: pd.DataFrame) -> dict:
    """Profile the cleaned line-item table (one row per member/date/item)."""
    basket_sizes = clean.groupby("basket_id")["item"].nunique()
    return {
        "rows": len(clean),
        "missing_total": int(clean.isna().sum().sum()),
        "duplicate_lines": int(clean.duplicated(["member_number", "date", "item"]).sum()),
        "baskets": int(clean["basket_id"].nunique()),
        "members": int(clean["member_number"].nunique()),
        "unique_items": int(clean["item"].nunique()),
        "basket_size": basket_sizes.describe().round(2).to_dict(),
        "single_item_baskets": int((basket_sizes == 1).sum()),
        "date_range": (clean["date"].min().strftime("%Y-%m-%d"),
                       clean["date"].max().strftime("%Y-%m-%d")),
        "top_items": clean["item"].value_counts().head(10).to_dict(),
    }


def compare(before: dict, after: dict) -> pd.DataFrame:
    """Side-by-side raw vs clean figures for the metrics both profiles share."""
    rows = [
        ("Rows", before["rows"], after["rows"]),
        ("Unique items", before["unique_items_as_written"], after["unique_items"]),
        ("Unique members", before["unique_members"], after["members"]),
    ]
    return pd.DataFrame(rows, columns=["metric", "raw", "clean"]).set_index("metric")
