"""Descriptive basket analytics computed with pandas.

Works on any DataFrame of basket lines (columns ``basket_code``, ``member_id``,
``transaction_date``, ``item_name``, ``quantity``), so the same insights can be
produced for the full dataset or for a filtered subset.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations

import pandas as pd


class BasketAnalytics:
    def __init__(self, lines: pd.DataFrame) -> None:
        df = lines.copy()
        df["transaction_date"] = pd.to_datetime(df["transaction_date"])
        self.lines = df

    @property
    def is_empty(self) -> bool:
        return self.lines.empty

    def overview(self) -> dict[str, float]:
        df = self.lines
        sizes = df.groupby("basket_code").size()
        return {
            "records (basket lines)": len(df),
            "total units": int(df["quantity"].sum()) if len(df) else 0,
            "unique members": df["member_id"].nunique(),
            "unique items": df["item_name"].nunique(),
            "baskets": df["basket_code"].nunique(),
            "avg basket size": round(float(sizes.mean()), 2) if len(sizes) else 0.0,
            "first date": df["transaction_date"].min().date().isoformat() if len(df) else "-",
            "last date": df["transaction_date"].max().date().isoformat() if len(df) else "-",
        }

    def item_frequency(self) -> pd.DataFrame:
        """Items ranked by number of baskets that contain them (plus units)."""
        out = (self.lines.groupby("item_name")
               .agg(baskets=("basket_code", "nunique"), units=("quantity", "sum"))
               .reset_index().sort_values(["baskets", "item_name"], ascending=[False, True]))
        total = self.lines["basket_code"].nunique() or 1
        out["support_%"] = (out["baskets"] / total * 100).round(2)
        return out.reset_index(drop=True)

    def most_frequent_items(self, n: int = 10) -> pd.DataFrame:
        return self.item_frequency().head(n)

    def least_frequent_items(self, n: int = 10) -> pd.DataFrame:
        return (self.item_frequency().sort_values(["baskets", "item_name"])
                .head(n).reset_index(drop=True))

    def member_activity(self) -> pd.DataFrame:
        """Baskets, items and units per member, most active first."""
        out = (self.lines.groupby("member_id")
               .agg(baskets=("basket_code", "nunique"), distinct_items=("item_name", "nunique"),
                    units=("quantity", "sum"),
                    first_visit=("transaction_date", "min"), last_visit=("transaction_date", "max"))
               .reset_index().sort_values(["baskets", "units"], ascending=False))
        out["first_visit"] = out["first_visit"].dt.date
        out["last_visit"] = out["last_visit"].dt.date
        return out.reset_index(drop=True)

    def activity_over_time(self, freq: str = "M") -> pd.DataFrame:
        """Baskets / members / units per day ('D'), week ('W') or month ('M')."""
        period = self.lines["transaction_date"].dt.to_period(freq)
        out = (self.lines.assign(period=period).groupby("period")
               .agg(baskets=("basket_code", "nunique"), active_members=("member_id", "nunique"),
                    units=("quantity", "sum")).reset_index())
        out["period"] = out["period"].dt.start_time
        return out

    def weekday_activity(self) -> pd.DataFrame:
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        b = self.lines.drop_duplicates("basket_code")
        counts = b["transaction_date"].dt.day_name().value_counts().reindex(days, fill_value=0)
        return counts.rename_axis("weekday").reset_index(name="baskets")

    def basket_sizes(self) -> pd.Series:
        """Number of distinct items in each basket."""
        return self.lines.groupby("basket_code")["item_name"].nunique().rename("basket_size")

    def basket_size_distribution(self) -> pd.DataFrame:
        s = self.basket_sizes()
        out = s.value_counts().sort_index().rename_axis("basket_size").reset_index(name="baskets")
        out["share_%"] = (out["baskets"] / out["baskets"].sum() * 100).round(2)
        return out

    def basket_size_stats(self) -> dict[str, float]:
        s = self.basket_sizes()
        if s.empty:
            return {}
        return {"mean": round(float(s.mean()), 2), "median": float(s.median()),
                "min": int(s.min()), "max": int(s.max()), "std": round(float(s.std()), 2)}

    def common_combinations(self, size: int = 2, n: int = 10) -> pd.DataFrame:
        """Most frequent item combinations of a given size (pairs, triples...)."""
        counter: Counter = Counter()
        for items in self.lines.groupby("basket_code")["item_name"].agg(lambda s: sorted(set(s))):
            if len(items) >= size:
                counter.update(combinations(items, size))
        rows = [(" + ".join(c), cnt) for c, cnt in counter.most_common(n)]
        return pd.DataFrame(rows, columns=["combination", "baskets"])

    def repeat_purchases(self, n: int = 10) -> pd.DataFrame:
        """Items most often bought again by the same member on a different day."""
        per_member = self.lines.groupby(["item_name", "member_id"])["basket_code"].nunique()
        repeat = per_member[per_member > 1]
        out = (repeat.groupby("item_name").agg(repeat_buyers="count")
               .join(per_member.groupby("item_name").agg(buyers="count")))
        out["repeat_rate_%"] = (out["repeat_buyers"] / out["buyers"] * 100).round(1)
        return (out.sort_values("repeat_buyers", ascending=False).head(n)
                .reset_index())
