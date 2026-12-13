"""Unit tests - run with:  python -m pytest -v"""
from __future__ import annotations

import io
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

from basket_system import (AppConfig, BasketAnalytics, BasketFilter, BasketSystem, DataCleaner,
                           DataLoader, DataValidationError, ItemCooccurrenceGraph, MinHeap, top_k)

SAMPLE_CSV = """Member_number,Date,itemDescription
1,01-01-2015,whole milk
1,01-01-2015,Whole Milk
1,01-01-2015,bread
1,01-01-2015,butter
2,01-01-2015,whole milk
2,01-01-2015,bread
2,05-02-2015,beer
2,05-02-2015,crisps
3,05-02-2015,beer
3,05-02-2015,crisps
3,05-02-2015,whole milk
3,31-02-2015,bread
4,,bread
x,10-03-2015,bread
4,10-03-2015,bread
""" + "4,10-03-2015,cream cheese\x20\n"  # trailing space on purpose


def make_system(tmp: Path) -> BasketSystem:
    csv = tmp / "sample.csv"
    csv.write_text(SAMPLE_CSV, encoding="utf-8")
    cfg = AppConfig(dataset_path=csv, database_path=tmp / "test.db",
                    cleaned_csv_path=tmp / "clean.csv", output_dir=tmp / "out",
                    log_file=tmp / "activity.log")
    system = BasketSystem(cfg)
    system.import_dataset()
    return system


class SystemTestCase(unittest.TestCase):
    """Builds a fresh database in a temp folder for each test and cleans it up."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.system = make_system(Path(self.tmp.name))
        self.repo = self.system.repo

    def tearDown(self):
        self.system.close()  # release the log file so Windows can delete the folder
        self.tmp.cleanup()


class TestDataLoader(unittest.TestCase):
    def test_missing_column_rejected(self):
        bad = io.StringIO("Member_number,Date\n1,01-01-2015\n")
        with self.assertRaises(DataValidationError):
            DataLoader().load(bad)

    def test_loads_as_text(self):
        df = DataLoader().load(io.StringIO(SAMPLE_CSV))
        self.assertEqual(len(df), 16)
        # pandas 2 stores text as object, pandas 3 as a string dtype
        self.assertTrue(all(pd.api.types.is_string_dtype(t) for t in df.dtypes))


class TestDataCleaner(unittest.TestCase):
    def setUp(self):
        raw = DataLoader().load(io.StringIO(SAMPLE_CSV))
        self.cleaner = DataCleaner()
        self.clean = self.cleaner.clean(raw)
        self.r = self.cleaner.report

    def test_invalid_rows_removed(self):
        self.assertEqual(self.r.rows_dropped_missing, 1)    # blank date
        self.assertEqual(self.r.invalid_member_numbers, 1)  # 'x'
        self.assertEqual(self.r.invalid_dates, 1)           # 31-02-2015

    def test_item_standardisation(self):
        self.assertEqual(self.r.items_case_fixed, 1)        # 'Whole Milk'
        self.assertEqual(self.r.items_whitespace_fixed, 1)  # 'cream cheese '
        self.assertIn("cream cheese", set(self.clean["item"]))
        self.assertTrue((self.clean["item"] == self.clean["item"].str.lower()).all())

    def test_duplicates_aggregated_into_quantity(self):
        self.assertEqual(self.r.exact_duplicate_rows, 1)
        milk = self.clean[(self.clean.member_number == 1) & (self.clean.item == "whole milk")]
        self.assertEqual(len(milk), 1)
        self.assertEqual(int(milk.quantity.iloc[0]), 2)

    def test_drop_strategy(self):
        clean = DataCleaner(duplicate_strategy="drop").clean(DataLoader().load(io.StringIO(SAMPLE_CSV)))
        self.assertTrue((clean.quantity == 1).all())

    def test_basket_id_and_dates(self):
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(self.clean["date"]))
        self.assertIn("1_20150101", set(self.clean["basket_id"]))
        self.assertEqual(self.r.baskets, 5)

    def test_to_baskets(self):
        baskets = DataCleaner.to_baskets(self.clean).set_index("basket_id")
        self.assertEqual(baskets.loc["1_20150101", "items"], ["bread", "butter", "whole milk"])
        self.assertEqual(baskets.loc["1_20150101", "total_quantity"], 4)


class TestDataProfiler(unittest.TestCase):
    def test_raw_and_clean_profiles(self):
        from basket_system.data_profiler import compare, profile_clean, profile_raw
        raw = DataLoader().load(io.StringIO(SAMPLE_CSV))
        cleaner = DataCleaner()
        clean = cleaner.clean(raw)
        before, after = profile_raw(raw), profile_clean(clean)
        self.assertEqual(before["rows"], len(raw))
        self.assertGreater(before["items_with_uppercase"], 0)   # 'Whole Milk'
        self.assertEqual(after["duplicate_lines"], 0)
        self.assertEqual(after["missing_total"], 0)
        self.assertEqual(compare(before, after).loc["Rows", "clean"], len(clean))


class TestRepository(SystemTestCase):
    def test_tables_populated(self):
        totals = self.repo.summary("Dataset totals").iloc[0]
        self.assertEqual(totals["baskets"], 5)
        self.assertEqual(totals["unique_members"], 4)
        self.assertEqual(totals["total_units"], 13)

    def test_foreign_keys_enforced(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.system.db.connect() as conn:
                conn.execute("INSERT INTO basket_items(transaction_id, item_id) VALUES (999, 1)")

    def test_searches(self):
        self.assertEqual(set(self.repo.search_by_member(2)["basket_code"]),
                         {"2_20150101", "2_20150205"})
        self.assertEqual(len(self.repo.search_by_item("milk")), 3)
        self.assertEqual(len(self.repo.search_by_date("2015-02-05")), 5)
        self.assertEqual(len(self.repo.search_by_date_range("2015-01-01", "2015-01-31")), 5)

    def test_combined_filter(self):
        df = self.repo.filter(BasketFilter(item_name="beer", month=2, min_basket_size=3))
        self.assertEqual(df["basket_code"].tolist(), ["3_20150205"])

    def test_create_update_delete(self):
        new_id = self.repo.add_basket_item("9", date(2015, 4, 1), "  Eggs ", 2)
        row = self.repo.get_basket_item(new_id)
        self.assertEqual((row["item_name"], row["quantity"], row["basket_code"]),
                         ("eggs", 2, "9_20150401"))
        # adding the same item again increases quantity
        self.assertEqual(self.repo.add_basket_item(9, "01-04-2015", "eggs", 1), new_id)
        self.assertEqual(self.repo.get_basket_item(new_id)["quantity"], 3)

        self.repo.update_basket_item(new_id, quantity=5, item_name="butter")
        row = self.repo.get_basket_item(new_id)
        self.assertEqual((row["item_name"], row["quantity"]), ("butter", 5))

        self.repo.delete_basket_item(new_id)
        self.assertIsNone(self.repo.get_basket_item(new_id))
        self.assertTrue(self.repo.get_basket("9_20150401").empty)  # empty basket removed

    def test_delete_basket_cascades(self):
        self.assertEqual(self.repo.delete_basket("1_20150101"), 3)
        with self.system.db.connect() as conn:
            orphans = conn.execute("SELECT COUNT(*) FROM basket_items WHERE transaction_id "
                                   "NOT IN (SELECT transaction_id FROM transactions)").fetchone()[0]
        self.assertEqual(orphans, 0)

    def test_invalid_inputs(self):
        for args in [("abc", "2015-01-01", "milk"), (-1, "2015-01-01", "milk"),
                     (1, "2015-13-01", "milk"), (1, "2015-01-01", "   "),
                     (1, "2015-01-01", "milk", 0)]:
            with self.assertRaises(ValueError):
                self.repo.add_basket_item(*args)
        with self.assertRaises(LookupError):
            self.repo.update_basket_item(99999, quantity=2)
        with self.assertRaises(LookupError):
            self.repo.delete_basket("nope")

    def test_sql_console_is_read_only(self):
        self.assertEqual(len(self.repo.run_select("SELECT * FROM items")), 6)
        for bad in ["DELETE FROM items", "DROP TABLE items",
                    "SELECT 1; DELETE FROM items", "", "SELECT * FROM missing_table"]:
            with self.assertRaises(ValueError):
                self.repo.run_select(bad)

    def test_sql_console_comments_and_semicolons_in_strings(self):
        # Regression: a trailing -- comment broke the LIMIT wrapper, and a ';'
        # inside a string literal was wrongly rejected as a second statement.
        self.assertEqual(len(self.repo.run_select("SELECT * FROM items -- all items")), 6)
        self.assertEqual(len(self.repo.run_select("SELECT * FROM items /* note */")), 6)
        self.assertEqual(len(self.repo.run_select(
            "SELECT * FROM items WHERE item_name = 'a;b' -- no match")), 0)
        # Hidden second statements are still rejected, even after a comment.
        for bad in ["SELECT 1 /* x */; DELETE FROM items", "SELECT 1; -- x\nDELETE FROM items"]:
            with self.assertRaises(ValueError):
                self.repo.run_select(bad)

    def test_exports(self):
        df = self.repo.all_lines()
        csv = self.system.exporter.to_csv(df, "lines", timestamp=False)
        xlsx = self.system.exporter.to_excel({"lines": df}, "report", timestamp=False)
        self.assertEqual(len(pd.read_csv(csv)), len(df))
        self.assertEqual(len(pd.read_excel(xlsx, sheet_name="lines")), len(df))
        self.assertIn("EXPORT CSV", "\n".join(self.system.logger.recent()))


class TestAnalytics(SystemTestCase):
    def setUp(self):
        super().setUp()
        self.a = BasketAnalytics(self.repo.all_lines())

    def test_overview_and_frequency(self):
        ov = self.a.overview()
        self.assertEqual(ov["baskets"], 5)
        top = self.a.most_frequent_items(1).iloc[0]
        self.assertEqual(top["item_name"], "bread")  # in 3 baskets (whole milk also 3, b < w)
        self.assertEqual(top["baskets"], 3)

    def test_basket_sizes_and_pairs(self):
        self.assertEqual(self.a.basket_size_stats()["max"], 3)
        pairs = self.a.common_combinations(2, 3)
        self.assertEqual(set(pairs.iloc[:2]["combination"]), {"beer + crisps", "bread + whole milk"})

    def test_activity(self):
        monthly = self.a.activity_over_time("M")
        self.assertEqual(monthly["baskets"].tolist(), [2, 2, 1])


class TestHeap(unittest.TestCase):
    def test_heap_orders(self):
        h = MinHeap()
        for x in [5, 3, 8, 1, 9, 2]:
            h.push(x)
        self.assertEqual([h.pop() for _ in range(len(h))], [1, 2, 3, 5, 8, 9])
        with self.assertRaises(IndexError):
            h.pop()

    def test_top_k_matches_sort(self):
        import random
        data = [random.randint(0, 1000) for _ in range(500)]
        self.assertEqual(top_k(data, 10, key=lambda x: x), sorted(data, reverse=True)[:10])
        self.assertEqual(top_k(data, 0, key=lambda x: x), [])
        self.assertEqual(len(top_k([1, 2], 5, key=lambda x: x)), 2)


class TestGraph(unittest.TestCase):
    def setUp(self):
        self.g = ItemCooccurrenceGraph.from_baskets([
            ["milk", "bread"], ["milk", "bread", "butter"], ["milk", "eggs"],
            ["beer", "crisps"], ["beer", "crisps"], ["milk", "milk"]])

    def test_structure(self):
        self.assertEqual(self.g.node_count(), 6)
        self.assertEqual(self.g.edge_count(), 5)
        self.assertEqual(self.g.weight("bread", "milk"), 2)
        self.assertEqual(self.g.weight("milk", "bread"), 2)  # undirected
        self.assertEqual(self.g.support("milk"), 4)          # duplicates in a basket count once

    def test_recommend(self):
        recs = self.g.recommend("bread", k=2)
        self.assertEqual(recs[0].item, "milk")
        self.assertAlmostEqual(recs[0].confidence, 1.0)
        self.assertAlmostEqual(recs[0].lift, 1.0 / (4 / 6))
        with self.assertRaises(KeyError):
            self.g.recommend("caviar")

    def test_bfs_and_components(self):
        self.assertEqual(self.g.bfs("eggs", max_depth=1), {"eggs": 0, "milk": 1})
        self.assertEqual(self.g.bfs("eggs", max_depth=2)["bread"], 2)
        comps = self.g.connected_components()
        self.assertEqual([len(c) for c in comps], [4, 2])

    def test_top_pairs_and_hubs(self):
        top2 = self.g.top_pairs(2)
        self.assertEqual({(a, b) for a, b, _ in top2}, {("beer", "crisps"), ("bread", "milk")})
        self.assertTrue(all(w == 2 for *_, w in top2))
        self.assertEqual(self.g.most_connected(1)[0], ("milk", 3))


if __name__ == "__main__":
    unittest.main()
