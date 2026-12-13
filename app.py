"""Streamlit dashboard - the presentation layer.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import textwrap
from datetime import date

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from basket_system import BasketFilter, BasketSystem, DataValidationError
from basket_system.basket_analytics import BasketAnalytics
from basket_system.basket_repository import SUMMARY_QUERIES
from basket_system.ui_theme import apply_theme, brand, page_header
from basket_system.visualisation import InteractiveCharts

st.set_page_config(page_title="Supermarket Basket Analytics",layout="wide")
apply_theme()


# ----------------------------------------------------------------- caching
@st.cache_resource
def get_system() -> BasketSystem:
    system = BasketSystem.from_config_file()
    system.ensure_database()
    return system


def data_version(system: BasketSystem) -> float:
    """Changes whenever the database file is written (import or CRUD)."""
    return system.config.database_path.stat().st_mtime_ns


@st.cache_data(show_spinner=False)
def cached_lines(_system: BasketSystem, version: float) -> pd.DataFrame:
    return _system.repo.all_lines()


@st.cache_resource(show_spinner="Building item co-occurrence graph...")
def cached_algorithms(_system: BasketSystem, version: float):
    return _system.algorithms()


class DashboardUI:
    """User interaction: one method per page, all data access via BasketSystem."""

    PAGES = {
        "Overview": "page_overview",
        "Data loading & cleaning": "page_data",
        "Explore & filter": "page_filter",
        "SQL console": "page_sql",
        "Manage records (CRUD)": "page_crud",
        "Basket analytics": "page_analytics",
        "Algorithms (graph & heap)": "page_algorithms",
        "Charts gallery": "page_charts",
        "Export & activity log": "page_export",
    }

    def __init__(self, system: BasketSystem) -> None:
        self.system = system
        self.charts = InteractiveCharts()

    # ---------------------------------------------------------------- helpers
    @property
    def version(self) -> float:
        return data_version(self.system)

    def lines(self) -> pd.DataFrame:
        return cached_lines(self.system, self.version)

    def analytics(self) -> BasketAnalytics:
        return BasketAnalytics(self.lines())

    def algorithms(self):
        return cached_algorithms(self.system, self.version)

    def download_buttons(self, df: pd.DataFrame, name: str, key: str) -> None:
        exp = self.system.exporter
        c1, c2, _ = st.columns([1, 1, 4])
        if c1.download_button("Download CSV", exp.csv_bytes(df), f"{name}.csv", "text/csv",
                              key=f"csv_{key}"):
            self.system.logger.info(f"DOWNLOAD CSV {name} ({len(df)} rows)")
        if c2.download_button("Download Excel", exp.excel_bytes({name: df}), f"{name}.xlsx",
                              key=f"xlsx_{key}"):
            self.system.logger.info(f"DOWNLOAD Excel {name} ({len(df)} rows)")

    def audit(self, message: str) -> None:
        self.system.logger.info(message)

    # ------------------------------------------------------------------- run
    def run(self) -> None:
        brand()
        st.sidebar.divider()
        page = st.session_state.setdefault("page", next(iter(self.PAGES)))
        for label in self.PAGES:
            if st.sidebar.button(label, key=f"nav_{label}", width="stretch",
                                 type="primary" if label == page else "secondary"):
                st.session_state["page"] = page = label
                st.rerun()
        st.sidebar.divider()
        st.sidebar.caption(f"Database: `{self.system.config.database_path.name}`")
        getattr(self, self.PAGES[page])()

    # ================================================================ pages
    def page_overview(self) -> None:
        page_header("Supermarket basket overview", "Key figures and trends across all members and baskets")
        a = self.analytics()
        ov = a.overview()
        cols = st.columns(5)
        for col, key in zip(cols, ["records (basket lines)", "baskets", "unique members",
                                   "unique items", "avg basket size"]):
            col.metric(key.capitalize(), f"{ov[key]:,}")
        st.caption(f"Data covers {ov['first date']} to {ov['last date']} · "
                   f"{ov['total units']:,} units purchased. A basket = one member's items on one date.")

        left, right = st.columns(2)
        with left:
            st.subheader("Top 10 items")
            st.altair_chart(self.charts.bar(a.most_frequent_items(10), "item_name", "baskets",
                                            "Item", "Baskets", ["support_%"]),
                            width="stretch")
        with right:
            st.subheader("Baskets per month")
            st.altair_chart(self.charts.line(a.activity_over_time("M"), "period", "baskets",
                                             "Baskets"), width="stretch")
        left, right = st.columns(2)
        with left:
            st.subheader("Basket size distribution")
            st.altair_chart(self.charts.histogram(a.basket_size_distribution()),
                            width="stretch")
        with right:
            st.subheader("Most active members")
            m = a.member_activity().head(10).assign(member=lambda d: d["member_id"].astype(str))
            st.altair_chart(self.charts.bar(m, "member", "baskets", "Member", "Baskets",
                                            ["units", "distinct_items"]),
                            width="stretch")

    # ---------------------------------------------------------------------
    def page_data(self) -> None:
        page_header("Data loading & cleaning", "Import, validate and clean the CSV, then rebuild the database")
        st.write("Import the CSV, validate it, clean it and rebuild the SQLite database. "
                 "**Re-importing replaces any CRUD edits.**")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Reload the configured dataset**")
            st.code(str(self.system.config.dataset_path.name))
            reload_clicked = st.button("Load / refresh dataset", type="primary")
        with c2:
            st.markdown("**…or upload another CSV with the same columns**")
            upload = st.file_uploader("CSV file", type="csv", label_visibility="collapsed")
            upload_clicked = st.button("Import uploaded file", disabled=upload is None)

        if reload_clicked or upload_clicked:
            self.audit("dataset re-import requested")
            try:
                with st.spinner("Loading, cleaning and storing..."):
                    self.system.import_dataset(upload if upload_clicked else None)
                st.cache_data.clear()
                st.success("Dataset imported and database rebuilt.")
            except (DataValidationError, ValueError, FileNotFoundError) as exc:
                self.system.logger.error(f"Import failed: {exc}")
                st.error(f"Import failed: {exc}")

        if self.system.cleaning_report is None:
            # Database existed from an earlier run; re-run cleaning in memory for the report
            raw = self.system.loader.load(self.system.config.dataset_path)
            self.system.raw, self.system.clean = raw, self.system.cleaner.clean(raw)
            self.system.cleaning_report = self.system.cleaner.report
        r = self.system.cleaning_report

        st.subheader("Cleaning report")
        cols = st.columns(4)
        cols[0].metric("Raw rows", f"{r.raw_rows:,}")
        cols[1].metric("Clean basket lines", f"{r.clean_rows:,}")
        cols[2].metric("Duplicate rows merged", f"{r.exact_duplicate_rows:,}")
        cols[3].metric("Baskets created", f"{r.baskets:,}")
        checks = pd.DataFrame([
            ("Required columns present", "Member_number, Date, itemDescription", "Pass"),
            ("Missing values", str(r.missing_values), f"{r.rows_dropped_missing} rows dropped"),
            ("Invalid member numbers", r.invalid_member_numbers, "dropped"),
            ("Invalid / unparseable dates", r.invalid_dates, "dropped"),
            ("Item names with stray whitespace", r.items_whitespace_fixed, "trimmed"),
            ("Item names with inconsistent case", r.items_case_fixed, "lower-cased"),
            ("Repeated member-date-item rows", r.exact_duplicate_rows,
             "merged into quantity" if r.duplicate_strategy == "aggregate" else "dropped"),
            ("Date range", f"{r.date_min} to {r.date_max}", "converted dd-mm-yyyy -> ISO date"),
        ], columns=["Check", "Found", "Action"])
        st.dataframe(checks.astype(str), hide_index=True, width="stretch")

        with st.expander("How duplicates are handled", expanded=True):
            st.markdown(
                "The dataset has no quantity column, so a repeated **member + date + item** row "
                "could be a double-scan *or* two units of the same product. The system keeps one "
                "basket line per item and stores the repeat count in `quantity` (strategy "
                f"`{r.duplicate_strategy}`, set in `config.ini`). Basket analysis therefore counts "
                "each item once per basket (pair counts are not inflated), while total units are "
                "still preserved. A side effect: a few baskets that were two copies of one item "
                "now have a basket size of 1.")

        t1, t2 = st.tabs(["Cleaned records", "Raw records"])
        with t1:
            clean = self.system.clean.assign(date=self.system.clean["date"].dt.date)
            st.dataframe(clean.head(500), hide_index=True, width="stretch")
            st.caption(f"Showing first 500 of {len(clean):,} cleaned lines.")
        with t2:
            st.dataframe(self.system.raw.head(500), hide_index=True, width="stretch")

    # ---------------------------------------------------------------------
    def page_filter(self) -> None:
        page_header("Explore & filter", "Slice basket data by member, item, date and basket size")
        lines = self.lines()
        dmin = pd.to_datetime(lines["transaction_date"]).min().date()
        dmax = pd.to_datetime(lines["transaction_date"]).max().date()

        with st.form("filters"):
            c = st.columns(4)
            member = c[0].text_input("Member number", placeholder="e.g. 1808")
            item = c[1].selectbox("Item", ["(any)"] + self.system.repo.item_names())
            item_text = c[2].text_input("…or item contains", placeholder="e.g. milk")
            use_dates = c[3].checkbox("Filter by date range")
            c = st.columns(4)
            dates = c[0].date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
            year = c[1].selectbox("Year", ["(any)", 2014, 2015])
            month = c[2].selectbox("Month", ["(any)"] + list(range(1, 13)),
                                   format_func=lambda m: m if m == "(any)" else date(2000, m, 1).strftime("%B"))
            size = c[3].slider("Basket size (distinct items)", 1, 15, (1, 15))
            submitted = st.form_submit_button("Apply filters", type="primary")

        try:
            f = BasketFilter(
                member_id=self.system.repo.validate_member_id(member) if member.strip() else None,
                item_name=None if item == "(any)" else item,
                item_contains=item_text.strip() or None,
                start_date=dates[0] if use_dates and len(dates) == 2 else None,
                end_date=dates[1] if use_dates and len(dates) == 2 else None,
                year=None if year == "(any)" else year,
                month=None if month == "(any)" else month,
                min_basket_size=size[0] if size[0] > 1 else None,
                max_basket_size=size[1] if size[1] < 15 else None,
            )
        except ValueError as exc:
            st.error(str(exc))
            return
        result = self.system.repo.filter(f)
        if submitted:
            active = {k: v for k, v in f.__dict__.items() if v is not None}
            self.system.logger.info(f"FILTER {active} -> {len(result)} rows")

        st.subheader(f"{len(result):,} matching basket lines "
                     f"· {result['basket_code'].nunique():,} baskets "
                     f"· {result['member_id'].nunique():,} members")
        if result.empty:
            st.info("No records match these filters.")
            return
        st.dataframe(result, hide_index=True, width="stretch", height=350)
        self.download_buttons(result, "filtered_basket_data", "filter")

        sub = BasketAnalytics(result.rename(columns={}))
        left, right = st.columns(2)
        with left:
            st.markdown("**Top items in the filtered data**")
            st.altair_chart(self.charts.bar(sub.most_frequent_items(10), "item_name", "baskets",
                                            "Item", "Baskets"), width="stretch")
        with right:
            st.markdown("**Filtered baskets per month**")
            act = sub.activity_over_time("M")
            if len(act) > 1:
                st.altair_chart(self.charts.line(act, "period", "baskets", "Baskets"),
                                width="stretch")
            else:
                st.dataframe(act, hide_index=True)

    # ---------------------------------------------------------------------
    def page_sql(self) -> None:
        page_header("SQL console", "Run read-only queries against the SQLite database")
        st.caption("Read-only: only SELECT / WITH queries run, on a read-only connection.")
        example = st.selectbox("Example queries", list(SUMMARY_QUERIES))
        sql = st.text_area("SQL", value=textwrap.dedent(SUMMARY_QUERIES[example]).strip(),
                           height=200, key=f"sql_{example}")
        if st.button("Run query", type="primary"):
            try:
                df = self.system.repo.run_select(sql)
                st.success(f"{len(df):,} rows")
                st.dataframe(df, hide_index=True, width="stretch")
                self.download_buttons(df, "sql_query_result", "sql")
            except ValueError as exc:
                self.system.logger.warning(f"Rejected SQL: {exc}")
                st.error(str(exc))
        with st.expander("Database schema (tables, keys, indexes)"):
            st.code(self.system.db.schema_sql(), language="sql")

    # ---------------------------------------------------------------------
    def _view_basket(self, repo) -> None:
        c = st.columns(2)
        member = c[0].text_input("Member number", "1808", key="view_member")
        day = c[1].date_input("Date", date(2015, 7, 21), key="view_day")
        try:
            code = f"{repo.validate_member_id(member)}_{day:%Y%m%d}"
            basket = repo.get_basket(code)
            if basket.empty:
                st.info(f"No basket {code}. Member {member}'s baskets:")
                st.dataframe(repo.search_by_member(member)[["basket_code", "transaction_date"]]
                             .drop_duplicates(), hide_index=True)
            else:
                st.markdown(f"Basket **{code}**: {len(basket)} items")
                st.dataframe(basket, hide_index=True, width="stretch")
        except ValueError as exc:
            st.error(str(exc))

    def page_crud(self) -> None:
        page_header("Manage records", "Create, view, update and delete basket items")
        repo = self.system.repo
        t_add, t_view, t_upd, t_del = st.tabs(["Add", "View basket", "Update", "Delete"])

        with t_add:
            with st.form("add"):
                c = st.columns(4)
                member = c[0].text_input("Member number", "1000")
                day = c[1].date_input("Date", date(2015, 6, 1))
                item = c[2].text_input("Item description", "whole milk")
                qty = c[3].number_input("Quantity", 1, 100, 1)
                if st.form_submit_button("Add to basket", type="primary"):
                    try:
                        new_id = repo.add_basket_item(member, day, item, qty)
                        self.audit(f"CRUD add line #{new_id}: member {member}, {day}, {item} x{qty}")
                        st.success(f"Saved as basket item #{new_id}.")
                        st.dataframe(repo.get_basket(f"{int(member)}_{day:%Y%m%d}"), hide_index=True)
                    except ValueError as exc:
                        st.error(str(exc))

        with t_view:
            self._view_basket(repo)

        with t_upd:
            line_id = st.number_input("Basket item id (see the View tab)", 1, step=1, key="upd_id")
            current = repo.get_basket_item(line_id)
            if current is None:
                st.warning("No basket line with that id.")
            else:
                st.write(f"Current: **{current['item_name']}** × {current['quantity']} in basket "
                         f"`{current['basket_code']}`")
                with st.form("update"):
                    c = st.columns(2)
                    names = repo.item_names()
                    new_item = c[0].selectbox("Item", names, index=names.index(current["item_name"]))
                    new_qty = c[1].number_input("Quantity", 1, 100, int(current["quantity"]))
                    if st.form_submit_button("Save changes", type="primary"):
                        try:
                            repo.update_basket_item(
                                line_id, quantity=new_qty,
                                item_name=None if new_item == current["item_name"] else new_item)
                            self.audit(f"CRUD update line #{line_id} -> {new_item} x{new_qty}")
                            st.success("Updated.")
                            st.dataframe(repo.get_basket(current["basket_code"]), hide_index=True)
                        except (ValueError, LookupError) as exc:
                            st.error(str(exc))

        with t_del:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Delete one basket line**")
                del_id = st.number_input("Basket item id", 1, step=1, key="del_id")
                row = repo.get_basket_item(del_id)
                st.caption(f"{row['item_name']} in {row['basket_code']}" if row else "Not found")
                if st.button("Delete line", disabled=row is None):
                    repo.delete_basket_item(del_id)
                    self.audit(f"CRUD delete line #{del_id}")
                    st.success(f"Deleted line #{del_id}.")
            with c2:
                st.markdown("**Delete a whole basket**")
                code = st.text_input("Basket code (member_YYYYMMDD)", key="del_code")
                if st.button("Delete basket", disabled=not code.strip()):
                    try:
                        n = repo.delete_basket(code)
                        self.audit(f"CRUD delete basket {code} ({n} lines)")
                        st.success(f"Deleted basket {code} ({n} lines).")
                    except LookupError as exc:
                        st.error(str(exc))

    # ---------------------------------------------------------------------
    def page_analytics(self) -> None:
        page_header("Basket analytics", "Item popularity, member behaviour, trends and combinations")
        a = self.analytics()
        top_n = st.slider("Rows to show", 5, 30, self.system.config.top_n)
        t = st.tabs(["Items", "Members", "Activity over time", "Basket size",
                     "Item combinations", "Also bought…"])
        with t[0]:
            c1, c2 = st.columns(2)
            c1.markdown("**Most frequently purchased**")
            c1.dataframe(a.most_frequent_items(top_n), hide_index=True, width="stretch")
            c2.markdown("**Least frequently purchased**")
            c2.dataframe(a.least_frequent_items(top_n), hide_index=True, width="stretch")
            st.markdown("**Repeat purchases** - members who bought the item on more than one day")
            st.dataframe(a.repeat_purchases(top_n), hide_index=True, width="stretch")
        with t[1]:
            members = a.member_activity()
            st.markdown(f"**Purchases per member** ({len(members):,} members, "
                        f"median {members['baskets'].median():.0f} baskets each)")
            st.dataframe(members.head(top_n), hide_index=True, width="stretch")
            self.download_buttons(members, "member_activity", "members")
        with t[2]:
            freq = st.radio("Granularity", ["Daily", "Weekly", "Monthly"], index=2, horizontal=True)
            act = a.activity_over_time({"Daily": "D", "Weekly": "W", "Monthly": "M"}[freq])
            st.altair_chart(self.charts.line(act, "period", "baskets", "Baskets",
                                             "%d %b %Y" if freq != "Monthly" else "%b %Y"),
                            width="stretch")
            c1, c2 = st.columns(2)
            c1.dataframe(act, hide_index=True, width="stretch")
            c2.altair_chart(self.charts.bar(a.weekday_activity(), "weekday", "baskets",
                                            "Weekday", "Baskets"), width="stretch")
        with t[3]:
            stats = a.basket_size_stats()
            cols = st.columns(len(stats))
            for col, (k, v) in zip(cols, stats.items()):
                col.metric(k.capitalize(), v)
            st.altair_chart(self.charts.histogram(a.basket_size_distribution()),
                            width="stretch")
        with t[4]:
            size = st.radio("Combination size", [2, 3], horizontal=True,
                            format_func=lambda s: "Pairs" if s == 2 else "Triples")
            st.dataframe(a.common_combinations(size, top_n), hide_index=True,
                         width="stretch")
        with t[5]:
            self._also_bought(top_n)

    def _also_bought(self, k: int) -> None:
        alg = self.algorithms()
        items = sorted(alg.graph.nodes)
        c = st.columns(3)
        item = c[0].selectbox("Customers who bought…", items, index=items.index("whole milk"))
        rank_by = c[1].selectbox("Rank by", ["confidence", "lift", "together"])
        min_t = c[2].number_input("Min. baskets together", 1, 200, 5)
        recs = alg.recommend(item, k, rank_by, min_t)
        st.markdown(f"**…also bought** (from {alg.graph.support(item):,} baskets with {item})")
        st.dataframe(recs, hide_index=True, width="stretch")
        st.caption("confidence = P(B | A) · lift = confidence ÷ P(B); lift > 1 means bought "
                   "together more often than chance.")

    # ---------------------------------------------------------------------
    def page_algorithms(self) -> None:
        page_header("Data structures & algorithms", "Co-occurrence graph, BFS and heap-based top-k ranking")
        alg = self.algorithms()
        g = alg.graph
        st.markdown(
            "**Item co-occurrence graph** - a weighted, undirected graph stored as an adjacency "
            "map `{item: {other_item: baskets_together}}`. Items are nodes; an edge's weight is "
            "the number of baskets containing both items. A hand-written **binary min-heap** "
            "ranks the top-k results.")
        cols = st.columns(4)
        for col, (k, v) in zip(cols, alg.graph_stats().items()):
            col.metric(k.capitalize(), f"{v:,}")

        k = st.slider("k (top-k size)", 3, 25, 10)
        t = st.tabs(["Recommendations", "BFS related items", "Hub items", "Strongest pairs",
                     "Largest baskets (heap)", "Graph view", "Complexity"])
        with t[0]:
            self._also_bought(k)
        with t[1]:
            c = st.columns(3)
            items = sorted(g.nodes)
            start = c[0].selectbox("Start item", items, index=items.index("brandy"), key="bfs")
            depth = c[1].slider("Max hops", 1, 3, 2)
            w = c[2].number_input("Min edge weight", 1, 200, 10)
            related = alg.related_items(start, depth, w)
            st.markdown(f"Breadth-first search reached **{len(related)}** items within {depth} "
                        f"hop(s) using edges bought together ≥ {w} times.")
            st.dataframe(related, hide_index=True, width="stretch")
        with t[2]:
            weighted = st.toggle("Weighted degree (sum of edge weights)", True)
            hubs = alg.most_connected(k, weighted)
            col = "weighted_degree" if weighted else "degree"
            st.altair_chart(self.charts.bar(hubs, "item", col, "Item", col.replace("_", " ")),
                            width="stretch")
        with t[3]:
            st.dataframe(alg.top_pairs(k), hide_index=True, width="stretch")
        with t[4]:
            st.dataframe(alg.largest_baskets(k), hide_index=True, width="stretch")
            st.markdown("**Most active members (heap top-k)**")
            st.dataframe(alg.most_active_members(k), hide_index=True)
        with t[5]:
            n = st.slider("Items to draw", 8, 25, 15)
            fig = self.system.charts.cooccurrence_network(g, n)
            st.pyplot(fig, width="content")
            plt.close(fig)
        with t[6]:
            st.table(pd.DataFrame([
                ("Build graph", "O(Σ kᵢ²)", "kᵢ = distinct items in basket i; baskets are small (mean 2.5)"),
                ("Edge weight lookup", "O(1)", "dictionary-of-dictionaries"),
                ("Recommend for item", "O(d log k)", "d = item's degree, heap of size k"),
                ("Top-k pairs", "O(E log k)", "vs O(E log E) for a full sort"),
                ("BFS traversal", "O(V + E)", "queue + visited set"),
                ("Heap push / pop", "O(log n)", "sift up / sift down"),
                ("Space", "O(V + E)", "V = 167 items, E ≈ 6,260 pairs"),
            ], columns=["Operation", "Time", "Notes"]))

    # ---------------------------------------------------------------------
    def page_charts(self) -> None:
        page_header("Charts gallery", "Report-ready static charts")
        st.caption("Static matplotlib versions of the key charts, for reports. "
                   "Use the button to save them as PNG files.")
        figs = self._static_figures()
        if st.button("Save all charts as PNG", type="primary"):
            paths = [self.system.charts.save(fig, f"{name}.png") for name, fig in figs.items()]
            self.system.logger.info(f"EXPORT {len(paths)} charts to {paths[0].parent}")
            st.success(f"Saved {len(paths)} charts to `{paths[0].parent}`")
        names = list(figs)
        for i in range(0, len(names), 2):
            cols = st.columns(2)
            for col, name in zip(cols, names[i:i + 2]):
                col.pyplot(figs[name])
                plt.close(figs[name])

    def _static_figures(self) -> dict:
        a, vs = self.analytics(), self.system.charts
        return {
            "01_top_items": vs.top_items_chart(a.most_frequent_items(15)),
            "02_monthly_baskets": vs.activity_line_chart(a.activity_over_time("M")),
            "03_active_members": vs.active_members_chart(a.member_activity().head(10)),
            "04_basket_size_histogram": vs.basket_size_histogram(a.basket_sizes()),
            "05_weekday_activity": vs.weekday_chart(a.weekday_activity()),
            "06_cooccurrence_graph": vs.cooccurrence_network(self.algorithms().graph, 15),
        }

    # ---------------------------------------------------------------------
    def page_export(self) -> None:
        page_header("Export & activity log", "Download reports and review recent system activity")
        a, alg = self.analytics(), self.algorithms()
        report = {
            "Overview": pd.DataFrame(list(a.overview().items()), columns=["metric", "value"]).astype(str),
            "Item frequency": a.item_frequency(),
            "Member activity": a.member_activity(),
            "Monthly activity": a.activity_over_time("M").assign(period=lambda d: d["period"].dt.date),
            "Basket sizes": a.basket_size_distribution(),
            "Top pairs": alg.top_pairs(50),
            "Hub items": alg.most_connected(20, weighted=True),
        }
        st.subheader("Full analytics report")
        st.write("Sheets: " + ", ".join(report))
        c1, c2 = st.columns(2)
        if c1.button("Save Excel report to outputs/", type="primary"):
            path = self.system.exporter.to_excel(report, "basket_analytics_report")
            st.success(f"Saved `{path}`")
        if c2.button("Save each sheet as CSV to outputs/"):
            paths = [self.system.exporter.to_csv(df, name) for name, df in report.items()]
            st.success(f"Saved {len(paths)} CSV files to `{paths[0].parent}`")
        st.download_button("Download Excel report",
                           self.system.exporter.excel_bytes(report), "basket_analytics_report.xlsx")
        st.divider()
        st.subheader("Cleaned database records")
        self.download_buttons(self.lines(), "cleaned_basket_lines", "all")

        st.divider()
        st.subheader("Recent activity log")
        log = self.system.logger.recent(100)
        st.code("\n".join(reversed(log)) or "(empty)", language=None)



if __name__ == "__main__":
    DashboardUI(get_system()).run()
