"""
dashboards.py
-------------
Olist E-Commerce Analytics — Interactive Dashboard Module

Builds 4 real, interactive Plotly dashboards (hover, zoom, pan all work
natively in the browser — no Power BI required to view them) plus a
static PNG export of each for use in the README / recruiter previews.

This module does NOT recompute any analysis. Every number and every
summary table it reads was already produced and validated by
analysis.py (see docs/Methodology.md for the SQL/Python cross-validation
process) — this file is purely a presentation layer on top of that
already-verified work.

Run:  python3 python/dashboards.py
"""

import json
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

PROCESSED = "data/processed"
OUT_HTML = "dashboards"
OUT_PNG = "images/dashboards_static"
os.makedirs(OUT_HTML, exist_ok=True)
os.makedirs(OUT_PNG, exist_ok=True)

# ---- Theme: matches every other artifact in this project (charts, PDF, pptx, Power BI spec) ----
NAVY = "#1E2761"
NAVY_DARK = "#141B4D"
CORAL = "#F96167"
TEAL = "#028090"
GOLD = "#F0A202"
GREEN = "#0F9D58"
GREY = "#9AA5C9"
BG = "#F4F5FA"
TEXT = "#1A1A2E"
MUTED = "#6B7280"

TEMPLATE_LAYOUT = dict(
    font=dict(family="Segoe UI, Arial, sans-serif", color=TEXT, size=12),
    plot_bgcolor="white",
    paper_bgcolor=BG,
    margin=dict(l=40, r=40, t=90, b=40),
)


def load_kpis():
    with open(f"{PROCESSED}/summary_headline_kpis.json") as f:
        return json.load(f)


def indicator(fig, row, col, value, title, fmt="number", suffix="", prefix="", color=NAVY):
    kwargs = dict(
        mode="number",
        value=value,
        title=dict(text=f"<b style='font-size:0.78em;color:{MUTED}'>{title.upper()}</b>", font=dict(size=13)),
        number=dict(font=dict(size=34, color=color)),
    )
    if fmt == "percent":
        kwargs["number"]["suffix"] = "%"
        kwargs["number"]["valueformat"] = ".1f"
    elif fmt == "percent2":
        kwargs["number"]["suffix"] = "%"
        kwargs["number"]["valueformat"] = ".2f"
    elif fmt == "currency":
        kwargs["number"]["prefix"] = "R$"
        kwargs["number"]["valueformat"] = ",.2f"
    elif fmt == "compact_currency":
        kwargs["value"] = value / 1e6  # pre-divide for exact "R$15.84M" precision (.2s SI-rounds to "R$16M")
        kwargs["number"]["prefix"] = "R$"
        kwargs["number"]["suffix"] = "M"
        kwargs["number"]["valueformat"] = ",.2f"
    elif fmt == "score":
        kwargs["number"]["suffix"] = " / 5"
        kwargs["number"]["valueformat"] = ".2f"
    elif fmt == "count":
        kwargs["number"]["valueformat"] = ",.0f"
    fig.add_trace(go.Indicator(**kwargs), row=row, col=col)


def save(fig, name, height):
    fig.write_html(f"{OUT_HTML}/{name}.html", include_plotlyjs="cdn", config={"displaylogo": False})
    fig.write_image(f"{OUT_PNG}/{name}.png", width=1400, height=height, scale=2)
    print(f"  {name}: HTML + PNG written")


# ============================================================== DASHBOARD 1: EXECUTIVE OVERVIEW
def build_executive_overview():
    K = load_kpis()
    monthly = pd.read_csv(f"{PROCESSED}/summary_monthly_trend.csv")
    monthly = monthly[(monthly["order_month"] >= "2017-01") & (monthly["order_month"] <= "2018-08")]
    cat = pd.read_csv(f"{PROCESSED}/summary_category_performance.csv").head(6).sort_values("revenue")
    pmix = pd.read_csv(f"{PROCESSED}/summary_payment_mix.csv").sort_values("pct_of_orders", ascending=False)

    fig = make_subplots(
        rows=3, cols=6,
        specs=[
            [{"type": "indicator"}] * 5 + [None],
            [{"type": "xy", "colspan": 4}, None, None, None, {"type": "xy", "colspan": 2}, None],
            [{"type": "domain", "colspan": 3}, None, None, {"type": "xy", "colspan": 3}, None, None],
        ],
        row_heights=[0.16, 0.44, 0.40],
        vertical_spacing=0.09, horizontal_spacing=0.06,
        subplot_titles=("", "", "", "", "", "Monthly GMV Trend", "Revenue by Category (Top 6)",
                         "Payment Method Mix", "Category Detail"),
    )

    indicator(fig, 1, 1, K["total_gmv_brl"], "Total GMV", "compact_currency", color=NAVY)
    indicator(fig, 1, 2, K["total_orders"], "Total Orders", "count", color=TEAL)
    indicator(fig, 1, 3, K["average_order_value_brl"], "Avg Order Value", "currency", color=GOLD)
    indicator(fig, 1, 4, K["on_time_delivery_rate_pct"], "On-Time Delivery", "percent", color=GREEN)
    indicator(fig, 1, 5, K["avg_review_score"], "Avg Review Score", "score", color=CORAL)

    fig.add_trace(go.Scatter(
        x=monthly["order_month"], y=monthly["revenue"], mode="lines+markers",
        line=dict(color=NAVY, width=3), marker=dict(size=6, color=NAVY),
        fill="tozeroy", fillcolor="rgba(30,39,97,0.08)",
        hovertemplate="%{x}<br>R$%{y:,.0f}<extra></extra>", showlegend=False,
    ), row=2, col=1)

    fig.add_trace(go.Bar(
        x=cat["revenue"], y=cat["product_category_name_english"].str.replace("_", " ").str.title(),
        orientation="h", marker_color=NAVY,
        hovertemplate="%{y}<br>R$%{x:,.0f}<extra></extra>", showlegend=False,
    ), row=2, col=5)

    fig.add_trace(go.Pie(
        labels=pmix["payment_type"].str.replace("_", " ").str.title(), values=pmix["pct_of_orders"],
        hole=0.55, marker=dict(colors=[NAVY, TEAL, GOLD, CORAL]),
        hovertemplate="%{label}<br>%{percent}<extra></extra>",
    ), row=3, col=1)

    fig.add_trace(go.Bar(
        x=cat["product_category_name_english"].str.replace("_", " ").str.title(), y=cat["avg_price"],
        marker_color=TEAL, hovertemplate="%{x}<br>Avg price R$%{y:.2f}<extra></extra>", showlegend=False,
    ), row=3, col=4)

    fig.update_yaxes(title_text="Avg Price (R$)", row=3, col=4)
    fig.update_xaxes(tickangle=-30, row=2, col=1, nticks=10)
    fig.update_xaxes(tickangle=-30, row=3, col=4)

    fig.update_layout(
        **TEMPLATE_LAYOUT, height=780,
        title=dict(text="<b>Executive Overview</b><br><span style='font-size:13px;color:#6B7280'>"
                         f"Company-wide performance · {K['date_range_start']} to {K['date_range_end']}</span>",
                    x=0.01, xanchor="left", font=dict(size=24, color=NAVY)),
    )
    save(fig, "executive_overview", height=1560)
    return fig


# ============================================================== DASHBOARD 2: LOGISTICS & DELIVERY
def build_logistics_delivery():
    K = load_kpis()
    state = pd.read_csv(f"{PROCESSED}/summary_state_performance.csv").head(8)
    d = K["delay_vs_review"]

    fig = make_subplots(
        rows=3, cols=4,
        specs=[
            [{"type": "indicator"}] * 4,
            [{"type": "xy", "colspan": 2}, None, {"type": "xy", "colspan": 2}, None],
            [{"type": "xy", "colspan": 2}, None, {"type": "domain", "colspan": 2}, None],
        ],
        row_heights=[0.15, 0.42, 0.43], vertical_spacing=0.1, horizontal_spacing=0.08,
        subplot_titles=("", "", "", "", "Revenue by State (Top 8)", "Late-Delivery Rate by State",
                         "Review Score: On-Time vs. Late", "Delivery Outcome Split"),
    )

    indicator(fig, 1, 1, K["on_time_delivery_rate_pct"], "On-Time Rate", "percent", color=GREEN)
    indicator(fig, 1, 2, K["late_delivery_rate_pct"], "Late Rate", "percent", color=CORAL)
    indicator(fig, 1, 3, K["avg_delivery_delay_days_late_only"], "Avg Delay (Late Orders, days)", "count", color=GOLD)
    indicator(fig, 1, 4, K["avg_days_purchase_to_delivery"], "Avg Days Purchase→Delivery", "count", color=TEAL)

    state_sorted = state.sort_values("revenue")
    fig.add_trace(go.Bar(
        x=state_sorted["revenue"], y=state_sorted["customer_state"], orientation="h", marker_color=NAVY,
        hovertemplate="%{y}<br>R$%{x:,.0f}<extra></extra>", showlegend=False,
    ), row=2, col=1)

    state_late_sorted = state.sort_values("late_delivery_rate_pct")
    colors = [CORAL if v > 8 else GREEN for v in state_late_sorted["late_delivery_rate_pct"]]
    fig.add_trace(go.Bar(
        x=state_late_sorted["late_delivery_rate_pct"], y=state_late_sorted["customer_state"], orientation="h",
        marker_color=colors, hovertemplate="%{y}<br>%{x:.1f}% late<extra></extra>", showlegend=False,
    ), row=2, col=3)

    fig.add_trace(go.Bar(
        x=["Delivered On Time", "Delivered Late"],
        y=[d["avg_review_score_on_time_orders"], d["avg_review_score_late_orders"]],
        marker_color=[NAVY, CORAL], text=[f"{d['avg_review_score_on_time_orders']:.2f}", f"{d['avg_review_score_late_orders']:.2f}"],
        textposition="outside", hovertemplate="%{x}<br>%{y:.2f} / 5<extra></extra>", showlegend=False,
    ), row=3, col=1)
    fig.update_yaxes(range=[0, 5.5], title_text="Avg Review Score", row=3, col=1)

    fig.add_trace(go.Pie(
        labels=["On Time", "Late"], values=[K["on_time_delivery_rate_pct"], K["late_delivery_rate_pct"]],
        hole=0.55, marker=dict(colors=[GREEN, CORAL]), hovertemplate="%{label}<br>%{percent}<extra></extra>",
    ), row=3, col=3)

    fig.update_layout(
        **TEMPLATE_LAYOUT, height=850,
        title=dict(text="<b>Logistics & Delivery Performance</b><br><span style='font-size:13px;color:#6B7280'>"
                         "Where deliveries succeed, where they break, and what it costs in review score</span>",
                    x=0.01, xanchor="left", font=dict(size=24, color=NAVY)),
    )
    save(fig, "logistics_delivery", height=1700)
    return fig


# ============================================================== DASHBOARD 3: CUSTOMER & RETENTION
def build_customer_retention():
    K = load_kpis()
    rfm = pd.read_csv(f"{PROCESSED}/summary_customer_rfm_segments.csv")
    seg_order = ["Loyal / Repeat", "High-Value", "Standard", "New / One-Time", "At-Risk / Lapsed"]
    seg_counts = rfm["segment"].value_counts().reindex(seg_order)

    rfm_sorted = rfm.sort_values("monetary", ascending=False).reset_index(drop=True)
    rfm_sorted["cum_pct_customers"] = (rfm_sorted.index + 1) / len(rfm_sorted) * 100
    rfm_sorted["cum_pct_revenue"] = rfm_sorted["monetary"].cumsum() / rfm_sorted["monetary"].sum() * 100
    lorenz_sample = rfm_sorted.iloc[::max(1, len(rfm_sorted)//300)]  # thin for a lighter interactive file

    fig = make_subplots(
        rows=3, cols=4,
        specs=[
            [{"type": "indicator"}] * 4,
            [{"type": "domain", "colspan": 2}, None, {"type": "xy", "colspan": 2}, None],
            [{"type": "xy", "colspan": 4}, None, None, None],
        ],
        row_heights=[0.15, 0.43, 0.42], vertical_spacing=0.1, horizontal_spacing=0.08,
        subplot_titles=("", "", "", "", "Customers by RFM Segment", "Revenue Concentration (Lorenz Curve)",
                         "Customer Map: Recency vs. Spend, Colored by RFM Segment"),
    )

    indicator(fig, 1, 1, K["repeat_customer_rate_pct"], "Repeat Customer Rate", "percent2", color=CORAL)
    indicator(fig, 1, 2, K["clv"]["avg_historical_clv_brl"], "Avg Historical CLV", "currency", color=NAVY)
    indicator(fig, 1, 3, K["clv"]["median_historical_clv_brl"], "Median CLV", "currency", color=GOLD)
    indicator(fig, 1, 4, K["clv"]["top10pct_customer_revenue_share_pct"], "Top 10% Revenue Share", "percent", color=TEAL)

    seg_colors = [NAVY, TEAL, GREY, GOLD, CORAL]
    fig.add_trace(go.Pie(
        labels=seg_counts.index, values=seg_counts.values, hole=0.5, marker=dict(colors=seg_colors),
        hovertemplate="%{label}<br>%{value:,} customers (%{percent})<extra></extra>",
    ), row=2, col=1)

    fig.add_trace(go.Scatter(
        x=lorenz_sample["cum_pct_customers"], y=lorenz_sample["cum_pct_revenue"],
        mode="lines", line=dict(color=NAVY, width=3), name="Actual",
        hovertemplate="Top %{x:.0f}% of customers<br>= %{y:.0f}% of revenue<extra></extra>",
    ), row=2, col=3)
    fig.add_trace(go.Scatter(
        x=[0, 100], y=[0, 100], mode="lines", line=dict(color=GREY, width=1.5, dash="dash"),
        name="Perfect equality", hoverinfo="skip",
    ), row=2, col=3)
    fig.update_xaxes(title_text="Cumulative % of Customers", row=2, col=3)
    fig.update_yaxes(title_text="Cumulative % of Revenue", row=2, col=3)

    # RFM explainer as an annotation-style bar (frequency vs recency scatter, colored by segment)
    seg_color_map = dict(zip(seg_order, seg_colors))
    sample = rfm.sample(min(4000, len(rfm)), random_state=42)
    for seg in seg_order:
        s = sample[sample["segment"] == seg]
        fig.add_trace(go.Scatter(
            x=s["recency_days"], y=s["monetary"], mode="markers", name=seg,
            marker=dict(size=5, color=seg_color_map[seg], opacity=0.55),
            hovertemplate=f"{seg}<br>Recency: %{{x}}d<br>Spend: R$%{{y:,.0f}}<extra></extra>",
        ), row=3, col=1)
    fig.update_xaxes(title_text="Recency (days since last order)", row=3, col=1)
    fig.update_yaxes(title_text="Total Spend (R$, log scale)", type="log", row=3, col=1)

    fig.update_layout(
        **TEMPLATE_LAYOUT, height=900,
        title=dict(text="<b>Customer & Retention</b><br><span style='font-size:13px;color:#6B7280'>"
                         "RFM segmentation reveals an acquisition-heavy, retention-light business</span>",
                    x=0.01, xanchor="left", font=dict(size=24, color=NAVY)),
        legend=dict(orientation="h", y=-0.08),
    )
    save(fig, "customer_retention", height=1800)
    return fig


# ============================================================== DASHBOARD 4: SELLER & CATEGORY
def build_seller_category():
    K = load_kpis()
    cat = pd.read_csv(f"{PROCESSED}/summary_category_performance.csv").head(10).sort_values("revenue")
    sellers = pd.read_csv(f"{PROCESSED}/summary_seller_scorecard.csv")
    top_sellers = sellers.sort_values("revenue", ascending=False).head(10)
    flagged = sellers[sellers["flag_underperformer"]].sort_values("distinct_orders", ascending=False).head(10)

    fig = make_subplots(
        rows=3, cols=4,
        specs=[
            [{"type": "indicator"}] * 4,
            [{"type": "xy", "colspan": 4}, None, None, None],
            [{"type": "table", "colspan": 2}, None, {"type": "table", "colspan": 2}, None],
        ],
        row_heights=[0.13, 0.35, 0.52], vertical_spacing=0.09,
        subplot_titles=("", "", "", "", "Revenue by Category (Top 10)", "Top 10 Sellers by Revenue", "Flagged Underperforming Sellers"),
    )

    indicator(fig, 1, 1, K["total_sellers"], "Total Sellers", "count", color=NAVY)
    n_flagged = int(sellers["flag_underperformer"].sum())
    indicator(fig, 1, 2, n_flagged, "Flagged Underperformers", "count", color=CORAL)
    indicator(fig, 1, 3, K["total_categories"], "Categories Sold", "count", color=TEAL)
    indicator(fig, 1, 4, K["total_products_sold"], "Products Sold", "count", color=GOLD)

    fig.add_trace(go.Bar(
        x=cat["revenue"], y=cat["product_category_name_english"].str.replace("_", " ").str.title(),
        orientation="h", marker_color=NAVY, hovertemplate="%{y}<br>R$%{x:,.0f}<extra></extra>", showlegend=False,
    ), row=2, col=1)

    fig.add_trace(go.Table(
        header=dict(values=["<b>Seller ID</b>", "<b>Revenue</b>", "<b>Orders</b>", "<b>Avg Review</b>"],
                    fill_color=NAVY, font=dict(color="white", size=12), align="left", height=28),
        cells=dict(
            values=[top_sellers["seller_id"].str[:10] + "…",
                    top_sellers["revenue"].map(lambda v: f"R${v:,.0f}"),
                    top_sellers["distinct_orders"],
                    top_sellers["avg_review_score"].map(lambda v: f"{v:.2f}")],
            fill_color=[["white", BG] * 5], align="left", height=26, font=dict(size=11.5),
        ),
    ), row=3, col=1)

    fig.add_trace(go.Table(
        header=dict(values=["<b>Seller ID</b>", "<b>State</b>", "<b>Orders</b>", "<b>Avg Review</b>"],
                    fill_color=CORAL, font=dict(color="white", size=12), align="left", height=28),
        cells=dict(
            values=[flagged["seller_id"].str[:10] + "…",
                    flagged["seller_state"],
                    flagged["distinct_orders"],
                    flagged["avg_review_score"].map(lambda v: f"{v:.2f}")],
            fill_color=[["white", "#FDEEEE"] * 5], align="left", height=26, font=dict(size=11.5),
        ),
    ), row=3, col=3)

    fig.update_layout(
        **TEMPLATE_LAYOUT, height=900,
        title=dict(text="<b>Seller & Category Performance</b><br><span style='font-size:13px;color:#6B7280'>"
                         f"Top revenue drivers, and a concrete underperformer watch-list ({n_flagged} of {K['total_sellers']:,} sellers flagged)</span>",
                    x=0.01, xanchor="left", font=dict(size=24, color=NAVY)),
    )
    save(fig, "seller_category", height=1800)
    return fig


def run():
    print("Building interactive dashboards (reusing validated data/processed/ outputs)...")
    build_executive_overview()
    build_logistics_delivery()
    build_customer_retention()
    build_seller_category()
    print(f"\nDone. HTML -> {OUT_HTML}/   PNG previews -> {OUT_PNG}/")


if __name__ == "__main__":
    run()
