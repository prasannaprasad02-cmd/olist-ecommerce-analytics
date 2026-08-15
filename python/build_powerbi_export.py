"""
build_powerbi_export.py
------------------------
Builds the star-schema CSVs that data/processed/powerbi/ ships with,
so that folder is reproducible from source rather than a one-off export.

Run AFTER cleaning.py (needs data/processed/master_fact_table.csv and the
dim_*.csv files it produces):
    python3 python/cleaning.py
    python3 python/build_powerbi_export.py
"""

import pandas as pd
import os

PROCESSED = "data/processed"
OUT = f"{PROCESSED}/powerbi"


def run():
    os.makedirs(OUT, exist_ok=True)

    fact = pd.read_csv(f"{PROCESSED}/master_fact_table.csv", parse_dates=["order_purchase_timestamp"])

    # ---- Fact_OrderItems: normalized fact table (FKs, not descriptive columns) ----
    fact_pbi = fact[[
        "order_id", "order_item_id", "product_id", "seller_id", "customer_id",
        "price", "freight_value", "item_total_value",
        "delivery_delay_days", "is_late_delivery", "is_delivered",
        "review_score", "order_status", "order_total_payment_value", "dominant_payment_type",
    ]].copy()
    fact_pbi["order_date"] = fact["order_purchase_timestamp"].dt.date
    fact_pbi.to_csv(f"{OUT}/Fact_OrderItems.csv", index=False)

    # ---- Dim_Date: standard calendar dimension spanning the order range ----
    date_range = pd.date_range(
        fact["order_purchase_timestamp"].min().normalize(),
        fact["order_purchase_timestamp"].max().normalize(),
        freq="D",
    )
    dim_date = pd.DataFrame({"Date": date_range})
    dim_date["DateKey"] = dim_date["Date"].dt.strftime("%Y%m%d").astype(int)
    dim_date["Year"] = dim_date["Date"].dt.year
    dim_date["Quarter"] = "Q" + dim_date["Date"].dt.quarter.astype(str)
    dim_date["Month"] = dim_date["Date"].dt.month
    dim_date["MonthName"] = dim_date["Date"].dt.strftime("%b")
    dim_date["YearMonth"] = dim_date["Date"].dt.strftime("%Y-%m")
    dim_date["DayName"] = dim_date["Date"].dt.day_name()
    dim_date["IsWeekend"] = dim_date["Date"].dt.dayofweek >= 5
    dim_date["Date"] = dim_date["Date"].dt.date
    dim_date.to_csv(f"{OUT}/Dim_Date.csv", index=False)

    # ---- Dim_Customers, Dim_Products, Dim_Sellers: same content as data/processed/dim_*.csv,
    #      just copied into the self-contained Power BI import package under the
    #      capitalized names the build guide documents ----
    pd.read_csv(f"{PROCESSED}/dim_customers.csv").to_csv(f"{OUT}/Dim_Customers.csv", index=False)
    pd.read_csv(f"{PROCESSED}/dim_products.csv").to_csv(f"{OUT}/Dim_Products.csv", index=False)
    pd.read_csv(f"{PROCESSED}/dim_sellers.csv").to_csv(f"{OUT}/Dim_Sellers.csv", index=False)

    print("Power BI star-schema export written to", OUT)
    for f in sorted(os.listdir(OUT)):
        size = os.path.getsize(f"{OUT}/{f}") / 1e6
        print(f"  {f:22s} {size:6.2f} MB")


if __name__ == "__main__":
    run()
