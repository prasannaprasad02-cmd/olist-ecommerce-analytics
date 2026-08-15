# KPI Definitions

Every metric used anywhere in this project — notebook, reports, dashboard,
SQL — traces back to exactly one definition below. If a number in one
artifact doesn't match this table, that's a bug; see
[`Methodology.md`](Methodology.md) Section 2 for how that's checked.

| KPI | Definition | Grain | Source of truth |
|---|---|---|---|
| **GMV (Gross Merchandise Value)** | `SUM(price + freight_value)` across all order items | Item | `analysis.py: headline_kpis()['total_gmv_brl']` |
| **Average Order Value (AOV)** | Mean of `SUM(item_total_value)` grouped by `order_id` | Order (deduplicated) | `analysis.py: headline_kpis()` |
| **Total Orders** | `COUNT(DISTINCT order_id)` | Order | `analysis.py`, `sql/04_views.sql` |
| **On-Time Delivery Rate** | Among *delivered* orders only: share where `delivery_delay_days <= 0` (delivered on or before the estimated date, compared at calendar-date granularity) | Order (deduplicated) | `analysis.py: headline_kpis()` |
| **Late Delivery Rate** | `1 - On-Time Delivery Rate` | Order (deduplicated) | same |
| **Delivery Delay (days)** | `DATE(order_delivered_customer_date) - DATE(order_estimated_delivery_date)`. Negative = delivered early. Only defined for delivered orders. | Order | `cleaning.py: build_master_fact_table()` |
| **Avg Review Score** | Mean of `review_score` (1-5), one score per order (547 orders with 2 review rows resolved to the latest by `review_answer_timestamp` — see Methodology §3) | Order (deduplicated) | `analysis.py` |
| **% Negative / Positive Reviews** | Share of *reviewed* orders scoring 1-2 ("negative") or 4-5 ("positive") | Order (deduplicated) | `analysis.py: headline_kpis()` |
| **Repeat Customer Rate** | Share of unique `customer_unique_id` values with `COUNT(DISTINCT order_id) > 1` | Person (`customer_unique_id`, **not** `customer_id`) | `analysis.py: rfm_segmentation()`, SQL Q6 |
| **Historical CLV (avg / median)** | Avg/median of `SUM(item_total_value)` grouped by `customer_unique_id`, over the full observed window. **Historical, not predictive** — see Methodology §4. | Person | `analysis.py: clv_estimate()` |
| **Top 10% Customer Revenue Share** | Share of total revenue earned by the top 10% of customers ranked by individual total spend | Person | `analysis.py: clv_estimate()` |
| **RFM Segment** | Recency/Frequency/Monetary quintile scores (1-5 each) combined into 5 named segments (Loyal/Repeat, High-Value, Standard, New/One-Time, At-Risk/Lapsed) — exact thresholds in `analysis.py: rfm_segmentation()` | Person | `analysis.py` |
| **Seller Underperformer Flag** | `distinct_orders >= 10 AND avg_review_score < (platform_avg_review_score - 0.5)` | Seller | `analysis.py: seller_scorecard()`, SQL Q3 |
| **Category / State / Seller Revenue, Review, Late-Rate cuts** | Same formulas as above, grouped by category / state / seller — computed at **item grain (no dedup)**, a deliberate choice distinct from the headline (order-grain) figures. See Methodology §1. | Item | `analysis.py: category_performance()`, `state_performance()` |
| **MoM Growth %** | `(This month's revenue - Last month's revenue) / Last month's revenue`, computed on order-purchase-date months, Jan 2017 - Aug 2018 window only (boundary months excluded — Methodology §5) | Month | `analysis.py: monthly_trend()` |
| **Payment Mix** | Share of orders by *dominant* payment type (the payment row with the largest `payment_value` on orders with split payments) | Order (deduplicated) | `analysis.py: payment_mix()` |

## A note on "why deduplicate to order grain at all"

Delivery status and review score are properties of the **order**, not of
each item inside it — an order with 3 items was delivered on one date, not
three. Averaging directly over the item-level table without collapsing to
one row per order first would let multi-item orders count 3x in a rate
that should only count them once. This project's headline KPIs always
deduplicate first; per-item cuts (category, seller) do not, deliberately,
because "per unit sold" is the right lens there. Full detail:
[`Methodology.md`](Methodology.md) Section 1.
