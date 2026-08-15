"""
visualization.py
-----------------
Olist E-Commerce Analytics Project — Chart Generation Module

Reads the summary tables produced by analysis.py and renders the chart
set used in the notebook, the executive report, and the presentation.
Chart titles state the INSIGHT, not just the metric name (e.g. "Late
deliveries cost 2 full stars" rather than "Review Score by Delivery Status").

Run:  python3 python/visualization.py
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd
import numpy as np
import json
import os

PROCESSED = "data/processed"
IMG = "images/charts"
os.makedirs(IMG, exist_ok=True)

plt.style.use('seaborn-v0_8-whitegrid')
plt.rcParams.update({
    'figure.dpi': 150, 'font.size': 11, 'axes.titlesize': 14, 'axes.titleweight': 'bold',
    'axes.labelsize': 11, 'xtick.labelsize': 10, 'ytick.labelsize': 10,
    'legend.fontsize': 10, 'figure.titlesize': 15, 'savefig.facecolor': 'white',
})

NAVY = "#1E2761"
CORAL = "#F96167"
GREY = "#B0B0B0"
GOLD = "#F0A202"
TEAL = "#028090"


def fmt_brl(val, _pos=None):
    if abs(val) >= 1e6:
        return f'R${val/1e6:.1f}M'
    if abs(val) >= 1e3:
        return f'R${val/1e3:.0f}K'
    return f'R${val:.0f}'


def chart_monthly_revenue():
    m = pd.read_csv(f"{PROCESSED}/summary_monthly_trend.csv")
    m = m[(m['order_month'] >= '2017-01') & (m['order_month'] <= '2018-08')]  # drop boundary-artifact months
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(m['order_month'], m['revenue'], color=NAVY, linewidth=2.5, marker='o', markersize=4)
    ax.fill_between(range(len(m)), m['revenue'], color=NAVY, alpha=0.08)

    peak_idx = m['revenue'].idxmax()
    peak_row = m.loc[peak_idx]
    peak_pos = m.index.get_loc(peak_idx)
    ax.annotate(f"Nov 2017: R$1.18M (+53% MoM)\nBrazilian Black Friday effect",
                xy=(peak_pos, peak_row['revenue']), xytext=(peak_pos - 7.5, peak_row['revenue'] * 0.80),
                fontsize=9.5, color=NAVY, fontweight='bold',
                arrowprops=dict(arrowstyle='->', color=NAVY, lw=1.3))

    ax.set_title("Revenue grew ~20x from early 2017 to its 2018 plateau, with a sharp\nNovember 2017 seasonal spike", loc='left')
    ax.set_ylabel("Monthly GMV (BRL)")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_brl))
    ax.set_xticks(range(0, len(m), 2))
    ax.set_xticklabels(m['order_month'].iloc[::2], rotation=45, ha='right')
    ax.spines[['top', 'right']].set_visible(False)
    fig.text(0.01, -0.02, "Source: Olist Brazilian E-Commerce dataset · Sep 2016 & Sep 2018 excluded (partial boundary months)",
              fontsize=8, color='grey')
    plt.tight_layout()
    plt.savefig(f"{IMG}/01_monthly_revenue_trend.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_delay_vs_review():
    with open(f"{PROCESSED}/summary_headline_kpis.json") as f:
        kpis = json.load(f)
    d = kpis['delay_vs_review']
    labels = ['Delivered On Time', 'Delivered Late']
    values = [d['avg_review_score_on_time_orders'], d['avg_review_score_late_orders']]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    bars = ax.bar(labels, values, color=[NAVY, CORAL], width=0.55)
    for bar, v in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width()/2, v + 0.08, f"{v:.2f} / 5", ha='center', fontsize=13, fontweight='bold')
    ax.set_ylim(0, 5.6)
    ax.set_ylabel("Average Review Score (1-5)")
    ax.set_title(f"A late delivery costs {d['review_score_point_drop_when_late']:.1f} full stars\nof customer satisfaction", loc='left')
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/02_delay_vs_review_score.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_top_categories():
    c = pd.read_csv(f"{PROCESSED}/summary_category_performance.csv").head(10).sort_values('revenue')
    fig, ax = plt.subplots(figsize=(9, 6.5))
    bars = ax.barh(c['product_category_name_english'].str.replace('_', ' ').str.title(), c['revenue'], color=NAVY)
    for bar in bars:
        w = bar.get_width()
        ax.text(w * 1.01, bar.get_y() + bar.get_height()/2, fmt_brl(w), va='center', fontsize=9.5)
    ax.set_title("Health & Beauty leads category revenue, but the top 10\ncategories are within a tight 2.5x range of each other", loc='left')
    ax.set_xlabel("Total Revenue (BRL)")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_brl))
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/03_top_categories_revenue.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_state_performance():
    s = pd.read_csv(f"{PROCESSED}/summary_state_performance.csv").head(10)
    fig, ax1 = plt.subplots(figsize=(10, 6))
    s_sorted = s.sort_values('revenue')
    bars = ax1.barh(s_sorted['customer_state'], s_sorted['revenue'], color=NAVY, label='Revenue')
    ax1.set_xlabel("Total Revenue (BRL)")
    ax1.xaxis.set_major_formatter(mticker.FuncFormatter(fmt_brl))
    ax1.set_title("São Paulo alone drives 37% of GMV — but Rio de Janeiro and Bahia\nshow late-delivery rates 2-3x the SP baseline", loc='left')

    ax2 = ax1.twiny()
    ax2.plot(s_sorted['late_delivery_rate_pct'], s_sorted['customer_state'], color=CORAL, marker='D',
             markersize=7, linewidth=0, label='Late delivery rate')
    ax2.set_xlabel("Late Delivery Rate (%)", color=CORAL)
    ax2.tick_params(axis='x', colors=CORAL)
    ax2.grid(False)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='lower right', frameon=True)
    ax1.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/04_state_revenue_vs_delay.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_rfm_segments():
    rfm = pd.read_csv(f"{PROCESSED}/summary_customer_rfm_segments.csv")
    counts = rfm['segment'].value_counts()
    order = ['Loyal / Repeat', 'High-Value', 'Standard', 'New / One-Time', 'At-Risk / Lapsed']
    counts = counts.reindex(order)
    colors = [NAVY, TEAL, GREY, GOLD, CORAL]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    bars = ax.bar(counts.index, counts.values, color=colors)
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2, h + 400, f"{h:,.0f}\n({h/counts.sum()*100:.1f}%)",
                ha='center', fontsize=9.5)
    ax.set_title("Only 1.3% of customers land in 'Loyal / Repeat' — Olist's\ngrowth today is almost entirely acquisition-driven", loc='left')
    ax.set_ylabel("Number of Customers")
    plt.xticks(rotation=15, ha='right')
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/05_rfm_customer_segments.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_payment_mix():
    pm = pd.read_csv(f"{PROCESSED}/summary_payment_mix.csv").sort_values('pct_of_orders')
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.barh(pm['payment_type'].str.replace('_', ' ').str.title(), pm['pct_of_orders'], color=TEAL)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 0.8, bar.get_y() + bar.get_height()/2, f"{w:.1f}%", va='center', fontsize=10)
    ax.set_title("3 in 4 orders are paid by credit card, but boleto (Brazil's\ncash-voucher method) still covers ~1 in 5 orders", loc='left')
    ax.set_xlabel("Share of Orders (%)")
    ax.set_xlim(0, 85)
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/06_payment_method_mix.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_delivery_delay_distribution():
    fact = pd.read_csv(f"{PROCESSED}/master_fact_table.csv", usecols=['order_id', 'is_delivered', 'delivery_delay_days'])
    d = fact.drop_duplicates(subset='order_id')
    d = d[d['is_delivered'] & d['delivery_delay_days'].notna()]
    d = d[d['delivery_delay_days'].between(-60, 60)]  # trim extreme tails for readability

    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.hist(d['delivery_delay_days'], bins=60, color=NAVY, alpha=0.85, edgecolor='white')
    ax.axvline(0, color=CORAL, linestyle='--', linewidth=2, label='On-time threshold (promised date)')
    ax.axvline(d['delivery_delay_days'].median(), color=GOLD, linestyle='-', linewidth=2,
               label=f"Median: {d['delivery_delay_days'].median():.0f} days early")
    ax.set_title("Most orders arrive well ahead of the promised date — Olist's delivery\nestimates run conservative, which makes the late tail more damaging", loc='left')
    ax.set_xlabel("Delivery Delay (days) — negative = delivered early")
    ax.set_ylabel("Number of Orders")
    ax.legend(loc='upper left', frameon=True)
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/07_delivery_delay_distribution.png", dpi=150, bbox_inches='tight')
    plt.close()


def chart_customer_revenue_concentration():
    rfm = pd.read_csv(f"{PROCESSED}/summary_customer_rfm_segments.csv").sort_values('monetary', ascending=False).reset_index(drop=True)
    rfm['cum_pct_customers'] = (rfm.index + 1) / len(rfm) * 100
    rfm['cum_pct_revenue'] = rfm['monetary'].cumsum() / rfm['monetary'].sum() * 100

    fig, ax = plt.subplots(figsize=(8, 6.5))
    ax.plot(rfm['cum_pct_customers'], rfm['cum_pct_revenue'], color=NAVY, linewidth=2.5)
    ax.plot([0, 100], [0, 100], color=GREY, linestyle='--', linewidth=1.3, label='Perfect equality')
    top10_rev = rfm.loc[rfm['cum_pct_customers'] <= 10, 'cum_pct_revenue'].max()
    ax.scatter([10], [top10_rev], color=CORAL, s=70, zorder=5)
    ax.annotate(f"Top 10% of customers\n= {top10_rev:.0f}% of revenue", xy=(10, top10_rev),
                xytext=(25, top10_rev - 18), fontsize=10, fontweight='bold', color=CORAL,
                arrowprops=dict(arrowstyle='->', color=CORAL))
    ax.set_title("Revenue concentration is moderate, not extreme — the business\nisn't dependent on a tiny whale segment", loc='left')
    ax.set_xlabel("Cumulative % of Customers (ranked by spend)")
    ax.set_ylabel("Cumulative % of Revenue")
    ax.legend(loc='lower right', frameon=True)
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout()
    plt.savefig(f"{IMG}/08_customer_revenue_concentration.png", dpi=150, bbox_inches='tight')
    plt.close()


def run():
    chart_monthly_revenue()
    chart_delay_vs_review()
    chart_top_categories()
    chart_state_performance()
    chart_rfm_segments()
    chart_payment_mix()
    chart_delivery_delay_distribution()
    chart_customer_revenue_concentration()
    print("Charts saved to images/charts/:")
    for f in sorted(os.listdir(IMG)):
        print(" ", f)


if __name__ == "__main__":
    run()
