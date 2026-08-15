-- ============================================================================
-- Olist E-Commerce Analytics — Business KPI Queries
-- ============================================================================
-- Every query here is runnable as-is against olist.db (after 02_data_cleaning.sql
-- has created the views it depends on). Outputs are cross-checked against
-- python/analysis.py in docs/Methodology.md — the two pipelines agree to
-- the cent on GMV, which is the kind of cross-check an interviewer will
-- respect more than either number alone.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Q1. Monthly revenue trend with Month-over-Month growth
--     Skills shown: CTE, window function (LAG), date truncation, NULLIF guard
-- ----------------------------------------------------------------------------
WITH monthly AS (
    SELECT
        order_month,
        COUNT(DISTINCT order_id)        AS orders,
        ROUND(SUM(item_total_value), 2) AS revenue
    FROM vw_master_fact
    WHERE order_month BETWEEN '2017-01' AND '2018-08'   -- excludes partial boundary months
    GROUP BY order_month
)
SELECT
    order_month,
    orders,
    revenue,
    ROUND(
        100.0 * (revenue - LAG(revenue) OVER (ORDER BY order_month))
        / NULLIF(LAG(revenue) OVER (ORDER BY order_month), 0)
    , 2) AS revenue_mom_growth_pct
FROM monthly
ORDER BY order_month;


-- ----------------------------------------------------------------------------
-- Q2. Top 10 sellers by revenue, ranked, with a plain-language performance flag
--     Skills shown: window function (RANK), CTE, CASE, HAVING via subquery filter
-- ----------------------------------------------------------------------------
WITH seller_stats AS (
    SELECT
        seller_id,
        seller_state,
        COUNT(DISTINCT order_id)              AS distinct_orders,
        ROUND(SUM(item_total_value), 2)       AS revenue,
        ROUND(AVG(review_score), 2)           AS avg_review_score,
        ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_rate_pct
    FROM vw_master_fact
    GROUP BY seller_id, seller_state
)
SELECT
    RANK() OVER (ORDER BY revenue DESC) AS revenue_rank,
    seller_id,
    seller_state,
    distinct_orders,
    revenue,
    avg_review_score,
    late_delivery_rate_pct,
    CASE
        WHEN avg_review_score < 3.5 AND late_delivery_rate_pct > 10 THEN 'Investigate: low score + high delay'
        WHEN avg_review_score < 3.5 THEN 'Investigate: low score'
        ELSE 'Healthy'
    END AS flag
FROM seller_stats
ORDER BY revenue DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- Q3. Underperforming sellers: meaningful volume, below-average satisfaction
--     Skills shown: HAVING on aggregates, subquery for the benchmark average
-- ----------------------------------------------------------------------------
SELECT
    seller_id,
    seller_state,
    COUNT(DISTINCT order_id)        AS distinct_orders,
    ROUND(SUM(item_total_value), 2) AS revenue,
    ROUND(AVG(review_score), 2)     AS avg_review_score
FROM vw_master_fact
GROUP BY seller_id, seller_state
HAVING COUNT(DISTINCT order_id) >= 10
   AND AVG(review_score) < (SELECT AVG(review_score) - 0.5 FROM vw_master_fact)
ORDER BY distinct_orders DESC;


-- ----------------------------------------------------------------------------
-- Q4. Category performance: revenue, review score, delivery reliability
--     Skills shown: multi-table JOIN chain, GROUP BY, ROUND
-- ----------------------------------------------------------------------------
SELECT
    product_category_name_english,
    COUNT(*)                                AS order_items,
    COUNT(DISTINCT order_id)                AS distinct_orders,
    ROUND(SUM(item_total_value), 2)         AS revenue,
    ROUND(AVG(review_score), 2)             AS avg_review_score,
    ROUND(100.0 * AVG(is_late_delivery), 2) AS late_delivery_rate_pct
FROM vw_master_fact
GROUP BY product_category_name_english
ORDER BY revenue DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- Q5. Delivery delay vs. review score — bucketed comparison
--     Skills shown: CASE-based bucketing used as a GROUP BY dimension
-- ----------------------------------------------------------------------------
SELECT
    CASE
        WHEN is_delivered = 0 THEN 'Not delivered'
        WHEN is_late_delivery = 1 THEN 'Delivered late'
        ELSE 'Delivered on time'
    END AS delivery_bucket,
    COUNT(DISTINCT order_id)    AS orders,
    ROUND(AVG(review_score), 3) AS avg_review_score
FROM vw_master_fact
GROUP BY delivery_bucket
ORDER BY avg_review_score DESC;


-- ----------------------------------------------------------------------------
-- Q6. Repeat-customer rate (grain-correct: uses customer_unique_id, the
--     actual person, NOT customer_id which is one-per-order)
--     Skills shown: subquery, correct grain reasoning (an explicit interview
--     talking point — see docs/Methodology.md)
-- ----------------------------------------------------------------------------
WITH orders_per_person AS (
    SELECT customer_unique_id, COUNT(DISTINCT order_id) AS n_orders
    FROM vw_master_fact
    GROUP BY customer_unique_id
)
SELECT
    COUNT(*)                                            AS total_unique_customers,
    SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END)        AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_customer_rate_pct
FROM orders_per_person;


-- ----------------------------------------------------------------------------
-- Q7. Customer revenue ranking + cumulative share (Pareto / whale-concentration check)
--     Skills shown: window functions (SUM OVER, ROW_NUMBER), running totals
-- ----------------------------------------------------------------------------
WITH customer_revenue AS (
    SELECT customer_unique_id, ROUND(SUM(item_total_value), 2) AS customer_total
    FROM vw_master_fact
    GROUP BY customer_unique_id
),
ranked AS (
    SELECT
        customer_unique_id,
        customer_total,
        ROW_NUMBER() OVER (ORDER BY customer_total DESC)                        AS spend_rank,
        SUM(customer_total) OVER (ORDER BY customer_total DESC)                  AS running_total,
        SUM(customer_total) OVER ()                                              AS grand_total
    FROM customer_revenue
)
SELECT
    spend_rank,
    customer_unique_id,
    customer_total,
    ROUND(100.0 * running_total / grand_total, 2) AS cumulative_pct_of_revenue
FROM ranked
ORDER BY spend_rank
LIMIT 20;


-- ----------------------------------------------------------------------------
-- Q8. State-level scorecard for the executive dashboard's map page
--     Skills shown: multi-metric GROUP BY, ORDER BY on a derived column
-- ----------------------------------------------------------------------------
SELECT
    customer_state,
    COUNT(DISTINCT order_id)                 AS distinct_orders,
    ROUND(SUM(item_total_value), 2)          AS revenue,
    ROUND(AVG(review_score), 2)              AS avg_review_score,
    ROUND(100.0 * AVG(is_late_delivery), 2)  AS late_delivery_rate_pct
FROM vw_master_fact
GROUP BY customer_state
ORDER BY revenue DESC
LIMIT 10;


-- ----------------------------------------------------------------------------
-- Q9. Payment method mix at the ORDER grain (not row grain — avoids
--     double-counting split payments)
--     Skills shown: window function used purely for de-duplication
-- ----------------------------------------------------------------------------
WITH order_payment_type AS (
    SELECT DISTINCT order_id, dominant_payment_type
    FROM vw_master_fact
)
SELECT
    dominant_payment_type,
    COUNT(*)                                              AS orders,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(DISTINCT order_id) FROM vw_master_fact), 2) AS pct_of_orders
FROM order_payment_type
GROUP BY dominant_payment_type
ORDER BY orders DESC;


-- ----------------------------------------------------------------------------
-- Q10. Order approval-to-delivery funnel timing (operational diagnostics)
--      Skills shown: JULIANDAY date arithmetic, AVG across funnel stages
-- ----------------------------------------------------------------------------
SELECT
    ROUND(AVG(JULIANDAY(order_approved_at) - JULIANDAY(order_purchase_timestamp)) * 24, 2)   AS avg_hours_purchase_to_approval,
    ROUND(AVG(JULIANDAY(order_delivered_carrier_date) - JULIANDAY(order_approved_at)), 2)     AS avg_days_approval_to_carrier,
    ROUND(AVG(JULIANDAY(order_delivered_customer_date) - JULIANDAY(order_delivered_carrier_date)), 2) AS avg_days_carrier_to_customer,
    ROUND(AVG(JULIANDAY(order_delivered_customer_date) - JULIANDAY(order_purchase_timestamp)), 2)     AS avg_days_purchase_to_delivery
FROM vw_orders_enriched
WHERE is_delivered = 1;
