# Power BI Dashboard — Build Documentation

**The finished, real dashboard is [`powerbi/olist_ecommerce_analytics.pbix`](olist_ecommerce_analytics.pbix)** — open it directly in Power BI Desktop. This guide is the build/reference documentation behind it: the star schema, every DAX measure, and the layout spec it was built from, kept so the modeling and formula decisions are fully documented and explainable, not just present in the binary file.

| Artifact | Where |
|---|---|
| The real, finished dashboard | `powerbi/olist_ecommerce_analytics.pbix` |
| Star schema CSVs (reproducible — see `python/build_powerbi_export.py`) | `data/processed/powerbi/*.csv` |
| Visual data model / relationship diagram | `images/erd/power_bi_star_schema.png` |
| Real screenshots of the finished dashboard | `images/dashboard/*.png` |
| This guide: relationships, calculated columns, DAX, layout, formatting | You're reading it |

Validation results and reproducibility notes are documented in [`docs/Methodology.md`](../docs/Methodology.md) §7.

---

## 1. Data Model & Relationship Diagram

![Star Schema](../images/erd/power_bi_star_schema.png)

**Get Data → Text/CSV**, import all 5 files from `data/processed/powerbi/`:

| Table | Grain | Rows | Role |
|---|---|---|---|
| `Fact_OrderItems` | one row per order item | 112,650 | Fact |
| `Dim_Date` | one row per calendar day | 730 (2016-09-04 → 2018-09-03) | Dimension |
| `Dim_Customers` | one row per order's customer record | 99,441 | Dimension |
| `Dim_Products` | one row per product | 32,951 | Dimension |
| `Dim_Sellers` | one row per seller | 3,095 | Dimension |

**Optional 6th table** (recommended for Page 3): import
`data/processed/summary_customer_rfm_segments.csv` as `Dim_CustomerSegments`
— it already has `segment`, `recency_days`, `frequency`, `monetary` computed
per `customer_unique_id`. Relate it to `Dim_Customers[customer_unique_id]`
(1 → many, since `Dim_Customers` has one row per *order*, several of which
can share the same person).

### Relationships (Model view)

| From (1 side) | To (many side) | Cardinality | Cross-filter direction |
|---|---|---|---|
| `Dim_Date[Date]` | `Fact_OrderItems[order_date]` | 1 → Many | Single |
| `Dim_Customers[customer_id]` | `Fact_OrderItems[customer_id]` | 1 → Many | Single |
| `Dim_Products[product_id]` | `Fact_OrderItems[product_id]` | 1 → Many | Single |
| `Dim_Sellers[seller_id]` | `Fact_OrderItems[seller_id]` | 1 → Many | Single |
| `Dim_Customers[customer_unique_id]` | `Dim_CustomerSegments[customer_unique_id]` | 1 → Many | Single *(optional table)* |

After building these: right-click `Dim_Date` → **Mark as Date Table** (key
column `Date`) — required for the time-intelligence DAX in Section 3.

**Interview-ready note:** `Dim_Customers` is keyed on `customer_id` (one row
per *order*), but repeat-purchase logic needs `customer_unique_id` (the
actual *person*) — that distinction is handled inside the DAX (Section 3),
not the relationship, identically to `sql/03_business_queries.sql` Q6 and
`python/analysis.py`'s `rfm_segmentation()`. All three pipelines agree
because all three encode the same grain decision.

---

## 2. Calculated Columns

Add these on the table noted, via **Model view → [table] → New Column**.
(Different from measures: these materialize a value per row and are what
you put on an axis, legend, or slicer — a measure can't do that.)

**On `Fact_OrderItems`:**
```dax
Delivery Status =
SWITCH(
    TRUE(),
    Fact_OrderItems[is_delivered] = FALSE(), "Not Delivered",
    Fact_OrderItems[is_late_delivery] = 1, "Delivered Late",
    "Delivered On Time"
)

Review Sentiment =
SWITCH(
    TRUE(),
    ISBLANK(Fact_OrderItems[review_score]), "Not Reviewed",
    Fact_OrderItems[review_score] >= 4, "Positive",
    Fact_OrderItems[review_score] = 3, "Neutral",
    "Negative"
)

Order Value Tier =
SWITCH(
    TRUE(),
    Fact_OrderItems[item_total_value] < 50, "Low (< R$50)",
    Fact_OrderItems[item_total_value] < 150, "Mid (R$50-150)",
    "High (R$150+)"
)
```

**On `Dim_Date`:**
```dax
Is Peak Season = IF(Dim_Date[Month] IN {11, 12}, "Peak (Nov-Dec)", "Regular")
```

**On `Dim_Customers`** (cross-table calculated column — heavier, but a
genuinely useful "is this a repeat customer" flag for slicing without
needing a measure):
```dax
Customer Type =
VAR ThisPerson = Dim_Customers[customer_unique_id]
VAR OrderCount =
    CALCULATE(
        DISTINCTCOUNT(Fact_OrderItems[order_id]),
        REMOVEFILTERS(Dim_Customers),
        Dim_Customers[customer_unique_id] = ThisPerson
    )
RETURN IF(OrderCount > 1, "Repeat", "One-Time")
```

---

## 3. DAX Measures Library

Create a dedicated measures table first: **Model view → Enter Data →**
name it `_Measures`, no columns needed, just an empty table to hold these
(standard practice — keeps measures out of the real data tables, first
thing a reviewer checks for).

Every rate measure below **deduplicates to order grain before averaging** —
the same grain-correctness documented in `docs/Methodology.md` and
cross-validated against the SQL/Python pipelines. Skipping that step is the
single most common mistake on a multi-item-per-order dataset like this one.

### Revenue & Volume
```dax
Total GMV = SUM(Fact_OrderItems[item_total_value])

Total Orders = DISTINCTCOUNT(Fact_OrderItems[order_id])

Total Customers = DISTINCTCOUNT(Dim_Customers[customer_unique_id])

Total Sellers = DISTINCTCOUNT(Fact_OrderItems[seller_id])

Total Categories = DISTINCTCOUNT(Dim_Products[product_category_name_english])

Total Products Sold = DISTINCTCOUNT(Fact_OrderItems[product_id])

Average Order Value =
VAR OrderTotals =
    SUMMARIZE(Fact_OrderItems, Fact_OrderItems[order_id],
        "OrderTotal", SUM(Fact_OrderItems[item_total_value]))
RETURN AVERAGEX(OrderTotals, [OrderTotal])

Total Freight Revenue = SUM(Fact_OrderItems[freight_value])
Freight as % of GMV = DIVIDE([Total Freight Revenue], [Total GMV])
```

### Delivery Performance
```dax
On-Time Delivery Rate =
VAR DeliveredOrders =
    SUMMARIZE(
        FILTER(Fact_OrderItems, Fact_OrderItems[is_delivered] = TRUE),
        Fact_OrderItems[order_id],
        "IsLate", MAX(Fact_OrderItems[is_late_delivery])
    )
VAR TotalDelivered = COUNTROWS(DeliveredOrders)
VAR OnTime = COUNTROWS(FILTER(DeliveredOrders, [IsLate] = 0))
RETURN DIVIDE(OnTime, TotalDelivered)

Late Delivery Rate = 1 - [On-Time Delivery Rate]

Avg Delivery Delay (Late Orders Only) =
CALCULATE(
    AVERAGE(Fact_OrderItems[delivery_delay_days]),
    Fact_OrderItems[is_late_delivery] = 1
)
```

### Customer Satisfaction
```dax
Avg Review Score =
VAR OrderScores =
    SUMMARIZE(Fact_OrderItems, Fact_OrderItems[order_id],
        "Score", MAX(Fact_OrderItems[review_score]))
RETURN AVERAGEX(FILTER(OrderScores, NOT ISBLANK([Score])), [Score])

% Negative Reviews (1-2 Stars) =
VAR OrderScores =
    SUMMARIZE(Fact_OrderItems, Fact_OrderItems[order_id],
        "Score", MAX(Fact_OrderItems[review_score]))
VAR Reviewed = FILTER(OrderScores, NOT ISBLANK([Score]))
RETURN DIVIDE(COUNTROWS(FILTER(Reviewed, [Score] <= 2)), COUNTROWS(Reviewed))

% Positive Reviews (4-5 Stars) =
VAR OrderScores =
    SUMMARIZE(Fact_OrderItems, Fact_OrderItems[order_id],
        "Score", MAX(Fact_OrderItems[review_score]))
VAR Reviewed = FILTER(OrderScores, NOT ISBLANK([Score]))
RETURN DIVIDE(COUNTROWS(FILTER(Reviewed, [Score] >= 4)), COUNTROWS(Reviewed))

Review Score Drop When Late =
VAR OnTimeScore = CALCULATE([Avg Review Score], Fact_OrderItems[is_late_delivery] = 0)
VAR LateScore   = CALCULATE([Avg Review Score], Fact_OrderItems[is_late_delivery] = 1)
RETURN OnTimeScore - LateScore
```

### Customer Retention & CLV
```dax
Repeat Customer Rate =
VAR CustOrders =
    SUMMARIZE(Fact_OrderItems, Dim_Customers[customer_unique_id],
        "Orders", DISTINCTCOUNT(Fact_OrderItems[order_id]))
RETURN DIVIDE(COUNTROWS(FILTER(CustOrders, [Orders] > 1)), COUNTROWS(CustOrders))

Avg Historical CLV =
VAR CustTotals =
    SUMMARIZE(Fact_OrderItems, Dim_Customers[customer_unique_id],
        "Total", SUM(Fact_OrderItems[item_total_value]))
RETURN AVERAGEX(CustTotals, [Total])

Top 10% Customer Revenue Share =
VAR CustTotals =
    SUMMARIZE(Fact_OrderItems, Dim_Customers[customer_unique_id],
        "Total", SUM(Fact_OrderItems[item_total_value]))
VAR N = COUNTROWS(CustTotals)
VAR Top10PctCount = ROUNDUP(N * 0.1, 0)
VAR Top10Rev = SUMX(TOPN(Top10PctCount, CustTotals, [Total], DESC), [Total])
RETURN DIVIDE(Top10Rev, SUMX(CustTotals, [Total]))
```

### Sellers
```dax
Underperforming Sellers =
VAR OverallAvg = [Avg Review Score]
VAR SellerStats =
    SUMMARIZE(Fact_OrderItems, Fact_OrderItems[seller_id],
        "Orders", DISTINCTCOUNT(Fact_OrderItems[order_id]),
        "AvgReview", AVERAGE(Fact_OrderItems[review_score]))
RETURN COUNTROWS(FILTER(SellerStats, [Orders] >= 10 && [AvgReview] < OverallAvg - 0.5))
```

### Time Intelligence (requires `Dim_Date` marked as a Date Table)
```dax
GMV MoM Growth % =
VAR CurrentGMV = [Total GMV]
VAR PreviousGMV = CALCULATE([Total GMV], DATEADD(Dim_Date[Date], -1, MONTH))
RETURN DIVIDE(CurrentGMV - PreviousGMV, PreviousGMV)

GMV Same Period Last Year = CALCULATE([Total GMV], SAMEPERIODLASTYEAR(Dim_Date[Date]))

Rolling 3-Month Avg GMV =
CALCULATE([Total GMV], DATESINPERIOD(Dim_Date[Date], MAX(Dim_Date[Date]), -3, MONTH)) / 3
```

---

## 4. Slicers & Filters

**Global slicers** (add once, then sync across all 4 main pages):

| Slicer | Field | Visual type | Notes |
|---|---|---|---|
| Date Range | `Dim_Date[Date]` | Between (slider) | |
| Customer State | `Dim_Customers[customer_state]` | Dropdown, multi-select | |
| Product Category | `Dim_Products[product_category_name_english]` | Dropdown, searchable | |

To sync: build the 3 slicers on Page 1 → **View → Sync Slicers** → tick
Page 2, 3, 4 for each slicer (leave drill-through pages **unsynced** so
they keep full context when reached from a filtered state).

**Page-specific slicers:**
- Page 2: `Fact_OrderItems[Delivery Status]` (the calculated column from
  Section 2) as a set of slicer buttons — On Time / Late / Not Delivered.
- Page 4: `Dim_Sellers[seller_state]` dropdown.

---

## 5. Page Layouts

All 4 main pages share one page size (**1280 × 720px**, set in
**Format page → Canvas settings**) and the same header structure, so build
the header once and duplicate the page (**right-click page tab → Duplicate
page**) rather than rebuilding it four times.

**Shared header (every page, y = 0-170):**

| Element | x | y | w | h |
|---|---|---|---|---|
| Nav buttons (4, page actions) | 20 | 14 | 1240 × 40 total (4 × ~300) | 36 |
| Page title text box | 20 | 66 | 500 | 30 |
| Page subtitle text box | 20 | 98 | 600 | 20 |
| KPI card row (4-5 cards) | 20 | 128 | (1240 / N cards, ~16px gaps) | 100 |

### Page 1 — Executive Overview (content below the header, y > 240)
| Visual | x | y | w | h | Fields |
|---|---|---|---|---|---|
| Line chart | 20 | 240 | 800 | 230 | Axis `Dim_Date[YearMonth]`, Value `[Total GMV]` |
| Horizontal bar | 832 | 240 | 428 | 230 | Axis `Dim_Products[product_category_name_english]` (Top N = 6 by `[Total GMV]`), Value `[Total GMV]` |
| Donut chart | 20 | 482 | 428 | 220 | Legend `Fact_OrderItems[dominant_payment_type]`, Value `[Total Orders]` |

### Page 2 — Logistics & Delivery
| Visual | x | y | w | h | Fields |
|---|---|---|---|---|---|
| Table | 20 | 240 | 620 | 300 | `customer_state`, `[Total GMV]`, `[Late Delivery Rate]`, `[Avg Review Score]` — sort by GMV desc |
| Bar chart | 660 | 240 | 600 | 300 | Axis `customer_state`, Value `[Total GMV]` |
| Donut chart | 20 | 552 | 300 | 150 | Legend = `Delivery Status` calculated column, Value `[Total Orders]` |
| Map (optional) | 340 | 552 | 920 | 150 | Location `customer_state`, Size `[Total GMV]`, Color saturation `[Late Delivery Rate]` |

### Page 3 — Customer & Retention
| Visual | x | y | w | h | Fields |
|---|---|---|---|---|---|
| Donut chart | 20 | 240 | 480 | 320 | Legend `Dim_CustomerSegments[segment]`, Value = count of `customer_unique_id` |
| Text box ("What This Means") | 520 | 240 | 740 | 320 | Static narrative, mirrors `images/dashboard/03_customer_retention.png` |

### Page 4 — Seller & Category Performance
| Visual | x | y | w | h | Fields |
|---|---|---|---|---|---|
| Table (Top Sellers) | 20 | 240 | 610 | 320 | `seller_id`, `[Total GMV]`, `[Total Orders]`, `[Avg Review Score]` — Top 10 by GMV |
| Table (Flagged Sellers) | 650 | 240 | 610 | 320 | Same fields, filtered where seller is in the underperformer set (Section 6, Visual-level filter using a measure > 0 trick, or pre-filter via the drill-through page instead) |

---

## 6. Conditional Formatting (exact rules, matches the mockup)

| Visual | Column | Rule |
|---|---|---|
| Page 2 state table | `[Late Delivery Rate]` | Background color: red `#F96167` if **> 8%**, green `#0F9D58` if **≤ 8%** (Format → Conditional formatting → Background color → Rules) |
| Page 2 / Page 4 tables | `[Avg Review Score]` | Font color: green `#0F9D58` if **≥ 3.8**, red `#F96167` if **< 3.8** |
| Page 4 flagged table | row background | Apply a light red background (`#F9616715`) to the whole table via a background rule on any numeric column, since every row is already pre-filtered to underperformers |

---

## 7. Drill-Through Pages

### Drill-through Page A — "Seller Detail"
Triggered from: Page 4 seller tables (right-click a row → Drill through).
**Drill-through filters well:** `Fact_OrderItems[seller_id]`.

| Visual | Fields |
|---|---|
| KPI cards (x4) | This seller's `[Total GMV]`, `[Total Orders]`, `[Avg Review Score]`, `[Late Delivery Rate]` (all auto-filtered by the drill-through context) |
| Line chart | Axis `Dim_Date[YearMonth]`, Value `[Total GMV]` — this seller's own trend |
| Bar chart | Axis `Dim_Products[product_category_name_english]`, Value `[Total GMV]` — this seller's category mix |
| Table | Order-level detail: `order_id`, `Order Value Tier`, `Review Sentiment`, `Delivery Status` |
| Back button | Auto-added by Power BI when you enable drill-through on the page |

### Drill-through Page B — "Category Detail"
Triggered from: Page 1's category bar chart.
**Drill-through filters well:** `Dim_Products[product_category_name_english]`.

| Visual | Fields |
|---|---|
| KPI cards (x3) | Category `[Total GMV]`, `[Total Orders]`, `[Avg Review Score]` |
| Line chart | This category's monthly trend |
| Table | Top 10 sellers within this category by `[Total GMV]` |
| Bar chart | Revenue by `customer_state` for this category only |

---

## 8. Bookmarks

Build these after all 4 pages exist (**View → Bookmarks pane → Add**):

| Bookmark | Captures | Bound to |
|---|---|---|
| `Nav_ExecOverview`, `Nav_Logistics`, `Nav_Customer`, `Nav_Seller` | Each page's default view | The 4 nav buttons in the header (Action → Bookmark, or simpler: Action → Page navigation, which doesn't need a bookmark at all) |
| `Reset_Filters` | All slicers in their default/unfiltered state | A small "Reset" icon button, top-right of the header, on every page |
| `Late_Deliveries_Focus` (Page 2) | `Delivery Status` slicer set to "Delivered Late" only | A "Show Late Only" toggle button near the Page 2 header |
| `Underperformers_Only` (Page 4) | Flagged-sellers table visible, top-sellers table collapsed/hidden via bookmark's "selected visuals" option | A "Focus: Underperformers" toggle button |

For each bookmark: set it up (apply the filter/state you want), then in
the Bookmarks pane, click the **"..."** next to the bookmark → uncheck
**Data** if you only want it to control visibility, not re-filter — most
of these should keep both **Data** and **Display** checked.

---

## 9. Navigation

4 rectangle buttons in the header (**Insert → Buttons → Blank**), styled
to match the tab bar in `images/dashboard/*.png`:
- Active-page tab: fill `rgba(255,255,255,0.14)`, text white, bold
- Inactive tabs: transparent fill, text `#B9C2E8`
- Each button → **Format → Action → ON → Type: Page navigation → Destination: [target page]**

---

## 10. Theme & Formatting Guidelines

**View → Themes → Browse for themes**, or **Customize current theme → paste in code**:
```json
{
  "name": "Olist Executive",
  "dataColors": ["#1E2761", "#028090", "#F0A202", "#F96167", "#9AA5C9", "#0F9D58"],
  "background": "#FFFFFF",
  "foreground": "#1A1A2E",
  "tableAccent": "#1E2761"
}
```
Page background `#F4F5FA`, all cards white with 8px rounded corners and a
subtle shadow (set once, then **Format Painter** to every other visual).
Font: Segoe UI throughout (Power BI's default — matches the mockup exactly).

**Number format strings** (Format → Data → Display units / Format code):

| Measure | Card format | Table format |
|---|---|---|
| `[Total GMV]`, revenue measures | `"R$"#,##0.0,,"M"` | `"R$"#,##0` |
| `[Average Order Value]`, CLV measures | `"R$"#,##0.00` | same |
| `[On-Time Delivery Rate]`, all `%` measures | `0.0%` | `0.0%` |
| `[Avg Review Score]` | `0.00" / 5"` | `0.00` |
| `[Total Orders]`, `[Total Customers]`, counts | `#,##0` | `#,##0` |

---

## 11. Mobile Layout

**View → Mobile layout** per page: stack the KPI cards into a single
column first, then the two highest-priority visuals. Drop tables on
mobile — unreadable at that width — and substitute a List/Card visual
instead.

---

## 12. Build Checklist & Time Estimate

- [ ] Import 5 (or 6, with the segments table) CSVs — **15 min**
- [ ] Build relationships, mark Dim_Date as date table — **10 min**
- [ ] Add calculated columns (Section 2) — **10 min**
- [ ] Build `_Measures` table, add all DAX measures (Section 3) — **25 min**
- [ ] Add global + page slicers, sync across pages (Section 4) — **10 min**
- [ ] Build Page 1-4 visuals to the layout spec (Section 5) — **70-90 min**
- [ ] Conditional formatting (Section 6) — **10 min**
- [ ] Build 2 drill-through pages (Section 7) — **25 min**
- [ ] Bookmarks + nav buttons (Section 8-9) — **20 min**
- [ ] Theme + number formats (Section 10) — **15 min**
- [ ] Mobile layout pass (Section 11) — **10 min**

**Total: ~3.5-4 hours** for a first build. Budget a full sitting.
