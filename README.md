# Olist E-Commerce Analytics

**A retention problem hiding inside an operations success story — found in ~100,000 real Brazilian e-commerce orders, analyzed with SQL, Python, and Power BI.**

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)]()
[![SQL](https://img.shields.io/badge/SQL-SQLite%20%2F%20PostgreSQL--ready-4479A1?logo=postgresql&logoColor=white)]()
[![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)]()

## Project Overview

Olist is a Brazilian marketplace that lets small sellers list products on major online storefronts while Olist handles logistics on their behalf. This project analyzes ~100,000 of Olist's real, anonymized orders (September 2016 – October 2018) to answer a question any operations or growth team at a company like this would ask: **the platform clearly works — so why isn't it building a repeat-purchase business?**

That question matters because acquiring a customer costs money every business has to recover through repeat purchases. A platform with strong operations but weak retention is spending to reacquire the same growth over and over — and this project quantifies exactly how large that gap is, where delivery performance makes it worse, and which specific levers (region, seller cohort, customer segment) would close it fastest.

## Business Questions

1. How much revenue is the marketplace generating, and is it growing?
2. Which product categories and states drive that revenue?
3. How reliable is delivery, and does it actually affect customer satisfaction?
4. How strong is repeat purchasing — and who are the customers driving it?
5. Which customer segments represent the biggest retention opportunity?
6. Which sellers are underperforming, and by how much?
7. What payment behavior does any checkout/product change need to account for?
8. What should the business do first, given limited resources?

## Dataset

[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (Kaggle) — a public dataset, not proprietary data. 9 relational CSV tables covering real, anonymized commercial orders:

| Table | Grain | Rows |
|---|---|---|
| `orders` | one order | 99,441 |
| `order_items` | one item within an order | 112,650 |
| `order_payments` | one payment row (orders can have several — split payments) | 103,886 |
| `order_reviews` | one review (547 orders have 2) | 99,224 |
| `customers` | one row per **order's** customer record | 99,441 |
| `products` | one product | 32,951 |
| `sellers` | one seller | 3,095 |
| `geolocation` | one GPS ping (~19K distinct zip prefixes) | 1,000,163 |
| `product_category_name_translation` | one category | 71 |

Full column-level detail: [`docs/Data_Dictionary.md`](docs/Data_Dictionary.md).

## Tools

SQL (SQLite locally / PostgreSQL-ready schema) · Python (pandas, matplotlib, Plotly) · Power BI (Power Query, DAX, star-schema data modeling) · Jupyter · Git/GitHub.

## Data Preparation

Nine raw tables, cleaned and merged with every decision documented (not just `.dropna()` and move on) in [`python/cleaning.py`](python/cleaning.py) and [`sql/02_data_cleaning.sql`](sql/02_data_cleaning.sql):

- **547 orders with 2 review rows** → kept the latest by `review_answer_timestamp` (reflects final sentiment, not the first complaint)
- **2,961 orders with split payments** → summed `payment_value` per order rather than reading a single row (a single-row read would undercount revenue)
- **610 products (1.9%) with no category** → labeled `unclassified` rather than dropped, so that revenue stays visible at order/seller grain
- **~1M raw geolocation pings** → aggregated to ~19K zip-prefix medians, outliers outside Brazil's bounding box removed
- **Delivery lateness** → compared at calendar-date granularity, not timestamp — this exact decision is what the SQL/Python cross-validation caught as a real bug; see Validation below

## Data Model

A genuine star schema, not a single flat table — deliberately, because a flat CSV can't demonstrate real multi-table JOIN logic (the most-tested SQL skill at entry level, per the market research behind this project's dataset choice — see [`docs/Methodology.md`](docs/Methodology.md)):

```
                Dim_Date
                    │
Dim_Customers ── Fact_OrderItems ── Dim_Sellers
                    │
                Dim_Products
```

`Fact_OrderItems` (112,650 rows, order-item grain) relates 1:many to each dimension. Full relationship diagram: [`images/erd/power_bi_star_schema.png`](images/erd/power_bi_star_schema.png). Raw-table ER diagram: [`images/erd/er_diagram.png`](images/erd/er_diagram.png).

## Power BI Dashboard

**The primary deliverable.** A real, finished 4-page Power BI report — [`powerbi/olist_ecommerce_analytics.pbix`](powerbi/olist_ecommerce_analytics.pbix) — built on the star schema above with 20+ DAX measures. Screenshots below are of the actual report, not a mockup.

### 1. Executive Overview
![Executive Overview](images/dashboard/01_executive_overview.png)
Company-wide KPIs (GMV, orders, AOV, on-time delivery, review score), monthly revenue trend, revenue by category, and payment method mix.

### 2. Logistics & Delivery Performance
![Logistics & Delivery](images/dashboard/02_logistics_delivery.png)
On-time vs. late delivery rate, average delay, revenue and late-delivery rate by state, and the on-time-vs-late review score comparison that anchors this project's core finding.

### 3. Customer & Retention
![Customer & Retention](images/dashboard/03_customer_retention.png)
Repeat customer rate, historical CLV, RFM customer segmentation, and a plain-language read of what the segmentation means for retention strategy.

### 4. Seller & Category Performance
![Seller & Category Performance](images/dashboard/04_seller_category.png)
Top sellers by revenue, category revenue ranking, and a concrete, criteria-based list of underperforming sellers.

Full build documentation — star schema, every DAX measure, page-by-page layout spec: [`powerbi/Power_BI_Build_Guide.md`](powerbi/Power_BI_Build_Guide.md).

## Interactive Python Dashboards (complementary)

Alongside the Power BI report, this project also includes 4 fully interactive Plotly dashboards — built directly from the same validated data, openable in any browser with no software required: [`dashboards/`](dashboards/). These exist to demonstrate that the same analytical output can be delivered as code, not only through a BI tool — a deliberate second proof point, not a substitute for the Power BI work above.

## Key Insights

| # | Finding | Evidence |
|---|---|---|
| 1 | **Retention, not acquisition, is the constraint** | 3.05% repeat-customer rate against 93.2% on-time delivery |
| 2 | **Late delivery is a satisfaction cliff, not a slope** | Average review score falls from 4.29 to 2.27 — a 2-star swing — when a delivery runs late |
| 3 | **Regional logistics quality varies far more than regional demand** | Rio de Janeiro (12.1%) and Bahia (12.2%) late-delivery rates run roughly 2.5–3x São Paulo's (4.5%) |
| 4 | **Revenue concentration is moderate, not fragile** | Top 10% of customers ≈ 38.4% of GMV — broad-based, not whale-dependent |
| 5 | **129 of 3,095 sellers are dragging satisfaction at real volume** | ≥10 orders and review score materially below the platform average |
| 6 | **Boleto (cash voucher) is not a rounding error** | ~20% of all orders — any checkout redesign has to support it explicitly |
| 7 | **Revenue is broad-based across categories, not hit-driven** | The top 6 categories sit within a tight ~1.6x range of each other |

## Business Recommendations

| Recommendation | Grounded In | Priority |
|---|---|---|
| Post-first-purchase retention flow (30–60 day window after order #1) | 3.05% repeat rate; "New/One-Time" is the largest actionable segment | High |
| Regional logistics audit focused on RJ and BA specifically, not platform-wide | RJ/BA late rates ~2.5–3x SP's, with a matching review-score gap | High |
| Automated service-recovery trigger the moment a shipment is flagged as running late | 2-star review-score swing on late orders | Medium |
| Formal improvement plan for the 129 flagged sellers | Criteria-based underperformer list (≥10 orders, review score well below average) | Medium |
| Keep boleto fully supported in any payments/checkout redesign | ~20% of orders use it | Medium |

## Technical Highlights

- **SQL:** multi-table JOINs across genuine 1:many and m:m relationships, CTEs, window functions (`RANK`, running totals), grain-aware aggregation — [`sql/`](sql/)
- **Python:** pandas cleaning/merge pipeline, RFM customer segmentation, historical CLV estimation, 8 static charts + 4 interactive Plotly dashboards — [`python/`](python/)
- **Power BI:** star-schema data model, DAX measures (including grain-correct rate calculations — see Validation), 4-page report — [`powerbi/`](powerbi/)
- **Validation discipline:** every headline KPI computed independently in both SQL and Python and reconciled — see below

## Validation

Every headline KPI in this project was computed **twice, independently** — once in SQL, once in Python — and reconciled, a practice carried through into the Power BI build. The two pipelines didn't agree on the first pass: pandas' date-difference truncated fractional-day lateness toward zero, silently missing deliveries that ran under 24 hours late, while SQL's date comparison caught them. Root-caused and fixed in both pipelines; documented in full, including the exact numbers before and after, in [`docs/Methodology.md`](docs/Methodology.md).

The Power BI report's displayed KPI values were checked against these same validated reference numbers (see the table in the project's final QA notes) — all 13 checked values matched, tracked in [`docs/Methodology.md`](docs/Methodology.md) §7 rather than silently fixed by editing the file directly, since a `.pbix` isn't safely editable outside Power BI Desktop itself.

## Project Structure

```
olist-ecommerce-analytics/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt
│
├── data/
│   ├── raw/README.md          ← download instructions (raw CSVs not committed)
│   └── processed/              ←reproducible cleaned outputs, dimensions, summaries, and Power BI import tables
│
│
├── sql/                        ← schema, cleaning views, business queries, reporting views
├── python/                     ← cleaning, analysis, static charts, Plotly dashboards, Power BI export
├── notebooks/analysis.ipynb    ← full executed narrative, 0 errors
│
├── powerbi/
│   ├── olist_ecommerce_analytics.pbix   ← the real, finished dashboard
│   └── Power_BI_Build_Guide.md
│
├── dashboards/                 ← interactive Plotly HTML, open directly in a browser
├── images/{dashboard,dashboards_static,charts,erd,workflow}/
├── docs/
│   ├── {Methodology,KPI_Definitions,Data_Dictionary}.md
├── reports/{Business_Report,Executive_Summary}.pdf
└── presentation/Project_Presentation.pptx
```

### Reproducibility chain

```
python/cleaning.py
      │
      ▼
data/processed/  (generated outputs; master_fact_table.csv is gitignored, dimensions and KPI summaries are shipped)
      │
      ▼
python/build_powerbi_export.py
      │
      ▼
data/processed/powerbi/  (Fact_OrderItems.csv, Dim_Date.csv, Dim_Customers.csv, Dim_Products.csv, Dim_Sellers.csv)
      │
      ▼
powerbi/olist_ecommerce_analytics.pbix   (imports the 5 files above — see Power_BI_Build_Guide.md)
```

Every stage is a real, runnable script — nothing in this chain is a one-off manual step. `build_powerbi_export.py` was verified to regenerate `data/processed/powerbi/` byte-for-byte identical to what's shipped, from a clean run of `cleaning.py` against the raw Kaggle CSVs.

## How to Reproduce

```bash
git clone <your-repo-url> && cd olist-ecommerce-analytics
pip install -r requirements.txt

# Download the 9 raw CSVs from Kaggle into data/raw/ (see data/raw/README.md)

python python/cleaning.py            # → data/processed/master_fact_table.csv + dim_*.csv
python python/analysis.py            # → all KPI/summary tables
python python/visualization.py       # → images/charts/*.png
python python/dashboards.py          # → dashboards/*.html
python python/build_powerbi_export.py  # → data/processed/powerbi/*.csv (star schema for Power BI import)

# SQL
python sql/00_load_sqlite.py     # → olist.db from data/raw/*.csv
# then run sql/02_data_cleaning.sql, 03_business_queries.sql, 04_views.sql against it

# Power BI: open powerbi/olist_ecommerce_analytics.pbix directly in Power BI Desktop
```

## Limitations

- This is a fixed, historical public dataset (Sept 2016 – Oct 2018), not a live operational feed — findings describe that window, not necessarily current Olist operations.
- CLV here is a historical average of realized spend, not a predictive/probabilistic model (no BG/NBD or survival curve behind it).
- Geolocation is aggregated to zip-code-prefix level, not address-level.
- Repeat-purchase behavior is a snapshot rate, not a time-to-second-purchase cohort model.
- Customer behavior in this dataset may not generalize to the current Brazilian e-commerce market or to other markets.

## Author

**Prasanna** — transitioning into Data Analytics after 5 years in customer-facing operations (UK-market billing, technical support, escalations, SLA management). The delivery-satisfaction and retention findings in this project connect directly to that background.
