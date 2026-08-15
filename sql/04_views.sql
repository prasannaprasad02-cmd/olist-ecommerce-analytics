-- ============================================================================
-- Olist E-Commerce Analytics — Reporting Views
-- ============================================================================
-- These views are what Power BI (or any BI tool) should connect to directly —
-- pre-aggregated, dashboard-shaped, and fast, instead of pointing a dashboard
-- at raw tables and recomputing joins on every page load.
-- Depends on: 02_data_cleaning.sql having been run first.
-- ============================================================================

DROP VIEW IF EXISTS vw_rpt_monthly_kpis;
CREATE VIEW vw_rpt_monthly_kpis AS
SELECT
    order_month,
    COUNT(DISTINCT order_id)         AS orders,
    ROUND(SUM(item_total_value), 2)  AS revenue,
    ROUND(AVG(review_score), 2)      AS avg_review_score
FROM vw_master_fact
WHERE order_month BETWEEN '2017-01' AND '2018-08'
GROUP BY order_month;

DROP VIEW IF EXISTS vw_rpt_category_performance;
CREATE VIEW vw_rpt_category_performance AS
SELECT
    product_category_name_english                                    AS category,
    COUNT(DISTINCT order_id)                                          AS orders,
    ROUND(SUM(item_total_value), 2)                                   AS revenue,
    ROUND(AVG(review_score), 2)                                       AS avg_review_score,
    ROUND(100.0 * AVG(is_late_delivery), 2)                           AS late_delivery_rate_pct
FROM vw_master_fact
GROUP BY product_category_name_english;

DROP VIEW IF EXISTS vw_rpt_state_performance;
CREATE VIEW vw_rpt_state_performance AS
SELECT
    customer_state                                                    AS state,
    COUNT(DISTINCT order_id)                                          AS orders,
    ROUND(SUM(item_total_value), 2)                                   AS revenue,
    ROUND(AVG(review_score), 2)                                       AS avg_review_score,
    ROUND(100.0 * AVG(is_late_delivery), 2)                           AS late_delivery_rate_pct
FROM vw_master_fact
GROUP BY customer_state;

DROP VIEW IF EXISTS vw_rpt_seller_scorecard;
CREATE VIEW vw_rpt_seller_scorecard AS
SELECT
    seller_id,
    seller_state,
    COUNT(DISTINCT order_id)                                          AS orders,
    ROUND(SUM(item_total_value), 2)                                   AS revenue,
    ROUND(AVG(review_score), 2)                                       AS avg_review_score,
    ROUND(100.0 * AVG(is_late_delivery), 2)                           AS late_delivery_rate_pct,
    CASE
        WHEN COUNT(DISTINCT order_id) >= 10
         AND AVG(review_score) < (SELECT AVG(review_score) - 0.5 FROM vw_master_fact)
        THEN 1 ELSE 0
    END AS flag_underperformer
FROM vw_master_fact
GROUP BY seller_id, seller_state;

DROP VIEW IF EXISTS vw_rpt_delivery_vs_satisfaction;
CREATE VIEW vw_rpt_delivery_vs_satisfaction AS
SELECT
    CASE
        WHEN is_delivered = 0 THEN 'Not Delivered'
        WHEN is_late_delivery = 1 THEN 'Delivered Late'
        ELSE 'Delivered On Time'
    END                              AS delivery_status,
    COUNT(DISTINCT order_id)         AS orders,
    ROUND(AVG(review_score), 3)      AS avg_review_score
FROM vw_master_fact
GROUP BY delivery_status;

DROP VIEW IF EXISTS vw_rpt_headline_kpis;
CREATE VIEW vw_rpt_headline_kpis AS
SELECT
    (SELECT COUNT(DISTINCT order_id) FROM vw_master_fact)                                    AS total_orders,
    (SELECT ROUND(SUM(item_total_value), 2) FROM vw_master_fact)                              AS total_gmv,
    (SELECT ROUND(AVG(order_total), 2) FROM (
        SELECT order_id, SUM(item_total_value) AS order_total FROM vw_master_fact GROUP BY order_id
    ))                                                                                         AS avg_order_value,
    (SELECT ROUND(100.0 * AVG(is_late_delivery), 2) FROM (
        SELECT DISTINCT order_id, is_late_delivery FROM vw_master_fact
    ))                                                                                         AS late_delivery_rate_pct_order_grain,
    (SELECT ROUND(AVG(review_score), 3) FROM (
        SELECT DISTINCT order_id, review_score FROM vw_master_fact
    ))                                                                                         AS avg_review_score;

-- Usage from Power BI: Get Data -> ODBC/Database -> point at any vw_rpt_* view.
-- Each view is already at the exact grain its dashboard page needs, so no
-- additional Power Query merges are required for the core pages.
