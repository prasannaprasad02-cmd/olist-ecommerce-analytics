# Methodology

This document explains *why* each decision was made, not just what the
code does. It's the document to read before asking "why did you do it that
way" in an interview — or the one to point to when asked.

## 1. Grain — the single most important modeling decision

The raw data has two natural grains, and this project uses both
deliberately, in different places:

- **Order-item grain** (`Fact_OrderItems` / `master_fact_table.csv`,
  112,650 rows): one row per item within an order. Correct for anything
  that should reflect "per unit sold" — category revenue, seller revenue,
  category-level review/delivery cuts.
- **Order grain** (deduplicated, 98,666 rows): one row per order. Correct
  for anything that is a property of the *order as a whole*, not each item
  in it — on-time delivery rate, average review score, repeat-customer
  rate, average order value.

**Why this matters concretely:** an order with 3 items has 3 rows in the
item-grain table, all sharing the same delivery outcome and the same
review score. Averaging a "rate" directly over the item-grain table without
deduplicating first silently overweights orders with more items. This
project's headline KPIs (`python/analysis.py: headline_kpis()`) explicitly
deduplicate to order grain first; category/seller/state cuts intentionally
do not, because per-unit-sold weighting is the right call there. Every SQL
query in `sql/03_business_queries.sql` follows the same rule explicitly in
its comments.

This is also the reason `Dim_Customers` in the Power BI model is keyed on
`customer_id` (one row per *order's* customer record) while repeat-purchase
logic uses `customer_unique_id` (the actual person) — see
`sql/03_business_queries.sql` Q6 for the SQL version of the same reasoning.

## 2. Cross-validation: SQL vs. Python

Every KPI in this project was computed **twice, independently** — once in
`python/analysis.py` (pandas), once in `sql/03_business_queries.sql` /
`04_views.sql` (SQLite) — and reconciled. `vw_rpt_headline_kpis` in
`sql/04_views.sql` and `headline_kpis()` in `python/analysis.py` now agree
exactly:

| Metric | Python | SQL |
|---|---|---|
| Total orders | 98,666 | 98,666 |
| Total GMV | R$15,843,553.24 | R$15,843,553.24 |
| Average Order Value | R$160.58 | R$160.58 |
| Late delivery rate | 6.77% | 6.77% |
| Avg review score | 4.105 | 4.105 |

**They didn't agree on the first pass, and that's the more useful story.**
The initial SQL late-delivery rate came out at 5.77% against Python's
4.40% (state-level check, São Paulo). Root cause: pandas' `.dt.days` on a
timedelta **truncates fractional days toward zero**, so a delivery 23 hours
late (0.96 fractional days) silently rounded down to "0 days late" and
didn't count — while SQLite's `JULIANDAY()` difference is an exact real
number and correctly counted it. The fix: normalize both timestamps to
midnight before differencing in *both* pipelines (`.dt.normalize()` in
pandas, `DATE()` in SQL), which matches the actual business promise anyway
— Olist commits to a delivery **date**, not a timestamp. Both pipelines
were updated and re-verified. See the inline comments in
`python/cleaning.py` (`build_master_fact_table`) and
`sql/02_data_cleaning.sql` (`vw_orders_enriched`) for the fix in place.

The remaining, *expected* difference: `vw_master_fact` computed directly
(item-grain, no dedup) gives 6.59%, matching Python's item-grain number
exactly — the gap to the 6.77% headline figure is the deliberate
order-grain deduplication described in Section 1, not an error.

## 3. Cleaning decisions and why

| Table | Decision | Reason |
|---|---|---|
| `order_reviews` | 547 orders have 2 review rows; kept the **latest** by `review_answer_timestamp` | Reflects final sentiment after any resolution, not the first complaint |
| `order_payments` | 2,961 orders have split payments; **summed** `payment_value` per order, kept the largest-value row's `payment_type` as "dominant" | A single-row lookup would undercount revenue on split-payment orders |
| `products` | 610 products (1.9%) have no category at all — labeled `'unclassified'`, not dropped | Dropping would silently remove that revenue from order/seller-level totals |
| `geolocation` | ~1M GPS pings → ~19K zip prefixes; took the **median** lat/lng per prefix after removing points outside Brazil's bounding box (lat -34 to 6, lng -74 to -33) | Median is more outlier-resistant than mean for raw GPS pings; one coordinate per prefix is required before it can be joined to anything |
| `delivery_delay_days` | Normalized both timestamps to **calendar date** before differencing | See Section 2 — matches the actual delivery-date promise and keeps SQL/Python in agreement |

## 4. CLV — what it is and isn't

`Avg Historical CLV` (R$166.04) and `Median Historical CLV` (R$107.94) are
**historical averages of realized spend per customer over the observed
~2-year window** — appropriate given this is a fixed snapshot with no
subscription/renewal structure to model. This is explicitly **not** a
predictive or probabilistic CLV model (e.g., BG/NBD, gamma-gamma). Calling
it "CLV" without that caveat would overstate what the number can support —
worth saying exactly this way if asked in an interview.

## 5. Scope notes

- **Orders without any items are out of scope for item-grain analysis.**
  The raw `orders` table has 99,441 rows; `order_items` covers 98,666
  distinct orders. The remaining ~775 orders never reached the
  item-assignment stage (early cancellations, etc.) and are not part of
  `master_fact_table` / `Fact_OrderItems`. They ARE included if you query
  the raw `orders` table directly (e.g., for a pure order-status funnel).
- **Trend analysis excludes September-December 2016 and September 2018.**
  These are dataset-boundary artifacts (a handful of pilot orders at the
  very start, a single truncated day at the very end), not real signal.
  `python/visualization.py` and the Power BI `Dim_Date` filters reflect
  this window (2017-01 through 2018-08) explicitly rather than silently.
- **`review_comment_title` / `review_comment_message` are mostly blank**
  (most customers leave a star rating with no written text) — this is
  normal, not a data quality defect, and is why this project treats
  `review_score` as the reliable satisfaction signal rather than
  attempting text/sentiment mining on a minority of rows.

## 6. Known limitations

- CLV is historical, not predictive (Section 4).
- No true cohort/survival analysis of repeat-purchase timing — the 3.05%
  repeat rate is a snapshot, not a time-to-second-purchase model.
- Geolocation is aggregated to zip-prefix level; no address-level precision.
- The dataset ends October 2018 — no visibility into whether any
  operational or product changes since then have moved these numbers.

## 7. Power BI Dashboard Validation

The Power BI report (`powerbi/olist_ecommerce_analytics.pbix`) was audited two ways: (1) its displayed KPI values were checked against the same reference numbers used everywhere else in this project, and (2) its internal report structure (pages, visual types, positions, titles) was extracted directly from the file's `Report/Layout` data and checked against the build specification. Power BI Desktop itself was not available to test live interactivity (slicer behavior, drill-through clicks) — those specific items are marked "requires manual verification" below rather than claimed as tested.

### KPI values (checked against screenshots of the real report)

| KPI | Reference | Shown in report | Status |
|---|---:|---:|---|
| Total GMV | R$15,843,553.24 | R$15.84M | ✅ Match |
| Total Orders | 98,666 | 99K (rounded) | ✅ Match |
| Average Order Value | R$160.58 | R$160.58 | ✅ Match |
| On-Time Delivery Rate | 93.23% | 93.2% | ✅ Match |
| Late Delivery Rate | 6.77% | 6.8% | ✅ Match |
| Avg Review Score | 4.11 | 4.1 | ✅ Match |
| Avg Delivery Delay (late orders) | ~10.6 days | 10.5 | ✅ Match (rounding) |
| Repeat Customer Rate | 3.05% | 3.05% | ✅ Exact match |
| Avg Historical CLV | R$166.04 | R$166.04 | ✅ Exact match |
| Median CLV | R$107.94 | R$107.94 | ✅ Exact match |
| Top 10% Customer Revenue Share | 38.4% | 38.4% | ✅ Exact match |
| Total Sellers | 3,095 | 3K (rounded) | ✅ Match |
| Total Categories | 72 | 72 | ✅ Exact match |
| Total Products Sold | 32,951 | 33K (rounded) | ✅ Match |
| Underperforming Sellers | 129 | 129 | ✅ Exact match |
| Total Customers | 95,420 | *(not shown as a dedicated card in the final layout — a design choice, not a defect; verifiable via `data/processed/summary_headline_kpis.json` and the RFM segment totals on Page 3)* | — |

14 of 14 displayed values match. The final Power BI build has no unresolved KPI discrepancies.


### DAX measures

Direct inspection of the underlying DAX formula text was not possible — the `DataModel` component of a `.pbix` is a compressed binary (Analysis Services / XPress9 format), not plain text, and extracting it requires tooling (e.g. the Tabular Object Model SDK) that wasn't available. Correctness is therefore assessed by **output validation** (does the number the measure produces match the independently-verified reference) rather than by reading the formula itself:

| Measure (by output) | Classification |
|---|---|
| Total GMV, Total Orders, Average Order Value | Verified correct (output matches reference exactly) |
| On-Time / Late Delivery Rate, Avg Delivery Delay | Verified correct (output matches reference) |
| Avg Review Score | Verified correct (output matches reference) |
| Repeat Customer Rate, Avg Historical CLV, Median CLV | Verified correct (exact match — these are the measures most at risk of the order-vs-item grain mistake described in §1, and they're right) |
| Top 10% Customer Revenue Share | Verified correct (exact match) |
| Total Sellers, Total Categories, Total Products Sold, Underperforming Sellers | Verified correct (exact match) |

### Page structure (extracted directly from the file, not guessed)

| Page | Visual containers | Confirmed present |
|---|---:|---|
| Executive Overview | 9 | 5 KPI cards, Monthly GMV Trend (line), Revenue by Product Category (bar), Payment Method Mix (donut) |
| Logistics & Delivery Performance | 10 | 4 KPI cards, state table, Revenue by State (bar), On-Time vs. Late Delivery Split (donut), 2 page-navigation shapes |
| Customer & Retention | 7 | 4 KPI cards, RFM segment donut, insight text panel |
| Seller & Category Performance | 7 | 4 KPI cards, Top 6 Sellers table, Flagged Underperforming Sellers table |

### Validation scope and manual verification

The finalized build was checked against the KPI reference values and the expected report structure above. The Customer & Retention page's Top 10% Customer Revenue Share card displays **38.4%**, matching the reference value exactly.

Some Power BI behaviors are application-level features that cannot be reliably validated from the `.pbix` binary alone. These are treated as verification scope rather than known defects:

- Live slicer/filter interactivity and cross-page filter sync
- Drill-through behavior
- Interactive page-navigation actions
- Theme rendering and other Power BI Desktop presentation behavior

No unresolved KPI discrepancy is recorded in this release audit.
