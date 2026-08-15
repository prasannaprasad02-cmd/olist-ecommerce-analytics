# Data Dictionary

## Part 1 — Raw Source Tables (as downloaded from Kaggle)

### `customers` (99,441 rows)
| Column | Type | Description |
|---|---|---|
| `customer_id` | string (PK) | One row per **order's** customer record — not one per person |
| `customer_unique_id` | string | The actual person. Repeats across rows for repeat buyers — use this for any customer-level analysis |
| `customer_zip_code_prefix` | int | First 5 digits of the customer's zip code |
| `customer_city` | string | |
| `customer_state` | string (2-letter) | Brazilian state code (e.g. `SP`, `RJ`) |

### `orders` (99,441 rows)
| Column | Type | Description |
|---|---|---|
| `order_id` | string (PK) | |
| `customer_id` | string (FK → customers) | |
| `order_status` | string | `delivered`, `shipped`, `canceled`, `unavailable`, `invoiced`, `processing`, `created`, `approved` |
| `order_purchase_timestamp` | datetime | |
| `order_approved_at` | datetime, nullable | Null ≈ never paid / canceled pre-approval |
| `order_delivered_carrier_date` | datetime, nullable | Handed to the logistics carrier |
| `order_delivered_customer_date` | datetime, nullable | Null for any order not yet delivered |
| `order_estimated_delivery_date` | datetime | The delivery-date promise shown to the customer at purchase |

### `order_items` (112,650 rows)
| Column | Type | Description |
|---|---|---|
| `order_id` | string (PK part, FK → orders) | |
| `order_item_id` | int (PK part) | 1..n within an order — multi-item orders have multiple rows |
| `product_id` | string (FK → products) | |
| `seller_id` | string (FK → sellers) | |
| `shipping_limit_date` | datetime | Seller's ship-by deadline |
| `price` | float | Item price, BRL |
| `freight_value` | float | Shipping cost for this item, BRL |

### `order_payments` (103,886 rows)
| Column | Type | Description |
|---|---|---|
| `order_id` | string (FK → orders) | |
| `payment_sequential` | int | 1..n — orders can have multiple payment rows (split payments) |
| `payment_type` | string | `credit_card`, `boleto`, `voucher`, `debit_card`, `not_defined` |
| `payment_installments` | int | Number of installments (common in Brazilian credit) |
| `payment_value` | float | BRL — **sum across rows** for the true order total |

### `order_reviews` (99,224 rows)
| Column | Type | Description |
|---|---|---|
| `review_id` | string | Not a unique key alone — 547 orders have 2 rows |
| `order_id` | string (FK → orders) | |
| `review_score` | int (1-5) | The reliable satisfaction signal |
| `review_comment_title` | string, mostly null | |
| `review_comment_message` | string, mostly null | Most customers leave a score with no text |
| `review_creation_date` | datetime | |
| `review_answer_timestamp` | datetime | Used to pick the "latest" review when an order has 2 |

### `products` (32,951 rows)
| Column | Type | Description |
|---|---|---|
| `product_id` | string (PK) | |
| `product_category_name` | string, nullable | Portuguese category name — 610 products (1.9%) are null |
| `product_name_lenght` | float | Character count of the product name (sic — original Kaggle spelling) |
| `product_description_lenght` | float | |
| `product_photos_qty` | float | |
| `product_weight_g`, `_length_cm`, `_height_cm`, `_width_cm` | float | Physical dimensions |

### `sellers` (3,095 rows)
| Column | Type | Description |
|---|---|---|
| `seller_id` | string (PK) | |
| `seller_zip_code_prefix` | int | |
| `seller_city`, `seller_state` | string | |

### `geolocation` (1,000,163 rows)
| Column | Type | Description |
|---|---|---|
| `geolocation_zip_code_prefix` | int | ~19,015 distinct values across ~1M rows — many GPS pings per prefix, must be aggregated before joining |
| `geolocation_lat`, `geolocation_lng` | float | |
| `geolocation_city`, `geolocation_state` | string | |

### `product_category_name_translation` (71 rows)
| Column | Type | Description |
|---|---|---|
| `product_category_name` | string (PK) | Portuguese |
| `product_category_name_english` | string | English — what every report/dashboard in this project displays |

---

## Part 2 — `data/processed/master_fact_table.csv` (112,650 rows × 53 columns)

The full denormalized analysis table (order-item grain). Selected engineered columns not present in any raw table:

| Column | Description |
|---|---|
| `item_total_value` | `price + freight_value` |
| `is_delivered` | Boolean, `order_status == 'delivered'` |
| `delivery_delay_days` | `DATE(delivered) - DATE(estimated)`, negative = early. Null if not delivered |
| `is_late_delivery` | Null if not delivered; else `delivery_delay_days > 0` |
| `approval_time_hours` | Purchase → payment approval |
| `shipping_time_days` | Approval → handed to carrier |
| `carrier_to_customer_days` | Carrier → customer |
| `order_month` | `YYYY-MM` string, purchase date |
| `order_weekday` | Day name, purchase date |
| `order_total_payment_value` | Summed across all payment rows for the order |
| `dominant_payment_type` | Payment type of the largest single payment row on the order |
| `is_negative_review` / `is_positive_review` | `review_score` in {1,2} / {4,5} |
| `customer_lat/lng`, `seller_lat/lng` | Joined from the aggregated geolocation table |

Full column list and cleaning logic: [`python/cleaning.py`](../python/cleaning.py).

---

## Part 3 — Power BI Star Schema (`data/processed/powerbi/`)

See [`powerbi/Power_BI_Build_Guide.md`](../powerbi/Power_BI_Build_Guide.md) Section 1 for the full relationship diagram. Table grains:

| Table | Grain | Rows |
|---|---|---|
| `Fact_OrderItems` | order item | 112,650 |
| `Dim_Date` | calendar day | 730 |
| `Dim_Customers` | order's customer record (see note below) | 99,441 |
| `Dim_Products` | product | 32,951 |
| `Dim_Sellers` | seller | 3,095 |

> `Dim_Customers[customer_id]` is one row per **order**; `customer_unique_id`
> inside it is the actual person and is what repeat-purchase / retention
> logic groups on. See [`Methodology.md`](Methodology.md) Section 1.

---

## Part 4 — Summary / Output Tables (`data/processed/summary_*.csv`)

| File | Grain | Key columns |
|---|---|---|
| `summary_monthly_trend.csv` | Month | `order_month`, `orders`, `revenue`, `avg_review`, `revenue_mom_growth_pct` |
| `summary_category_performance.csv` | Category | `product_category_name_english`, `revenue`, `avg_review_score`, `late_delivery_rate_pct` |
| `summary_state_performance.csv` | State | `customer_state`, `revenue`, `avg_review_score`, `late_delivery_rate_pct` |
| `summary_seller_scorecard.csv` | Seller | `seller_id`, `revenue`, `avg_review_score`, `late_delivery_rate_pct`, `flag_underperformer` |
| `summary_customer_rfm_segments.csv` | Person (`customer_unique_id`) | `recency_days`, `frequency`, `monetary`, `r_score`, `f_score`, `m_score`, `segment` |
| `summary_payment_mix.csv` | Payment type | `payment_type`, `pct_of_orders` |
| `summary_headline_kpis.json` | Single snapshot | Every headline number quoted in the README and reports — see [`KPI_Definitions.md`](KPI_Definitions.md) |
