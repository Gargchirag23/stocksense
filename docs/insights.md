# 4. Business Insights from the Data

All numbers below come from running `sql/06_queries.sql` and the views in `sql/03_views.sql` on the seed data (1-Dec-2025 to 28-Nov-2026: 250 sales orders, 813 order lines, 88 purchase orders). Each insight cites the query that produced it. You can re-run any of them live on the **Reports** page of the web app.

> Amounts are in Indian format (₹1,00,000 = 1 lakh).

---

### Insight 1 — The business did ₹21.83 lakh of sales at a 21.9% gross margin
- Total revenue **₹21,83,002** over 12 months, gross profit **₹4,77,102** (21.9%).
- 250 orders, average order value **₹8,732**.
- **Source:** Q19 (cumulative revenue, last row), `v_monthly_sales`, `v_order_totals`.

### Insight 2 — Winter decides the year: December is the peak month, and woollens sell almost only in Nov–Jan
- **Peak month: December 2025 (₹3,02,205)**, followed by January (₹2,81,125). **Lowest: June 2026 (₹1,17,860)**, which is less than 40% of the peak.
- Revenue **fell 44.3% in February** as winter ended, then **rose 53.4% in October** (festive season) and another 18.6% in November.
- **78% of all woollen/thermal units** (614 of 789) sold in Nov, Dec and Jan. Between April and June they sold none at all.
- **Action:** place woollen POs in September, before the October upswing.
- **Source:** Q20 (LAG month-over-month growth), Q19, `v_monthly_sales`.

### Insight 3 — Cotton Socks bring the most revenue, but Embroidery Thread earns the best margin
| Category | Revenue | Share | Margin |
|---|---|---|---|
| Cotton Socks | ₹7,26,797 | **33.3%** | 19.7% (lowest) |
| Woollen & Thermal Socks | ₹5,94,102 | 27.2% | 23.9% |
| Sewing Thread | ₹2,23,223 | 10.2% | 20.9% |
| Embroidery Thread | ₹1,27,629 | 5.8% | **25.5% (highest)** |
- Cotton socks are the volume driver (2,005 dozen sold) but have the thinnest margin. Embroidery thread is small but the most profitable per rupee, so it is worth promoting to tailoring shops.
- **Source:** Q12 (GROUP BY category + scalar subquery for share).

### Insight 4 — Top revenue products: Thermal Socks Grey leads despite selling in only 3 months
| Rank | Product | Orders | Revenue |
|---|---|---|---|
| 1 | Thermal Socks Grey | 39 | **₹1,90,131** |
| 2 | Cotton Formal Socks Grey | 49 | ₹1,67,925 |
| 3 | Cotton Ankle Socks Black | **77** (most orders) | ₹1,58,373 |
| 4 | Cotton Formal Socks Black | 43 | ₹1,41,331 |
| 5 | Thermal Socks Black | 29 | ₹1,32,078 |
- The best seller in each category is: Thermal Socks Grey, Cotton Formal Socks Grey, School Socks Navy, Cotton Sewing Thread Black 40s, Zari Thread Gold, Spun Polyester Thread Black, Cushioned Sports Crew Socks Black.
- **Source:** Q13 (top 10), Q18 (RANK() within category).

### Insight 5 — Ludhiana Woollen Mills is the unreliable supplier, and it supplies our peak-season stock
| Supplier | POs received | On-time % | Avg delay | Worst delay |
|---|---|---|---|---|
| **Ludhiana Woollen Mills** | 5 | **40.0%** | **6.2 days** | **13 days** |
| Ahmedabad Sportswear Co. | 7 | 71.4% | 0.6 days | 3 days |
| Kolkata Thread House | 7 | 100% | 0 | 0 |
| Tiruppur Knitwear Exports | 28 | 92.9% | 0.1 days | 2 days |
- Ludhiana is the **only** supplier for 3 of the 5 woollen products (Woollen Socks Maroon, Knee-High Brown, Baby Booties), so a delay in December directly costs sales.
- **Action:** move Thermal Socks orders to the second source, Tiruppur Knitwear (5-day lead time, only 6% dearer), and find a second woollen supplier.
- **Source:** Q16, `v_supplier_performance`, Q10 (EXISTS: suppliers with any late delivery), Q06 (product → supplier list).

### Insight 6 — ₹2.79 lakh (27% of all stock value) is dead stock
| Product | Last sold | Qty (dozen/boxes) | Value at cost |
|---|---|---|---|
| Compression Running Socks Blue | never | 125 | ₹1,12,500 |
| Silk Embroidery Thread Silver | never | 125 | ₹81,250 |
| Rainbow Toe Socks | never | 125 | ₹52,500 |
| Neon Ankle Socks | 02-Mar-2026 | 109 | ₹32,700 |
| **Total** | | | **₹2,78,950** |
- That is **27.3% of the ₹10,22,220** total stock value, and none of it has moved in 6+ months.
- **Action:** clearance discount or bundle with fast movers. Stop re-ordering these four.
- **Source:** Q17 (CTE), Q03 (LEFT JOIN … IS NULL: never sold), `v_current_stock`.

### Insight 7 — Three shops make up almost half of the revenue
| Shop | City | Orders | Purchases |
|---|---|---|---|
| Sri Lakshmi Textiles | Bengaluru | 34 | **₹3,97,628** |
| Ganesh Hosiery | Bengaluru | 29 | ₹3,67,608 |
| Hubballi Vastra Bhandar | Hubballi | 23 | ₹2,62,033 |
- Together these three are **47.1% of all sales**, which is a concentration risk. Losing one would cut revenue by about 15%.
- Only 5 of 20 shops crossed ₹1 lakh in purchases. The same 5 have an average order value above the overall average (Ganesh Hosiery is highest at ₹12,676 per order).
- **Source:** Q14 (HAVING > ₹1,00,000), Q11 (derived table).

### Insight 8 — Five items need re-ordering now (and each already has a PO pending)
| Product | Stock | Reorder level | Suggested qty | Preferred supplier |
|---|---|---|---|---|
| Kids Cartoon Socks Assorted | **7** | 30 | 53 | Tiruppur Knitwear |
| Zari Thread Gold | **6** | 20 | 34 | Kolkata Thread House |
| Cotton Sewing Thread White 40s | 25 | 50 | 75 | Erode Cotton Spinners |
| Cotton Ankle Socks White | 35 | 60 | 85 | Tiruppur Knitwear |
| Sports Ankle Socks White | 38 | 40 | 42 | Ahmedabad Sportswear |
- Each of these has `pending_po_count = 1`. The goods are ordered but haven't arrived, so the job is to **chase the supplier**, not raise a new PO.
- **Source:** `v_low_stock` (Low Stock page), Q04 (pending POs per supplier).

### Insight 9 — Customers buy colour pairs together, which suggests bundles
| Pair | Orders containing both |
|---|---|
| Cotton Ankle Socks White + Black | 30 |
| Cotton Formal Socks Black + Grey | 29 |
| Cotton Sewing Thread White + Black | 27 |
| School Socks White + Navy | 24 |
- **Action:** sell "White + Black" combo packs and keep these pairs together in the warehouse layout.
- **Source:** Q05 (SELF JOIN on so_item).

### Insight 10 — Three shops have gone quiet, and Mysuru warehouse runs thin
- **Tumakuru Cloth Emporium, Kolar Fancy Store and Gadag Tailor Needs** have not ordered in the last 60 days, so the sales team should call them.
- Bengaluru Central holds **55%** of all stock (₹5,62,050). Mysuru South averages only **13.3 units per product**, and some lines are at 0.
- **Source:** Q08 (NOT IN), Q15 (MIN/MAX/AVG per warehouse).

---

## Summary table

| # | Insight | Key number | Query |
|---|---|---|---|
| 1 | Annual revenue & margin | ₹21.83 L, 21.9% | Q19, v_monthly_sales |
| 2 | Peak month & seasonality | Dec ₹3.02 L; Feb −44.3%; 78% woollens in Nov–Jan | Q20, Q19 |
| 3 | Best/worst category | Cotton 33.3% share / Embroidery 25.5% margin | Q12 |
| 4 | Top products | Thermal Grey ₹1.90 L | Q13, Q18 |
| 5 | Late supplier | Ludhiana 40% on time, 6.2 days late | Q16, Q10, Q06 |
| 6 | Dead stock | ₹2,78,950 (27.3%) | Q17, Q03 |
| 7 | Top customers | Top 3 = 47.1% | Q14, Q11 |
| 8 | Reorder now | 5 items | v_low_stock, Q04 |
| 9 | Bought together | 30 orders | Q05 |
| 10 | Inactive shops / thin warehouse | 3 shops; Mysuru 13.3 avg | Q08, Q15 |
