# Reflective Report: Supermarket Basket Data Management and AI-Ready Analytics System

## 1. Project Overview

A supermarket holds basket-level records of which registered members bought which items on which dates. The CSV has three fields (Member_number, Date, itemDescription) and 38,765 rows, with no price, revenue or branch data. I therefore built a system for basket behaviour rather than sales value.

The application loads and validates the CSV, cleans it, stores it in a normalised SQLite database, retrieves it with SQL, analyses it with pandas and SQL, and presents it in a Streamlit dashboard. Its algorithmic core is an item co-occurrence graph and a hand-written heap. Main features are CRUD, combined filtering, a read-only SQL console, six charts, CSV/Excel export, activity logging, a configuration file, unit tests and a README.

It supports four kinds of analysis: basket analysis (size, timing), item relationships (pairs, "also bought"), customer activity (frequency, repeat purchases) and AI-ready preparation (clean, typed, keyed data and a graph that can feed a recommender).

## 2. Requirement Analysis

**Functional requirements.** The system must: (1) load a CSV and reject files missing required columns; (2) clean and validate records; (3) store them relationally; (4) search by member, item, date, date range, year, month and basket size; (5) create, update and delete records; (6) produce summaries, top and bottom items, member activity, time trends, basket sizes, item combinations and recommendations; (7) run a data-structure algorithm; (8) draw at least three charts; (9) export results.

**Non-functional requirements.**
- *Usability:* one dashboard page per task, with validation messages instead of stack traces.
- *Maintainability and readability:* small single-purpose classes with type hints and docstrings.
- *Reliability and error handling:* invalid input is rejected before it reaches the database, foreign keys are enforced, and failures are logged.
- *Efficiency:* indexed searches and O(n log k) ranking.
- *Scalability:* the layers are separable, so storage or analytics could be swapped (Section 9).

## 3. Software Design and Implementation

The code is a `basket_system` package with one class per responsibility, wired together by a facade.

| Class | Responsibility |
|---|---|
| `AppConfig` | Reads `config.ini` (paths, date format, duplicate strategy, analytics settings) |
| `DataLoader` | Reads the CSV as text and validates required columns |
| `DataCleaner` | Cleaning, standardisation, basket identifiers, cleaning report |
| `DataProfiler` | Raw versus clean data quality profile |
| `DatabaseManager` | Schema creation, connections (foreign keys on), bulk load |
| `BasketRepository` | All SQL: CRUD, search, filters, summary queries |
| `BasketAnalytics` | pandas insights |
| `MinHeap`, `ItemCooccurrenceGraph`, `AlgorithmService` | Data structures and algorithms |
| `VisualisationService`, `InteractiveCharts` | matplotlib PNGs and Altair charts |
| `ReportExporter` | CSV and Excel output |
| `ActivityLogger` | Audit and error log |
| `BasketSystem` | Facade composing the above |
| `DashboardUI` (`app.py`) | Streamlit presentation layer |

Dependencies point one way: the UI calls `BasketSystem`, which calls the services, which call the repository and database. Nothing below the UI imports Streamlit, so every component can be tested without a browser. SQL lives only in `BasketRepository`, so a schema change touches one file. Constructors receive their collaborators (for example the repository takes a `DatabaseManager`), so tests substitute temporary databases. The cleaned DataFrame, the SQL layer and the graph are separate, reusable outputs, so future AI work (a recommender, a classifier, association rules) can consume them without touching the UI or the loader.

## 4. Dataset Preparation and Database Design

### Cleaning

`DataCleaner` works in this order:

1. **Missing values:** counted per column and rows dropped. The result was 0 missing values.
2. **Dates:** parsed with the explicit format `%d-%m-%Y` from `config.ini`; invalid dates are dropped. 0 were invalid. Values range from 2014-01-01 to 2015-12-30.
3. **Member numbers:** coerced to integers; non-numeric values are removed (0 found).
4. **Item names:** trimmed and lower-cased. 823 names were standardised (440 whitespace, 383 case), leaving 167 distinct items.
5. **Basket identifier:** `member_YYYYMMDD`, for example `1249_20140101`. All items a member bought on one date form one basket, giving 14,963 baskets for 3,898 members.
6. **Duplicates:** see below.

**Duplicate handling.** The brief notes that a repeated member-date-item row may be a data-entry duplicate or a genuine second purchase. The data cannot distinguish them: there is no time or quantity field. 759 rows repeated an existing member-date-item combination. By default they are aggregated: one database row per member, date and item, with `quantity` counting the repeats. This preserves information (38,006 lines carrying 38,765 units) and keeps the uniqueness constraint. A setting, `duplicate_strategy = drop`, treats repeats as errors instead. I chose aggregation because discarding rows is irreversible, while an unneeded quantity is harmless. Co-occurrence counts use distinct items per basket, so this choice does not affect them.

**Assumptions and limitations.** One basket per member per day, because there are no timestamps. The dataset has no prices, so no revenue analysis is possible. Only registered members appear, so non-member shoppers are invisible.

### Schema

The database has four tables (see `outputs/er_diagram.png` and `outputs/schema.sql`):

- `members(member_id PK)`
- `items(item_id PK, item_name UNIQUE)`
- `transactions(transaction_id PK, basket_code UNIQUE, member_id FK, transaction_date)`, with `UNIQUE(member_id, transaction_date)` and a CHECK that the date is valid
- `basket_items(basket_item_id PK, transaction_id FK, item_id FK, quantity ≥ 1)`, with `UNIQUE(transaction_id, item_id)`

`basket_items` is a junction table resolving the many-to-many relationship between baskets and items. Item names are stored once, which removes repetition and update anomalies (third normal form). Deleting a member or basket cascades to dependants, but an item in use cannot be deleted. Indexes cover member, date and item lookups, and a view, `v_basket_lines`, flattens the joins.

**CRUD.** All statements are parameterised. Insert adds the member and item if absent and creates or reuses the basket. Retrieval uses the view with optional filters. Update changes the quantity or the item of a line. Delete removes a line, and removes the basket when it becomes empty, or removes a whole basket. Representative queries:

```sql
SELECT i.item_name, COUNT(*) AS baskets
FROM basket_items bi JOIN items i ON i.item_id = bi.item_id
GROUP BY i.item_id ORDER BY baskets DESC LIMIT 10;
```

This returned whole milk (2,363 baskets), other vegetables (1,827) and rolls/buns (1,646). Further queries with output are in `outputs/sql_examples.md`.

## 5. Data Structures and Algorithms

I implemented two structures: Option A (co-occurrence graph) and Option B (priority queue).

### Item co-occurrence graph

**Why it fits.** Market-basket questions are about relationships between items, and a graph represents relationships directly.

**Representation.** Nodes are items. An undirected edge joins two items bought in the same basket, and its weight is the number of baskets containing both. It is stored as a dictionary of dictionaries (`adj[a][b] = weight`), giving O(1) weight lookup and compact storage for a sparse graph. The built graph has 167 nodes and 6,260 edges (density 0.45).

**Algorithms and outputs.**
- *Recommendation* ("customers who bought X also bought…"): scan the neighbours of X and rank by co-occurrence count, confidence and lift. For whole milk the top partners are other vegetables (222 baskets), rolls/buns (209) and soda (174).
- *Hub ranking:* weighted degree identifies the most connected items (whole milk 4,533, other vegetables 3,362).
- *Breadth-first search:* finds items within n hops of a starting item, and connected components.
- *Top pairs:* strongest edges ranked with the heap.

**Efficiency.**

| Operation | Time |
|---|---|
| Build graph | O(Σkᵢ²), where kᵢ is the distinct items in basket i (mean ≈ 2.5, so cheap) |
| Weight lookup | O(1) |
| Recommend for item | O(d log k), d = item degree |
| BFS / components | O(V + E) |
| Space | O(V + E) |

An adjacency matrix would need V² = 27,889 cells and make neighbour scans O(V), so the adjacency map is better here and scales better as the catalogue grows.

### Min-heap for top-k

I wrote a binary min-heap (sift-up and sift-down) rather than only using `heapq`, so the mechanism is visible. `top_k` keeps a heap of size k: each new item beats the root or is discarded. Time is O(n log k) and space O(k), against O(n log n) for sorting everything. It ranks items, members, basket sizes and pairs. Tests confirm it matches `sorted()` output.

## 6. Analytics, Visualisation and AI Relevance

**Filters.** Records can be filtered by member, exact item or item text, date range, year, month and basket size, in any combination (more than the required three). Analytics recompute for the filtered subset, which can be downloaded.

**Charts.** Six static matplotlib charts are saved in `outputs/charts/`: top items, monthly baskets, most active members, basket-size histogram, weekday activity and the co-occurrence graph. The dashboard shows interactive Altair equivalents with tooltips.

**What it tells staff.** Whole milk, other vegetables, rolls/buns and soda dominate, which guides stocking and shelf placement. Basket-size and weekday charts support staffing and promotion timing. Member-activity tables identify loyal customers.

One finding needed interpretation: the lift for whole milk with its most frequent partners is below 1 (for example 0.77 with other vegetables). Whole milk is so common that pairs involving it occur slightly less often than independence would predict. Raw counts and confidence therefore make these pairs look important when they are not. This is why the "also bought" view shows lift alongside confidence, and ranks by lift for niche items (minimum 20 co-occurrences, to avoid noisy ratios).

**AI relevance.** The system is a foundation for later AI work:
- *Recommendation systems:* the weighted graph is item-based collaborative filtering in its simplest form.
- *Association rule mining:* support, confidence and lift are already computed; Apriori or FP-Growth would extend this to larger itemsets.
- *Customer segmentation:* member frequency and basket features can feed clustering.
- *Intelligent dashboards and decision support:* the repository and analytics layers could back a forecasting or natural-language interface.
Clean typed data, stable identifiers and a documented cleaning report are the AI-readiness the task asks for.

## 7. Testing and Debugging

There are 28 automated tests (`python -m pytest -v`), all passing, written with `unittest` and run through pytest. Each test class builds a temporary database, so tests do not touch real data.

| Area | Examples of what is tested |
|---|---|
| Loading | Missing column rejected; data read as text |
| Cleaning | Invalid rows removed; names standardised; duplicates aggregated or dropped by strategy; basket ids and dates |
| Profiling | Raw and clean quality profiles |
| SQL / CRUD | Tables populated; foreign keys enforced; searches and combined filters; create, update, delete; cascade delete; invalid inputs; SQL console accepts only read-only queries; exports |
| Analytics | Totals, frequencies, basket sizes, pairs, activity |
| Heap | Ordering; `top_k` equals a full sort |
| Graph | Structure, recommendations, BFS, components, top pairs, hubs |

Cross-checking: the SQL totals (38,006 lines, 14,963 baskets, 3,898 members, 167 items) match the pandas figures and the cleaning report. Charts were checked visually against the tables behind them. Screenshots of the dashboard are in the appendix.

**Bugs and issues.** The main environment issue was a Streamlit dependency (`pyarrow`) requiring NumPy 2.x; pinning `pyarrow<20` resolved it and is documented in the README. While testing the SQL console with edge cases, I found two defects in `run_select`. First, a query ending in a `--` comment failed with "incomplete input": the query is wrapped in `SELECT * FROM (...) LIMIT n` to cap the rows, and the comment swallowed the closing bracket. Second, the single-statement check rejected a semicolon inside a string literal such as `'a;b'`, because it searched the raw text. Both failed safely (a valid query was refused and nothing unsafe got through), but they hurt usability. I fixed them by removing comments and ignoring quoted text before the checks, and added a regression test that also confirms hidden second statements are still rejected.

## 8. External Tools, Libraries and AI Use

| Tool | Use and justification | Alternatives considered |
|---|---|---|
| **pandas** | Loading, cleaning, grouping and Excel export | `csv` module (too low-level for cleaning); Polars (faster, but unnecessary at 38,765 rows) |
| **sqlite3** | Relational storage, with no server or setup; parameterised SQL shows the queries directly | SQLAlchemy adds portability and an ORM but also a layer the project does not need; MySQL or PostgreSQL need a server |
| **matplotlib** | Reproducible static PNGs for the report | Plotly and Altair (interactive; Altair is used for the dashboard) |
| **Altair** | Interactive dashboard charts | Plotly, matplotlib |
| **logging** | Standard-library levels and file handler for the audit log | `print` or a hand-written log file |
| **unittest + pytest** | `unittest` structure with pytest as runner and reporter | Plain pytest functions with fixtures |
| **Streamlit** | A multi-page dashboard in pure Python | Flask or Django (need templates); Dash (more verbose) |
| **openpyxl** | Excel export | `xlsxwriter` |

I did **not** use NetworkX or SQLAlchemy. The co-occurrence graph is my own class, which suited a module about data structures and let me document the Big-O of each operation. NetworkX would be the better choice for production work or for advanced graph algorithms such as community detection.

**AI use.** I used Claude as a coding assistant during development. It helped generate and refactor code and tests under my direction. I specified the requirements and design decisions (for example the duplicate-handling strategy and the choice of graph and heap), ran the code and test suite, checked database results against pandas, reviewed the outputs and charts, and edited the material before submitting. The analysis and reflections in this report are my own.

## 9. Critical Reflection and Future Improvements

**What worked well.** Separating SQL, analytics and presentation made testing easy and kept changes local. The aggregation strategy kept all source information. The graph answered the main business question simply, and interpreting lift avoided misleading conclusions.

**Challenges.** Duplicate semantics cannot be resolved from the data. Dates in `dd-mm-yyyy` format are ambiguous unless the format is explicit. Strong recommendations are hard to find because popular items dominate raw counts.

**Is the structure appropriate?** The graph is appropriate for 167 items. With about 6,260 edges (45% density) it is fairly dense, so edge-weight thresholds are needed to find meaningful structure. The heap is well suited to top-k, though at this scale the gain over sorting is small. I did not implement the tree option (Option C); a balanced tree or indexed date column would help range queries, but SQLite's B-tree indexes already do this.

**Database improvements.** Add a separate dated `visits` table if timestamps appear; add a `category` table for items; store prices if available; and add migrations.

**Scalability.** For millions of baskets: keep SQLite for prototyping but move to PostgreSQL with partitioning by date; build the graph with sparse matrices and a minimum-support threshold to avoid O(k²) blow-up on large baskets; process the CSV in chunks, or use Dask or Spark for distributed cleaning and aggregation; parallelise graph construction by basket partition; and use GPU libraries only if models (embeddings, neural recommenders) are introduced. Pagination and caching would keep the dashboard responsive.

**Other limits.** There are no automated UI tests; the lack of timestamps and prices limits the analysis; and the 2014–2015 data may not reflect current behaviour.

## 10. Conclusion

The system takes a raw three-column CSV to a validated, normalised database, a tested analytics layer, an algorithmic module and an interactive dashboard, with documented decisions on duplicates, naming and basket identity. It demonstrates object-oriented design, SQL, pandas, data structures and algorithms with Big-O analysis, testing, visualisation and logging. It supports Programming for AI by producing clean, structured data and item-relationship features that recommenders and association-rule models need. Future work should add timestamps and prices, Apriori or FP-Growth, and scalable storage and processing.
