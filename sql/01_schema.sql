-- ============================================================================
-- Olist E-Commerce Analytics — Database Schema
-- ============================================================================
-- Target dialect: PostgreSQL (production-representative DDL).
-- A SQLite copy of this same schema (olist.db) is used locally in this
-- project so every query in this /sql folder is actually executable —
-- see docs/Methodology.md for the one or two syntax notes where SQLite
-- and Postgres diverge (both are called out inline below).
--
-- Grain of each table and how they relate (this is the join map used
-- throughout business_queries.sql):
--
--   customers  (1) ---- (many) orders  (1) ---- (many) order_items ---- (many) products
--                                |                                  \
--                                |                                   ---- (many) --- sellers
--                                |---- (many) order_payments   (split payments = many rows/order)
--                                |---- (0 or many) order_reviews (occasional duplicate rows/order)
--   sellers/customers zip_code_prefix ---- (many) geolocation (many pings per prefix — needs aggregation)
-- ============================================================================

CREATE TABLE customers (
    customer_id               VARCHAR(32)  PRIMARY KEY,        -- one row per ORDER (not per person)
    customer_unique_id        VARCHAR(32)  NOT NULL,           -- the actual person — use THIS for repeat-customer logic
    customer_zip_code_prefix  INTEGER      NOT NULL,
    customer_city             VARCHAR(100),
    customer_state             CHAR(2)
);
CREATE INDEX idx_customers_unique_id ON customers(customer_unique_id);

CREATE TABLE sellers (
    seller_id               VARCHAR(32) PRIMARY KEY,
    seller_zip_code_prefix  INTEGER     NOT NULL,
    seller_city              VARCHAR(100),
    seller_state              CHAR(2)
);

CREATE TABLE product_category_name_translation (
    product_category_name          VARCHAR(100) PRIMARY KEY,
    product_category_name_english  VARCHAR(100) NOT NULL
);

CREATE TABLE products (
    product_id                     VARCHAR(32) PRIMARY KEY,
    product_category_name          VARCHAR(100) REFERENCES product_category_name_translation(product_category_name),
    product_name_lenght            INTEGER,
    product_description_lenght     INTEGER,
    product_photos_qty             INTEGER,
    product_weight_g               INTEGER,
    product_length_cm              INTEGER,
    product_height_cm              INTEGER,
    product_width_cm               INTEGER
);

CREATE TABLE orders (
    order_id                        VARCHAR(32) PRIMARY KEY,
    customer_id                     VARCHAR(32) NOT NULL REFERENCES customers(customer_id),
    order_status                    VARCHAR(20) NOT NULL,     -- delivered / shipped / canceled / unavailable / invoiced / processing / created / approved
    order_purchase_timestamp        TIMESTAMP   NOT NULL,
    order_approved_at               TIMESTAMP,                -- NULL ~= never paid / canceled before approval
    order_delivered_carrier_date    TIMESTAMP,
    order_delivered_customer_date   TIMESTAMP,                 -- NULL for any order not yet delivered
    order_estimated_delivery_date   TIMESTAMP   NOT NULL
);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_purchase_ts ON orders(order_purchase_timestamp);
CREATE INDEX idx_orders_status ON orders(order_status);

CREATE TABLE order_items (
    order_id             VARCHAR(32) NOT NULL REFERENCES orders(order_id),
    order_item_id         INTEGER     NOT NULL,                -- 1..n within an order (multi-item orders)
    product_id            VARCHAR(32) NOT NULL REFERENCES products(product_id),
    seller_id             VARCHAR(32) NOT NULL REFERENCES sellers(seller_id),
    shipping_limit_date    TIMESTAMP,
    price                  NUMERIC(10,2) NOT NULL,
    freight_value          NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);
CREATE INDEX idx_items_product ON order_items(product_id);
CREATE INDEX idx_items_seller ON order_items(seller_id);

CREATE TABLE order_payments (
    order_id               VARCHAR(32) NOT NULL REFERENCES orders(order_id),
    payment_sequential      INTEGER     NOT NULL,               -- 1..n for split payments on one order
    payment_type            VARCHAR(20),
    payment_installments     INTEGER,
    payment_value            NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE order_reviews (
    review_id                 VARCHAR(32) NOT NULL,             -- NOT unique alone: ~547 orders have 2 review rows
    order_id                   VARCHAR(32) NOT NULL REFERENCES orders(order_id),
    review_score                 SMALLINT NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title          VARCHAR(100),
    review_comment_message         TEXT,
    review_creation_date             TIMESTAMP NOT NULL,
    review_answer_timestamp           TIMESTAMP NOT NULL,
    PRIMARY KEY (review_id, order_id)
);

CREATE TABLE geolocation (
    geolocation_zip_code_prefix   INTEGER NOT NULL,             -- ~1M pings, only ~19K distinct prefixes -> aggregate before joining
    geolocation_lat                NUMERIC(10,6),
    geolocation_lng                NUMERIC(10,6),
    geolocation_city                 VARCHAR(100),
    geolocation_state                 CHAR(2)
);
CREATE INDEX idx_geo_zip ON geolocation(geolocation_zip_code_prefix);

-- Note (SQLite divergence #1): SQLite does not enforce VARCHAR length or
-- CHECK constraints as strictly as Postgres, and this project's local
-- olist.db was loaded directly from the raw CSVs via pandas.to_sql()
-- (see python/build_database.py), which infers its own column types.
-- The CREATE TABLE statements above are the intended production schema.
