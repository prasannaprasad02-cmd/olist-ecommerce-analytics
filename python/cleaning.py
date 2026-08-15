"""
cleaning.py
-----------
Olist E-Commerce Analytics Project — Data Cleaning & Integration Module

Loads the 9 raw Olist tables, applies documented data-quality decisions,
and merges them into:
  1. A master fact table at ORDER-ITEM grain (data/processed/master_fact_table.csv)
  2. Supporting cleaned dimension tables (data/processed/dim_*.csv)

Every cleaning decision is commented with the REASON for the decision,
not just the mechanic — this is what separates a portfolio project from
a copy-pasted tutorial notebook.

Run:  python3 python/cleaning.py
"""

import pandas as pd
import numpy as np
import os

RAW = "data/raw"
OUT = "data/processed"

DATE_COLS_ORDERS = [
    "order_purchase_timestamp", "order_approved_at",
    "order_delivered_carrier_date", "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


def load_raw(uploads_dir="data/raw"):
    """
    Load all 9 raw CSVs. Source: Kaggle 'olistbr/brazilian-ecommerce'.
    Default path assumes the 9 CSVs have been downloaded from Kaggle and
    placed in data/raw/ (see data/raw/README.md) and that this script is
    run from the project root.
    """
    paths = {
        "customers": f"{uploads_dir}/olist_customers_dataset.csv",
        "geolocation": f"{uploads_dir}/olist_geolocation_dataset.csv",
        "order_items": f"{uploads_dir}/olist_order_items_dataset.csv",
        "order_payments": f"{uploads_dir}/olist_order_payments_dataset.csv",
        "order_reviews": f"{uploads_dir}/olist_order_reviews_dataset.csv",
        "orders": f"{uploads_dir}/olist_orders_dataset.csv",
        "products": f"{uploads_dir}/olist_products_dataset.csv",
        "sellers": f"{uploads_dir}/olist_sellers_dataset.csv",
        "category_translation": f"{uploads_dir}/product_category_name_translation.csv",
    }
    dfs = {name: pd.read_csv(p) for name, p in paths.items()}
    dfs["orders"] = pd.read_csv(paths["orders"], parse_dates=DATE_COLS_ORDERS)
    dfs["order_reviews"]["review_creation_date"] = pd.to_datetime(dfs["order_reviews"]["review_creation_date"])
    dfs["order_reviews"]["review_answer_timestamp"] = pd.to_datetime(dfs["order_reviews"]["review_answer_timestamp"])
    return dfs


def clean_orders(orders: pd.DataFrame) -> pd.DataFrame:
    """
    Decision: keep all order_status values (don't drop non-delivered orders here).
    Reason: canceled/unavailable orders are themselves a business signal (Ops KPI).
    Downstream delivery-performance KPIs filter to delivered orders explicitly,
    rather than silently dropping rows at the cleaning stage.
    """
    orders = orders.drop_duplicates(subset="order_id")
    return orders


def clean_reviews(reviews: pd.DataFrame) -> pd.DataFrame:
    """
    Decision: 547 orders have 2+ review rows (customer or system resubmission).
    Reason: for a fact table at order grain, we need exactly one review per order.
    We keep the LATEST review by review_answer_timestamp, which best reflects the
    customer's final sentiment after any resolution — not the earliest complaint.
    """
    reviews = reviews.sort_values("review_answer_timestamp")
    reviews = reviews.drop_duplicates(subset="order_id", keep="last")
    return reviews


def clean_products(products: pd.DataFrame, category_translation: pd.DataFrame) -> pd.DataFrame:
    """
    Decision: 610 products (1.9%) have no category name (and no other
    attributes) at all. Reason: rather than dropping these products
    (which would silently remove their revenue from category-level KPIs),
    we label them 'unclassified' so their sales are still counted at the
    order/seller level and only excluded from category-specific cuts.
    """
    products = products.merge(category_translation, on="product_category_name", how="left")
    products["product_category_name_english"] = products["product_category_name_english"].fillna("unclassified")
    products["product_category_name"] = products["product_category_name"].fillna("unclassified")
    return products


def clean_geolocation(geo: pd.DataFrame) -> pd.DataFrame:
    """
    Decision: the raw table has 1,000,163 rows but only 19,015 distinct zip
    prefixes (many lat/lng pings per prefix, plus a small number of clear
    outliers outside Brazil's bounding box).
    Reason: for joining state/city geography onto orders, we need ONE row
    per zip prefix. We filter obvious outliers first, then take the median
    lat/lng per prefix (median is more outlier-resistant than mean for GPS pings).
    """
    geo = geo[
        geo["geolocation_lat"].between(-34, 6) &
        geo["geolocation_lng"].between(-74, -33)
    ]
    geo_agg = (
        geo.groupby("geolocation_zip_code_prefix")
        .agg(
            lat=("geolocation_lat", "median"),
            lng=("geolocation_lng", "median"),
            city=("geolocation_city", lambda x: x.mode().iloc[0] if not x.mode().empty else x.iloc[0]),
            state=("geolocation_state", lambda x: x.mode().iloc[0] if not x.mode().empty else x.iloc[0]),
        )
        .reset_index()
        .rename(columns={"geolocation_zip_code_prefix": "zip_code_prefix"})
    )
    return geo_agg


def clean_payments(payments: pd.DataFrame) -> pd.DataFrame:
    """
    Decision: 2,961 orders have multiple payment rows (split payments —
    e.g., part voucher + part credit card).
    Reason: for order-level revenue, we SUM payment_value per order rather
    than picking one row (that would undercount revenue). We separately
    keep the payment_type used for the largest share of the order's value,
    since "how did they pay" needs one answer per order for segmentation.
    """
    order_payment_totals = payments.groupby("order_id")["payment_value"].sum().rename("order_total_payment_value")
    dominant_payment = (
        payments.sort_values("payment_value", ascending=False)
        .drop_duplicates(subset="order_id", keep="first")[["order_id", "payment_type", "payment_installments"]]
        .rename(columns={"payment_type": "dominant_payment_type", "payment_installments": "max_installments"})
    )
    payment_count = payments.groupby("order_id").size().rename("payment_row_count")
    out = pd.concat([order_payment_totals, dominant_payment.set_index("order_id"), payment_count], axis=1).reset_index()
    return out


def build_master_fact_table(dfs: dict) -> pd.DataFrame:
    """
    Grain: ONE ROW PER ORDER ITEM (matches order_items — the true transaction grain).
    Join chain (documented for the README / interview talking points):
        order_items  --(product_id, many-to-one)-->      products
        order_items  --(seller_id,  many-to-one)-->      sellers
        order_items  --(order_id,   many-to-one)-->      orders
        orders       --(customer_id, one-to-one)-->      customers
        order_id     --(one-to-one after aggregation)--> payments (pre-aggregated to order grain)
        order_id     --(one-to-one after dedup)-->       reviews  (deduped to order grain)
    """
    orders = clean_orders(dfs["orders"])
    reviews = clean_reviews(dfs["order_reviews"])
    products = clean_products(dfs["products"], dfs["category_translation"])
    geo = clean_geolocation(dfs["geolocation"])
    payments = clean_payments(dfs["order_payments"])
    items = dfs["order_items"].drop_duplicates()
    customers = dfs["customers"].drop_duplicates(subset="customer_id")
    sellers = dfs["sellers"].drop_duplicates(subset="seller_id")

    fact = items.merge(orders, on="order_id", how="left")
    fact = fact.merge(customers, on="customer_id", how="left")
    fact = fact.merge(products, on="product_id", how="left")
    fact = fact.merge(sellers, on="seller_id", how="left")
    fact = fact.merge(payments, on="order_id", how="left")
    fact = fact.merge(reviews[["order_id", "review_score", "review_creation_date", "review_answer_timestamp"]],
                       on="order_id", how="left")

    # Geography: attach customer and seller geo separately (both are needed for
    # "distance between buyer and seller" style analysis).
    fact = fact.merge(
        geo.rename(columns={"zip_code_prefix": "customer_zip_code_prefix", "lat": "customer_lat", "lng": "customer_lng"})
        [["customer_zip_code_prefix", "customer_lat", "customer_lng"]],
        on="customer_zip_code_prefix", how="left"
    )
    fact = fact.merge(
        geo.rename(columns={"zip_code_prefix": "seller_zip_code_prefix", "lat": "seller_lat", "lng": "seller_lng"})
        [["seller_zip_code_prefix", "seller_lat", "seller_lng"]],
        on="seller_zip_code_prefix", how="left"
    )

    # --- Derived / engineered fields ---
    fact["item_total_value"] = fact["price"] + fact["freight_value"]
    fact["is_delivered"] = fact["order_status"].eq("delivered")
    # Normalize to midnight before differencing: Olist promises a DELIVERY DATE, not a
    # timestamp, so "late" should compare calendar dates. Without .dt.normalize(), a
    # delivery 23 hours late (0.96 fractional days) truncates to 0 via .dt.days and is
    # silently missed — this exact gap was caught by cross-checking against the SQL
    # pipeline (JULIANDAY gives an exact fractional-day diff) and fixed here to keep
    # both pipelines in agreement. See docs/Methodology.md, "Data Grain & Validation".
    fact["delivery_delay_days"] = (
        fact["order_delivered_customer_date"].dt.normalize() - fact["order_estimated_delivery_date"].dt.normalize()
    ).dt.days
    fact["is_late_delivery"] = np.where(fact["is_delivered"], fact["delivery_delay_days"] > 0, np.nan)
    fact["approval_time_hours"] = (fact["order_approved_at"] - fact["order_purchase_timestamp"]).dt.total_seconds() / 3600
    fact["shipping_time_days"] = (fact["order_delivered_carrier_date"] - fact["order_approved_at"]).dt.total_seconds() / 86400
    fact["carrier_to_customer_days"] = (fact["order_delivered_customer_date"] - fact["order_delivered_carrier_date"]).dt.total_seconds() / 86400
    fact["order_year"] = fact["order_purchase_timestamp"].dt.year
    fact["order_month"] = fact["order_purchase_timestamp"].dt.to_period("M").astype(str)
    fact["order_weekday"] = fact["order_purchase_timestamp"].dt.day_name()
    fact["review_score"] = fact["review_score"].astype("Int64")
    fact["is_negative_review"] = fact["review_score"].isin([1, 2])
    fact["is_positive_review"] = fact["review_score"].isin([4, 5])

    return fact


def run():
    os.makedirs(OUT, exist_ok=True)
    print("Loading 9 raw Olist tables...")
    dfs = load_raw()
    for name, df in dfs.items():
        print(f"  {name:22s} {df.shape}")

    print("\nBuilding master fact table (order-item grain, all documented joins)...")
    fact = build_master_fact_table(dfs)
    print(f"  master_fact_table shape: {fact.shape}")

    fact.to_csv(f"{OUT}/master_fact_table.csv", index=False)

    # Cleaned dimension tables (useful standalone, and for Power BI star-schema import)
    clean_products(dfs["products"], dfs["category_translation"]).to_csv(f"{OUT}/dim_products.csv", index=False)
    dfs["customers"].drop_duplicates(subset="customer_id").to_csv(f"{OUT}/dim_customers.csv", index=False)
    dfs["sellers"].drop_duplicates(subset="seller_id").to_csv(f"{OUT}/dim_sellers.csv", index=False)
    clean_geolocation(dfs["geolocation"]).to_csv(f"{OUT}/dim_geolocation.csv", index=False)
    clean_orders(dfs["orders"]).to_csv(f"{OUT}/dim_orders_clean.csv", index=False)

    print("\nSaved to data/processed/:")
    for f in sorted(os.listdir(OUT)):
        size_mb = os.path.getsize(f"{OUT}/{f}") / 1e6
        print(f"  {f:30s} {size_mb:7.2f} MB")

    return fact


if __name__ == "__main__":
    run()
