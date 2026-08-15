-- ============================================================================
-- Olist E-Commerce Analytics — SQL Data Cleaning
-- ============================================================================
-- Mirrors the decisions in python/cleaning.py, expressed in SQL so the same
-- cleaning logic can run inside the warehouse rather than only in pandas.
-- Every CREATE VIEW is intentionally a VIEW, not a materialized table:
-- it always reflects the latest raw load with zero duplication of storage.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1) De-duplicated reviews: keep the LATEST review per order
--    (547 orders have 2 review rows — see docs/Methodology.md for why we
--    keep the latest rather than the first)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_reviews_clean;
CREATE VIEW vw_reviews_clean AS
SELECT *
FROM (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY review_answer_timestamp DESC
        ) AS rn
    FROM order_reviews r
) ranked
WHERE rn = 1;

-- ----------------------------------------------------------------------------
-- 2) Order-level payment totals (2,961 orders have split payments across
--    multiple rows — SUM is required, not a single row lookup)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_order_payment_totals;
CREATE VIEW vw_order_payment_totals AS
SELECT
    order_id,
    SUM(payment_value)            AS order_total_payment_value,
    COUNT(*)                       AS payment_row_count,
    MAX(payment_installments)       AS max_installments
FROM order_payments
GROUP BY order_id;

-- Dominant payment type per order = the payment row with the largest value
-- (a CTE + window function, not a second GROUP BY, since "type" isn't summable)
DROP VIEW IF EXISTS vw_order_dominant_payment_type;
CREATE VIEW vw_order_dominant_payment_type AS
WITH ranked_payments AS (
    SELECT
        order_id,
        payment_type,
        payment_value,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY payment_value DESC) AS rn
    FROM order_payments
)
SELECT order_id, payment_type AS dominant_payment_type
FROM ranked_payments
WHERE rn = 1;

-- ----------------------------------------------------------------------------
-- 3) Products: unclassified category label instead of NULL
--    (610 products / 1.9% have no category at all — labeling instead of
--    dropping keeps their revenue visible at the order/seller grain)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_products_clean;
CREATE VIEW vw_products_clean AS
SELECT
    p.product_id,
    COALESCE(p.product_category_name, 'unclassified')          AS product_category_name,
    COALESCE(t.product_category_name_english, 'unclassified')  AS product_category_name_english,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm
FROM products p
LEFT JOIN product_category_name_translation t
    ON p.product_category_name = t.product_category_name;

-- ----------------------------------------------------------------------------
-- 4) Geolocation aggregated to ONE row per zip prefix
--    (~1M raw pings -> ~19K distinct prefixes; AVG is a reasonable proxy for
--    "the point on the map to plot" at prefix grain)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_geolocation_clean;
CREATE VIEW vw_geolocation_clean AS
SELECT
    geolocation_zip_code_prefix                              AS zip_code_prefix,
    AVG(geolocation_lat)                                      AS lat,
    AVG(geolocation_lng)                                      AS lng
FROM geolocation
WHERE geolocation_lat BETWEEN -34 AND 6      -- drop pings outside Brazil's bounding box
  AND geolocation_lng BETWEEN -74 AND -33
GROUP BY geolocation_zip_code_prefix;

-- ----------------------------------------------------------------------------
-- 5) Orders with engineered delivery-performance fields
--    (the single most-reused view in business_queries.sql)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_orders_enriched;
CREATE VIEW vw_orders_enriched AS
SELECT
    o.*,
    CASE WHEN o.order_status = 'delivered' THEN 1 ELSE 0 END AS is_delivered,
    JULIANDAY(DATE(o.order_delivered_customer_date)) - JULIANDAY(DATE(o.order_estimated_delivery_date)) AS delivery_delay_days,
    CASE
        WHEN o.order_status != 'delivered' THEN NULL
        WHEN JULIANDAY(DATE(o.order_delivered_customer_date)) - JULIANDAY(DATE(o.order_estimated_delivery_date)) > 0 THEN 1
        ELSE 0
    END AS is_late_delivery,
    STRFTIME('%Y-%m', o.order_purchase_timestamp) AS order_month
FROM orders o;
-- Note (SQLite divergence #2): JULIANDAY()/STRFTIME() are SQLite date
-- functions. The equivalent in Postgres is plain date subtraction
-- (delivered_date - estimated_date) and TO_CHAR(date, 'YYYY-MM').

-- ----------------------------------------------------------------------------
-- 6) One row per order-item, fully joined — the same grain and join chain
--    as python/cleaning.py's master_fact_table, expressed in SQL.
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS vw_master_fact;
CREATE VIEW vw_master_fact AS
SELECT
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    oi.seller_id,
    oi.price,
    oi.freight_value,
    (oi.price + oi.freight_value)                    AS item_total_value,
    oe.customer_id,
    oe.order_status,
    oe.order_purchase_timestamp,
    oe.order_month,
    oe.is_delivered,
    oe.delivery_delay_days,
    oe.is_late_delivery,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    pc.product_category_name_english,
    s.seller_state,
    pay.order_total_payment_value,
    dpt.dominant_payment_type,
    rv.review_score
FROM order_items oi
LEFT JOIN vw_orders_enriched oe            ON oi.order_id = oe.order_id
LEFT JOIN customers c                      ON oe.customer_id = c.customer_id
LEFT JOIN vw_products_clean pc             ON oi.product_id = pc.product_id
LEFT JOIN sellers s                        ON oi.seller_id = s.seller_id
LEFT JOIN vw_order_payment_totals pay      ON oi.order_id = pay.order_id
LEFT JOIN vw_order_dominant_payment_type dpt ON oi.order_id = dpt.order_id
LEFT JOIN vw_reviews_clean rv              ON oi.order_id = rv.order_id;
