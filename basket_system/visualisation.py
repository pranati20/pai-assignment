"""Charts: static matplotlib figures (exported as PNG) and interactive Altair charts
(hover tooltips) for the Streamlit dashboard."""
from __future__ import annotations

import math
from pathlib import Path

import altair as alt
import matplotlib

matplotlib.use("Agg")  # headless backend: works in Streamlit and scripts
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from .algorithms import ItemCooccurrenceGraph  # noqa: E402

# Palette roles (validated reference palette, light mode)
SERIES_1 = "#257de0"    # blue - single-series marks
SERIES_2 = "#f47230"    # orange - second series / highlight
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"
EDGE = "#9c9c9c"
CHART_TEAL = "#2dd4bf"   # accent for the dark dashboard (Altair charts)


def _style(ax, title: str, xlabel: str = "", ylabel: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=12, color=TEXT_PRIMARY, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, color=TEXT_SECONDARY)
    ax.set_ylabel(ylabel, color=TEXT_SECONDARY)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.set_axisbelow(True)


class VisualisationService:
    """Builds matplotlib figures from analytics DataFrames."""

    def __init__(self, output_dir: Path | str | None = None) -> None:
        self.output_dir = Path(output_dir) if output_dir else None

    def save(self, fig, filename: str) -> Path:
        if self.output_dir is None:
            raise ValueError("No output directory configured")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / filename
        fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
        return path

    # --------------------------------------------------------------- bar charts
    def horizontal_bar(self, df: pd.DataFrame, label: str, value: str, title: str,
                       xlabel: str):
        data = df.iloc[::-1]  # largest on top
        fig, ax = plt.subplots(figsize=(8, max(3, 0.38 * len(data) + 1)))
        bars = ax.barh(data[label].astype(str), data[value], color=SERIES_1, height=0.7,
                       edgecolor="white", linewidth=2)
        ax.bar_label(bars, labels=[f"{v:,}" for v in data[value]], padding=4,
                     fontsize=8, color=TEXT_SECONDARY)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        _style(ax, title, xlabel)
        fig.tight_layout()
        return fig

    def top_items_chart(self, items: pd.DataFrame):
        return self.horizontal_bar(items, "item_name", "baskets",
                                   "Most frequently purchased items", "Baskets containing item")

    def active_members_chart(self, members: pd.DataFrame):
        df = members.assign(member=lambda d: "Member " + d["member_id"].astype(str))
        return self.horizontal_bar(df, "member", "baskets", "Most active members",
                                   "Number of baskets (shopping trips)")

    # -------------------------------------------------------------- time series
    def activity_line_chart(self, activity: pd.DataFrame, title: str = "Baskets per month"):
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.plot(activity["period"], activity["baskets"], color=SERIES_1, linewidth=2,
                marker="o", markersize=5)
        ax.set_ylim(0, activity["baskets"].max() * 1.15)  # headroom for the peak label
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        peak = activity.loc[activity["baskets"].idxmax()]
        ax.annotate(f"Peak {int(peak['baskets']):,}", (peak["period"], peak["baskets"]),
                    textcoords="offset points", xytext=(0, 8), ha="center",
                    fontsize=8, color=TEXT_SECONDARY)
        _style(ax, title, "", "Baskets")
        fig.autofmt_xdate()
        fig.tight_layout()
        return fig

    # ---------------------------------------------------------------- histogram
    def basket_size_histogram(self, sizes: pd.Series):
        fig, ax = plt.subplots(figsize=(8, 4))
        bins = range(int(sizes.min()), int(sizes.max()) + 2)
        ax.hist(sizes, bins=bins, color=SERIES_1, edgecolor="white", linewidth=2, align="left")
        ax.axvline(sizes.mean(), color=SERIES_2, linewidth=2, linestyle="--")
        ax.text(sizes.mean(), ax.get_ylim()[1] * 0.95, f"  mean {sizes.mean():.2f}",
                color=TEXT_SECONDARY, fontsize=8, va="top")
        ax.set_xticks(list(bins)[:-1])
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        _style(ax, "Basket size distribution", "Distinct items in basket", "Baskets")
        fig.tight_layout()
        return fig

    def weekday_chart(self, weekday: pd.DataFrame):
        fig, ax = plt.subplots(figsize=(8, 3.5))
        bars = ax.bar(weekday["weekday"].str[:3], weekday["baskets"], color=SERIES_1,
                      edgecolor="white", linewidth=2, width=0.7)
        ax.bar_label(bars, labels=[f"{v:,}" for v in weekday["baskets"]], padding=3,
                     fontsize=8, color=TEXT_SECONDARY)
        ax.grid(axis="y", color=GRID, linewidth=0.8)
        _style(ax, "Baskets by day of week", "", "Baskets")
        fig.tight_layout()
        return fig

    # ------------------------------------------------------------ network graph
    def cooccurrence_network(self, graph: ItemCooccurrenceGraph, n_items: int = 15,
                             min_weight: int = 1):
        """Circular layout of the top-n items; edge width ~ co-occurrence count."""
        top = sorted(graph.nodes, key=graph.support, reverse=True)[:n_items]
        sub = graph.subgraph(top)
        pos = {item: (math.cos(2 * math.pi * i / len(top)), math.sin(2 * math.pi * i / len(top)))
               for i, item in enumerate(top)}
        edges = list(sub.edges(min_weight))
        max_w = max((w for *_, w in edges), default=1)
        max_s = max(graph.support(i) for i in top)

        fig, ax = plt.subplots(figsize=(9, 9))
        for a, b, w in sorted(edges, key=lambda e: e[2]):
            (x1, y1), (x2, y2) = pos[a], pos[b]
            ax.plot([x1, x2], [y1, y2], color=EDGE, linewidth=0.3 + 5 * w / max_w,
                    alpha=0.25 + 0.6 * w / max_w, zorder=1)
        for item, (x, y) in pos.items():
            ax.scatter(x, y, s=150 + 1400 * graph.support(item) / max_s, color=SERIES_1,
                       edgecolors="white", linewidths=2, zorder=2)
            ha = "left" if x > 0.15 else "right" if x < -0.15 else "center"
            ax.text(x * 1.13, y * 1.13, item, ha=ha, va="center", fontsize=9,
                    color=TEXT_PRIMARY)
        ax.set_xlim(-1.75, 1.75)
        ax.set_ylim(-1.35, 1.35)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(f"Item co-occurrence graph (top {len(top)} items)\n"
                     "node size = baskets containing item, edge width = baskets bought together",
                     loc="left", fontsize=11, color=TEXT_PRIMARY)
        fig.tight_layout()
        return fig


class InteractiveCharts:
    """Altair (Vega-Lite) versions with hover tooltips for the dashboard."""

    @staticmethod
    def bar(df: pd.DataFrame, label: str, value: str, label_title: str, value_title: str,
            extra_tooltips: list[str] | None = None) -> alt.Chart:
        tooltips = [alt.Tooltip(label, title=label_title),
                    alt.Tooltip(value, title=value_title, format=",")]
        tooltips += [alt.Tooltip(c) for c in (extra_tooltips or [])]
        return (alt.Chart(df).mark_bar(color=CHART_TEAL, cornerRadiusEnd=4, height={"band": 0.75})
                .encode(y=alt.Y(f"{label}:N", sort="-x", title=None),
                        x=alt.X(f"{value}:Q", title=value_title),
                        tooltip=tooltips)
                .properties(height=max(220, 26 * len(df))))

    @staticmethod
    def line(df: pd.DataFrame, x: str, y: str, y_title: str, time_format: str = "%b %Y") -> alt.Chart:
        hover = alt.selection_point(fields=[x], nearest=True, on="pointerover", empty=False)
        base = alt.Chart(df).encode(x=alt.X(f"{x}:T", title=None, axis=alt.Axis(format=time_format)))
        line = base.mark_line(color=CHART_TEAL, strokeWidth=2)
        points = base.mark_point(color=CHART_TEAL, filled=True, size=70).encode(
            y=f"{y}:Q",
            opacity=alt.condition(hover, alt.value(1), alt.value(0)))
        rule = base.mark_rule(color="#94a3c4").encode(
            opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
            tooltip=[alt.Tooltip(f"{x}:T", title="Period", format=time_format),
                     alt.Tooltip(f"{y}:Q", title=y_title, format=",")]
        ).add_params(hover)
        return (line.encode(y=alt.Y(f"{y}:Q", title=y_title, scale=alt.Scale(zero=True)))
                + points + rule).properties(height=320)

    @staticmethod
    def histogram(dist: pd.DataFrame) -> alt.Chart:
        return (alt.Chart(dist).mark_bar(color=CHART_TEAL, cornerRadiusEnd=4)
                .encode(x=alt.X("basket_size:O", title="Distinct items in basket",
                                axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("baskets:Q", title="Baskets"),
                        tooltip=[alt.Tooltip("basket_size", title="Basket size"),
                                 alt.Tooltip("baskets", title="Baskets", format=","),
                                 alt.Tooltip("share_%", title="Share %")])
                .properties(height=300))
