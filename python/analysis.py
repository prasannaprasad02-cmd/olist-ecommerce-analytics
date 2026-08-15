"""
analysis.py
-----------
Olist E-Commerce Analytics Project — Business KPI & Segmentation Module

Reads data/processed/master_fact_table.csv and produces every summary
table the Power BI dashboard, the executive report, and the notebook
rely on. Every KPI definition mirrors docs/KPI_Definitions.md exactly,
so numbers never drift between the dashboard, the report, and the code.

Run:  python3 python/analysis.py
"""

import pandas as pd
import numpy as np
import os
import json

PROCESSED = "data/processed"
OUT = "data/processed"


def load_fact():
    fact = pd.read_csv(f"{PROCESSED}/master_fact_table.csv", parse_dates=[
        "order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
        "order_delivered_customer_date", "order_estimated_delivery_date",
        "review_creation_date", "review_answer_timestamp",
    ])
    return fact


def headline_kpis(fact: pd.DataFrame) -> dict:
    delivered = fact[fact["is_delivered"]]
    # One row per order for order-level KPIs (AOV, delivery, review) — avoid
    # double-counting multi-item orders.
    order_level = fact.drop_duplicates(subset="order_id")
    delivered_orders = order_level[order_level["is_delivered"]]

    kpis = {
        "date_range_start": str(fact["order_purchase_timestamp"].min().date()),
        "date_range_end": str(fact["order_purchase_timestamp"].max().date()),
        "total_orders": int(order_level["order_id"].nunique()),
        "total_order_items": int(len(fact)),
        "total_customers_unique_people": int(fact["customer_unique_id"].nunique()),
        "total_gmv_brl": round(fact["item_total_value"].sum(), 2),
        "total_product_revenue_brl": round(fact["price"].sum(), 2),
        "total_freight_brl": round(fact["freight_value"].sum(), 2),
        "average_order_value_brl": round(order_level.groupby("order_id")["item_total_value"].sum().mean(), 2) if False else None,
        "on_time_delivery_rate_pct": round(100 * (~delivered_orders["is_late_delivery"].astype(bool)).mean(), 2),
        "late_delivery_rate_pct": round(100 * delivered_orders["is_late_delivery"].astype(bool).mean(), 2),
        "avg_delivery_delay_days_late_only": round(delivered_orders.loc[delivered_orders["is_late_delivery"] == True, "delivery_delay_days"].mean(), 2),
        "avg_days_purchase_to_delivery": round(((delivered_orders["order_delivered_customer_date"] - delivered_orders["order_purchase_timestamp"]).dt.total_seconds() / 86400).mean(), 2),
        "avg_review_score": round(order_level["review_score"].mean(), 3),
        "pct_reviews_1_2_star": round(100 * order_level["is_negative_review"].mean(), 2),
        "pct_reviews_4_5_star": round(100 * order_level["is_positive_review"].mean(), 2),
        "repeat_customer_count": int(fact["customer_unique_id"].nunique() - order_level.drop_duplicates(subset="customer_unique_id")["customer_unique_id"].nunique() + (order_level.groupby("customer_unique_id")["order_id"].nunique() > 1).sum()),
        "cancel_unavailable_order_rate_pct": None,  # computed below from full status mix
        "total_sellers": int(fact["seller_id"].nunique()),
        "total_products_sold": int(fact["product_id"].nunique()),
        "total_categories": int(fact["product_category_name_english"].nunique()),
    }

    # AOV computed correctly: order total = sum of item_total_value per order
    order_totals = fact.groupby("order_id")["item_total_value"].sum()
    kpis["average_order_value_brl"] = round(order_totals.mean(), 2)

    # Repeat customer rate (cleaner calc)
    orders_per_person = order_level.groupby("customer_unique_id")["order_id"].nunique()
    kpis["repeat_customer_count"] = int((orders_per_person > 1).sum())
    kpis["repeat_customer_rate_pct"] = round(100 * (orders_per_person > 1).mean(), 3)

    # Status mix (all orders, not just delivered)
    status_counts = fact.drop_duplicates(subset="order_id")["order_status"].value_counts()
    total_all_orders = status_counts.sum()
    kpis["order_status_mix_pct"] = (status_counts / total_all_orders * 100).round(2).to_dict()
    kpis["cancel_unavailable_order_rate_pct"] = round(
        100 * status_counts.reindex(["canceled", "unavailable"]).fillna(0).sum() / total_all_orders, 2
    )

    return kpis


def monthly_trend(fact: pd.DataFrame) -> pd.DataFrame:
    order_level = fact.drop_duplicates(subset="order_id").copy()
    order_totals = fact.groupby("order_id")["item_total_value"].sum().rename("order_total")
    order_level = order_level.merge(order_totals, on="order_id")
    m = (
        order_level.groupby("order_month")
        .agg(orders=("order_id", "nunique"), revenue=("order_total", "sum"), avg_review=("review_score", "mean"))
        .reset_index()
        .sort_values("order_month")
    )
    m["revenue_mom_growth_pct"] = m["revenue"].pct_change().mul(100).round(2)
    m["revenue"] = m["revenue"].round(2)
    m["avg_review"] = m["avg_review"].round(3)
    return m


def category_performance(fact: pd.DataFrame) -> pd.DataFrame:
    c = (
        fact.groupby("product_category_name_english")
        .agg(
            revenue=("item_total_value", "sum"),
            order_items=("order_item_id", "count"),
            distinct_orders=("order_id", "nunique"),
            avg_price=("price", "mean"),
            avg_review_score=("review_score", "mean"),
            late_delivery_rate_pct=("is_late_delivery", lambda x: 100 * x.astype(float).mean()),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    for col in ["revenue", "avg_price", "avg_review_score", "late_delivery_rate_pct"]:
        c[col] = c[col].round(2)
    return c


def state_performance(fact: pd.DataFrame) -> pd.DataFrame:
    s = (
        fact.groupby("customer_state")
        .agg(
            revenue=("item_total_value", "sum"),
            distinct_orders=("order_id", "nunique"),
            distinct_customers=("customer_unique_id", "nunique"),
            avg_review_score=("review_score", "mean"),
            late_delivery_rate_pct=("is_late_delivery", lambda x: 100 * x.astype(float).mean()),
            avg_delivery_delay_days=("delivery_delay_days", "mean"),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    for col in ["revenue", "avg_review_score", "late_delivery_rate_pct", "avg_delivery_delay_days"]:
        s[col] = s[col].round(2)
    return s


def seller_scorecard(fact: pd.DataFrame) -> pd.DataFrame:
    sc = (
        fact.groupby("seller_id")
        .agg(
            seller_state=("seller_state", "first"),
            revenue=("item_total_value", "sum"),
            order_items_sold=("order_item_id", "count"),
            distinct_orders=("order_id", "nunique"),
            avg_review_score=("review_score", "mean"),
            late_delivery_rate_pct=("is_late_delivery", lambda x: 100 * x.astype(float).mean()),
            negative_review_rate_pct=("is_negative_review", lambda x: 100 * x.mean()),
        )
        .reset_index()
        .sort_values("revenue", ascending=False)
    )
    for col in ["revenue", "avg_review_score", "late_delivery_rate_pct", "negative_review_rate_pct"]:
        sc[col] = sc[col].round(2)
    # Flag underperformers: meaningful volume (>=10 orders) but below-average review score
    avg_score = fact["review_score"].mean()
    sc["flag_underperformer"] = (sc["distinct_orders"] >= 10) & (sc["avg_review_score"] < avg_score - 0.5)
    return sc


def rfm_segmentation(fact: pd.DataFrame) -> pd.DataFrame:
    """
    Recency / Frequency / Monetary segmentation at the customer_unique_id
    grain (the real person), not customer_id (which is one-per-order and
    would make every customer look like a first-time buyer).
    """
    order_level = fact.drop_duplicates(subset="order_id").copy()
    order_totals = fact.groupby("order_id")["item_total_value"].sum().rename("order_total")
    order_level = order_level.merge(order_totals, on="order_id")

    snapshot_date = order_level["order_purchase_timestamp"].max() + pd.Timedelta(days=1)
    rfm = order_level.groupby("customer_unique_id").agg(
        recency_days=("order_purchase_timestamp", lambda x: (snapshot_date - x.max()).days),
        frequency=("order_id", "nunique"),
        monetary=("order_total", "sum"),
    ).reset_index()

    rfm["r_score"] = pd.qcut(rfm["recency_days"], 5, labels=[5, 4, 3, 2, 1], duplicates="drop").astype(int)
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5], duplicates="drop").astype(int)
    rfm["m_score"] = pd.qcut(rfm["monetary"], 5, labels=[1, 2, 3, 4, 5], duplicates="drop").astype(int)
    rfm["rfm_sum"] = rfm["r_score"] + rfm["f_score"] + rfm["m_score"]

    def segment(row):
        if row["frequency"] > 1 and row["r_score"] >= 4:
            return "Loyal / Repeat"
        if row["rfm_sum"] >= 12:
            return "High-Value"
        if row["r_score"] <= 2 and row["rfm_sum"] < 8:
            return "At-Risk / Lapsed"
        if row["frequency"] == 1 and row["r_score"] >= 4:
            return "New / One-Time"
        return "Standard"

    rfm["segment"] = rfm.apply(segment, axis=1)
    rfm["monetary"] = rfm["monetary"].round(2)
    return rfm


def clv_estimate(fact: pd.DataFrame, rfm: pd.DataFrame) -> dict:
    """
    Simple historical CLV proxy (appropriate for a 2-year snapshot dataset
    with no subscription/renewal structure): average revenue per unique
    customer over the observed window. Documented as an ESTIMATE, not a
    predictive/probabilistic CLV model — that distinction matters and is
    called out explicitly in the report and interview talking points.
    """
    return {
        "avg_historical_clv_brl": round(rfm["monetary"].mean(), 2),
        "median_historical_clv_brl": round(rfm["monetary"].median(), 2),
        "top10pct_customer_revenue_share_pct": round(
            100 * rfm.sort_values("monetary", ascending=False).head(int(len(rfm) * 0.1))["monetary"].sum() / rfm["monetary"].sum(), 2
        ),
    }


def delay_vs_review_correlation(fact: pd.DataFrame) -> dict:
    order_level = fact.drop_duplicates(subset="order_id")
    delivered = order_level[order_level["is_delivered"] & order_level["review_score"].notna() & order_level["delivery_delay_days"].notna()]
    corr = delivered["delivery_delay_days"].corr(delivered["review_score"])
    on_time_avg = delivered.loc[delivered["is_late_delivery"] == False, "review_score"].mean()
    late_avg = delivered.loc[delivered["is_late_delivery"] == True, "review_score"].mean()
    return {
        "correlation_delay_vs_review_score": round(corr, 4),
        "avg_review_score_on_time_orders": round(on_time_avg, 3),
        "avg_review_score_late_orders": round(late_avg, 3),
        "review_score_point_drop_when_late": round(on_time_avg - late_avg, 3),
    }


def payment_mix(fact: pd.DataFrame) -> pd.DataFrame:
    order_level = fact.drop_duplicates(subset="order_id")
    pm = order_level["dominant_payment_type"].value_counts(normalize=True).mul(100).round(2).reset_index()
    pm.columns = ["payment_type", "pct_of_orders"]
    return pm


def run():
    fact = load_fact()
    print(f"Loaded master fact table: {fact.shape}")

    kpis = headline_kpis(fact)
    monthly = monthly_trend(fact)
    cat_perf = category_performance(fact)
    state_perf = state_performance(fact)
    sellers = seller_scorecard(fact)
    rfm = rfm_segmentation(fact)
    clv = clv_estimate(fact, rfm)
    delay_review = delay_vs_review_correlation(fact)
    pmix = payment_mix(fact)

    kpis.update({"clv": clv, "delay_vs_review": delay_review})

    monthly.to_csv(f"{OUT}/summary_monthly_trend.csv", index=False)
    cat_perf.to_csv(f"{OUT}/summary_category_performance.csv", index=False)
    state_perf.to_csv(f"{OUT}/summary_state_performance.csv", index=False)
    sellers.to_csv(f"{OUT}/summary_seller_scorecard.csv", index=False)
    rfm.to_csv(f"{OUT}/summary_customer_rfm_segments.csv", index=False)
    pmix.to_csv(f"{OUT}/summary_payment_mix.csv", index=False)

    with open(f"{OUT}/summary_headline_kpis.json", "w") as f:
        json.dump(kpis, f, indent=2, default=str)

    print("\n=== HEADLINE KPIs ===")
    for k, v in kpis.items():
        if isinstance(v, dict):
            print(f"{k}:")
            for kk, vv in v.items():
                print(f"    {kk}: {vv}")
        else:
            print(f"{k}: {v}")

    print("\n=== TOP 10 CATEGORIES BY REVENUE ===")
    print(cat_perf.head(10).to_string(index=False))

    print("\n=== TOP 10 STATES BY REVENUE ===")
    print(state_perf.head(10).to_string(index=False))

    print("\n=== RFM SEGMENT COUNTS ===")
    print(rfm["segment"].value_counts())

    print("\n=== UNDERPERFORMING SELLERS FLAGGED ===")
    print(f"{sellers['flag_underperformer'].sum()} sellers flagged out of {len(sellers)}")

    print("\nAll summary tables saved to data/processed/")
    return {
        "kpis": kpis, "monthly": monthly, "cat_perf": cat_perf, "state_perf": state_perf,
        "sellers": sellers, "rfm": rfm, "pmix": pmix,
    }


if __name__ == "__main__":
    run()
