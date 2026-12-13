# Supermarket Basket Data Management and AI-Ready Analytics System

A Python application that loads, cleans, stores (SQLite), queries, analyses and
visualises supermarket basket data (`Supermarket_dataset_PAI.csv`: Member_number,
Date, itemDescription), with a Streamlit dashboard as the user interface.

## Features

| Area | What it does |
|---|---|
| Loading & cleaning | Validates columns; handles missing values, invalid member numbers, invalid dates; trims/lower-cases item names; merges repeated member-date-item rows into a `quantity`; builds a basket id (`member_YYYYMMDD`) |
| SQL database | Normalised SQLite schema (`members`, `items`, `transactions`, `basket_items`) with primary/foreign keys, `ON DELETE CASCADE`, indexes on member, date and item, and a `v_basket_lines` view |
| CRUD | Add, view, update and delete basket lines and whole baskets, with input validation. Update is limited to a line's quantity or item; a basket's member and date form its identifier, so changing them means deleting and re-adding |
| Search & filter | By member, exact item, item text, date range, year, month and basket size (any combination) |
| SQL console | Run read-only `SELECT` queries; 8 ready-made example queries |
| Analytics | Totals; most and least purchased items; member activity; daily, weekly and monthly trends; weekday pattern; basket-size statistics; common pairs and triples; repeat purchases; "customers who bought X also bought…" with confidence and lift |
| Data structures & algorithms | **Item co-occurrence graph** (adjacency map) with BFS traversal, connected components, hub ranking and recommendations; **hand-written binary min-heap** for O(n log k) top-k ranking |
| Visualisation | Interactive Altair charts with tooltips, plus 6 static matplotlib charts exported to PNG |
| Extensions | CSV/Excel export, activity log, input validation, `config.ini`, 28 unit tests, this README |

## Project structure

```
app.py                     Streamlit dashboard (DashboardUI class)
generate_evidence.py       Rebuilds DB and writes all evidence files to outputs/
config.ini                 Paths, cleaning and analytics settings
basket_system/
  config.py                AppConfig        - reads config.ini
  activity_logger.py       ActivityLogger   - audit/error log (logs/activity.log)
  data_loader.py           DataLoader       - read CSV, validate columns
  data_cleaner.py          DataCleaner      - cleaning, standardisation, basket ids
  database_manager.py      DatabaseManager  - schema, connections, bulk load
  basket_repository.py     BasketRepository - all SQL: CRUD, search, filter, summaries
  basket_analytics.py      BasketAnalytics  - pandas insights
  algorithms.py            MinHeap, top_k, ItemCooccurrenceGraph, AlgorithmService
  visualisation.py         VisualisationService (matplotlib), InteractiveCharts (Altair)
  report_exporter.py       ReportExporter   - CSV / Excel
  system.py                BasketSystem     - facade that wires the components together
tests/test_basket_system.py  unit tests
data/                      supermarket_basket.db, cleaned_basket_data.csv (generated)
outputs/                   charts/, sql_examples.md, algorithm_evidence.md, schema.sql,
                           cleaning_report.json, Excel report, exports (generated)
logs/activity.log          user activity log (generated)
```

## Installation

Requires Python 3.10 or later. Tested on a fresh clone with pandas 2.2 and pandas 3.1
(all 28 tests pass on both).

```bash
git clone https://github.com/pranati20/pai-assignment.git
cd pai-assignment
python -m venv venv
venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

> If you see `pyarrow requires NumPy 2.0 or newer`, run `pip install "pyarrow<20"`
> (or upgrade NumPy to 2.x).

## Running

```bash
# 1. Launch the dashboard (builds the database automatically on first run)
streamlit run app.py
#    then open http://localhost:8501

# 2. Regenerate all evidence files (DB, cleaned CSV, charts, SQL examples, Excel)
python generate_evidence.py

# 3. Run the unit tests
python -m pytest -v
```

### Dashboard pages
1. **Overview**: headline figures and the four main charts.
2. **Data loading & cleaning**: reload or upload the CSV, see the cleaning report and records.
3. **Explore & filter**: combine filters, view analytics for the filtered subset, download the results.
4. **SQL console**: example and custom read-only queries, plus the schema.
5. **Manage records (CRUD)**: add, view, update and delete basket items.
6. **Basket analytics**: items, members, activity over time, basket size, combinations, "also bought".
7. **Algorithms**: recommendations, BFS, hub items, top pairs, heap top-k, graph view, Big-O table.
8. **Charts gallery**: static charts, saveable as PNG.
9. **Export & activity log**: Excel/CSV report and recent activity.

## Configuration (`config.ini`)

`duplicate_strategy = aggregate` (default) merges repeated member-date-item rows into
`quantity`; `drop` discards them as entry errors. `top_n`, `min_pair_support` and
`recommendation_k` set the defaults for the analytics.

## Key data decisions

* **Basket** = all items bought by one member on one date (14,963 baskets).
* **Duplicates**: 759 repeated member-date-item rows. There is no quantity column, so a
  repeat could be a double-scan or a second unit. They are merged into one line with
  `quantity = count`. Pair analysis therefore counts each item once per basket, and
  total units (38,765) are preserved.
* **Item names**: 440 values had trailing spaces (`'cream cheese '`, `'roll products '`)
  and 383 had inconsistent case (`UHT-milk`, `Instant food products`). All names are
  trimmed and lower-cased, leaving 167 distinct items.
* Dates are converted from `dd-mm-yyyy` to ISO `YYYY-MM-DD` (range 2014-01-01 to 2015-12-30).
  No missing values or invalid dates exist in the supplied file, but the cleaner handles them.
