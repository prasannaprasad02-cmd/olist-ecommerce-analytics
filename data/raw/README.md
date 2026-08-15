# Raw Data — Not Committed to This Repository

The 9 raw CSVs (~130MB combined) are intentionally **not** committed here —
standard practice for a dataset this size, and it keeps the repository
lean and GitHub-friendly.

## Setup

1. Download the dataset from Kaggle: **[Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)**
2. Extract all 9 CSVs into this folder (`data/raw/`) so it contains:

```
data/raw/
├── olist_customers_dataset.csv
├── olist_geolocation_dataset.csv
├── olist_order_items_dataset.csv
├── olist_order_payments_dataset.csv
├── olist_order_reviews_dataset.csv
├── olist_orders_dataset.csv
├── olist_products_dataset.csv
├── olist_sellers_dataset.csv
└── product_category_name_translation.csv
```

3. From the project root, run:
```bash
python python/cleaning.py
python python/analysis.py
python python/visualization.py
```

This regenerates the master fact table and core dimension outputs in
`data/processed/` from scratch. Then run
`python python/build_powerbi_export.py` from the project root to regenerate
the Power BI star-schema CSVs in `data/processed/powerbi/`. See the main
[`README.md`](../../README.md) for the full pipeline.
