# 4. Business Insights from the Data

All numbers below come from running `sql/06_queries.sql` and the views in `sql/03_views.sql` on the seed data (1-Dec-2024 to 28-Nov-2026: 875 sales orders, 2,824 order lines, 346 purchase orders, 4 warehouses, 45 shops). Each insight cites the query that produced it. You can re-run any of them live on the **Reports** page of the web app.

> Amounts are in Indian format (₹1,00,000 = 1 lakh).

---

### Insight 1 — ₹67.37 lakh of sales in two years, growing 28.8%
- Total revenue **₹67,36,788** over 24 months, gross profit **₹14,16,488** (21.0%).
- Year 1 (Dec-24 to Nov-25): **₹29,43,876**. Year 2 (Dec-25 to Nov-26): **₹37,92,912**, which is **28.8% more**.
- 875 orders, average order value **₹7,699**.
- Elastic & Tapes doubled (+109%) and Embroidery Thread grew 61%; Bamboo socks are new in year 2.
- **Source:** Q19 (running revenue), Q29 (CTE: year-over-year by category), `v_monthly_sales`, `v_order_totals`.

### Insight 2 — Winter decides the year: December is the peak, and woollens sell almost only in Nov–Jan
- **Peak month: December 2025 (₹5,13,688)**, followed by January 2026 (₹4,98,829). In year 1 December was also the peak (₹4,03,918).
- Revenue **falls about 42% every February** as winter ends, and jumps in October for the festive season (+109% in 2025, +36% in 2026).
- **75% of woollen and thermal sock revenue** comes in November, December and January.
- **Action:** place woollen POs in September, before the October upswing.
- **Source:** Q20 (LAG month-over-month growth), Q19, `v_monthly_sales`.

### Insight 3 — Cotton Socks bring the most revenue, but Embroidery Thread earns the best margin
| Category | Revenue | Share | Margin |
|---|---|---|---|
| Cotton Socks | ₹20,25,906 | **30.1%** | 18.8% (lowest) |
| Woollen & Thermal Socks | ₹13,69,245 | 20.3% | 22.9% |
| Sewing Thread | ₹6,74,072 | 10.0% | 20.1% |
| Embroidery Thread | ₹5,00,286 | 7.4% | **24.8% (highest)** |
- Cotton socks are the volume driver (5,857 dozen sold) but have the thinnest margin. Embroidery thread is small but the most profitable per rupee, so it is worth promoting to tailoring shops.
- **Source:** Q12 (GROUP BY category + scalar subquery for share).

### Insight 4 — Top revenue products: Cotton Ankle Socks Black leads, three winter items in the top 7
| Rank | Product | Orders | Revenue |
|---|---|---|---|
| 1 | Cotton Ankle Socks Black | **178** (most orders) | **₹3,65,068** |
| 2 | Thermal Socks Grey | 67 | ₹2,82,968 |
| 3 | Cotton Formal Socks Black | 89 | ₹2,68,603 |
| 4 | Cotton Formal Socks Grey | 91 | ₹2,68,200 |
| 5 | Thermal Socks Black | 55 | ₹2,51,060 |
- Thermal Grey is second even though it sells in only three months of the year.
- **Source:** Q13 (top 10), Q18 (RANK() within category), Q36 (ROW_NUMBER: top 3 per warehouse).

### Insight 5 — Ludhiana Woollen Mills is the unreliable supplier, and it supplies our peak-season stock
| Supplier | POs received | On-time % | Worst delay |
|---|---|---|---|
| **Ludhiana Woollen Mills** | 22 | **13.6%** | **14 days** |
| Panipat Wool Traders | 14 | 64.3% | 9 days |
| Surat Synthetic Yarns | 39 | 71.8% | 5 days |
| Tiruppur Knitwear Exports | 85 | 94.1% | 2 days |
| Coimbatore Bamboo Textiles | 12 | 100% | 0 |
- Suppliers change: Panipat improved from 44% to 100% on time in year 2, while Surat fell from 80% to 67% (Q38).
- Three Ludhiana purchase orders are overdue right now, up to 16 days, just as winter demand peaks (Q25).
- **Action:** move more woollen orders to Panipat and Tiruppur, and order from Ludhiana earlier.
- **Source:** Q16, Q38, Q25, `v_supplier_performance`, Q10 (EXISTS: suppliers with any late delivery).

### Insight 6 — ₹2.77 lakh is dead stock, and 13 overstocked products hold over half of all stock value
| Product | Last sold | Qty | Value at cost |
|---|---|---|---|
| Compression Running Socks Blue | never | 125 | ₹1,12,500 |
| Silk Embroidery Thread Silver | never | 125 | ₹81,250 |
| Rainbow Toe Socks | never | 125 | ₹52,500 |
| Organic Cotton Socks White | never (new arrival) | 48 | ₹19,200 |
| Neon Ankle Socks | 25-Apr-2026 | 23 | ₹6,900 |
| Kids LED Light-up Socks | 24-Feb-2026 | 10 | ₹4,500 |
| **Total** | | | **₹2,76,850** |
- Q27 groups all products by stock health: 42 healthy, 5 low, 1 out of stock, and **13 overstocked worth ₹10.05 lakh**.
- Two discontinued lines still hold 120 units worth ₹16,020 (Q26).
- **Action:** clearance discount or bundle with fast movers. Stop re-ordering these items.
- **Source:** Q17 (CTE), Q03 (LEFT JOIN … IS NULL: never sold), Q26, Q27.

### Insight 7 — Three shops make 30% of the revenue
| Shop | City | Orders | Purchases |
|---|---|---|---|
| Sri Lakshmi Textiles | Bengaluru | 75 | **₹9,59,926** |
| Ganesh Hosiery | Bengaluru | 47 | ₹5,93,008 |
| Hubballi Vastra Bhandar | Hubballi | 40 | ₹4,73,790 |
- Together these three are **30.1% of all sales**, and the top 10 are 51.2%. That is a concentration risk.
- Five shops crossed ₹2 lakh in purchases (Q14); 3 are Gold, 26 Silver, 14 Bronze, and 2 have not ordered yet (Q30).
- **Source:** Q14 (HAVING > ₹2,00,000), Q30 (CASE tiers), Q37 (NTILE quartiles), Q11 (derived table).

### Insight 8 — Six items need re-ordering now (five already have a PO pending)
| Product | Stock | Reorder level | Suggested qty | Preferred supplier | PO pending |
|---|---|---|---|---|---|
| Cotton Ankle Socks White | **0** | 60 | 120 | Tiruppur Knitwear | yes |
| Kids LED Light-up Socks | 10 | 10 | 10 | Tiruppur Knitwear | **no** |
| Zari Thread Gold | 10 | 20 | 30 | Kolkata Thread House | yes |
| Cotton Sewing Thread White 40s | 21 | 50 | 79 | Erode Cotton Spinners | yes |
| Sports Ankle Socks White | 21 | 40 | 59 | Ahmedabad Sportswear | yes |
| Kids Cartoon Socks Assorted | 29 | 30 | 31 | Tiruppur Knitwear | yes |
- For five items the goods are ordered but have not arrived, so the job is to **chase the supplier**. The LED socks are a fad that has ended, so they should not be re-ordered at all.
- Q31 puts these, the overdue POs and the shops to call into one alerts list (22 rows) with UNION ALL.
- **Source:** `v_low_stock` (Low Stock page), Q04 (pending POs per supplier), Q31.

### Insight 9 — Customers buy colour pairs together, which suggests bundles
| Pair | Orders containing both |
|---|---|
| Cotton Ankle Socks White + Black | 75 |
| Cotton Sewing Thread White + Black | 68 |
| School Socks White + Navy | 50 |
| Cotton Formal Socks Black + Grey | 47 |
- **Action:** sell "White + Black" combo packs and keep these pairs together in the warehouse layout.
- **Source:** Q05 (SELF JOIN on so_item).

### Insight 10 — Ten shops have gone quiet, one was lost, and the new warehouse runs thin
- Ten shops have not ordered in the last 60 days (Q08), including two new shops that have never ordered. Raichur Hosiery bought in year 1 but not in year 2, while 5 shops started buying in year 2 (Q32).
- Bengaluru Central holds **57%** of all stock value (₹10.27 lakh). Mangaluru Coastal, opened in June 2026, keeps only 29 of the 63 products, about 10 units each.
- **Source:** Q08 (NOT IN), Q32 (IN / NOT IN + UNION), Q15 (MIN/MAX/AVG per warehouse).

---

## Summary table

| # | Insight | Key number | Query |
|---|---|---|---|
| 1 | Revenue, margin & growth | ₹67.37 L, 21.0%; year 2 +28.8% | Q19, Q29 |
| 2 | Peak month & seasonality | Dec ₹5.14 L; Feb about −42%; 75% woollens in Nov–Jan | Q20, Q19 |
| 3 | Best/worst category | Cotton 30.1% share / Embroidery 24.8% margin | Q12 |
| 4 | Top products | Cotton Ankle Black ₹3.65 L | Q13, Q18, Q36 |
| 5 | Late supplier | Ludhiana 13.6% on time, 14 days worst | Q16, Q38, Q25 |
| 6 | Dead stock | ₹2,76,850; overstock ₹10.05 L | Q17, Q27 |
| 7 | Top customers | Top 3 = 30.1% | Q14, Q30 |
| 8 | Reorder now | 6 items | v_low_stock, Q31 |
| 9 | Bought together | 75 orders | Q05 |
| 10 | Quiet / lost / new shops | 10 quiet, 1 lost, 5 new | Q08, Q32, Q15 |
