"""
00_load_sqlite.py
------------------
Loads the 9 raw Olist CSVs (data/raw/) into a fresh SQLite database
(olist.db, project root) so 02_data_cleaning.sql, 03_business_queries.sql,
and 04_views.sql can run exactly as written.

Run from the project root:  python3 sql/00_load_sqlite.py
"""
import sqlite3
import pandas as pd
import os

RAW = "data/raw"
DB = "olist.db"

TABLES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "product_category_name_translation": "product_category_name_translation.csv",
}


def run():
    if os.path.exists(DB):
        os.remove(DB)
    conn = sqlite3.connect(DB)
    for table, fname in TABLES.items():
        path = f"{RAW}/{fname}"
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"{path} not found. Download the 9 CSVs from Kaggle first — see data/raw/README.md."
            )
        df = pd.read_csv(path)
        df.to_sql(table, conn, if_exists="replace", index=False)
        print(f"Loaded {table:35s} {len(df):>8,} rows")
    conn.close()
    print(f"\n{DB} built. Next: run sql/02_data_cleaning.sql, then 03_business_queries.sql / 04_views.sql")
    print('e.g.  python3 -c "import sqlite3; sqlite3.connect(\'olist.db\').executescript(open(\'sql/02_data_cleaning.sql\').read())"')


if __name__ == "__main__":
    run()
