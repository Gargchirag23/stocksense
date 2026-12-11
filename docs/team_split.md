# Team Split – 4 members

Every member owns one part, builds or polishes it, and must be able to **explain it in the viva without notes**. Everyone should still understand the whole project at a basic level (see "Everyone must know" at the bottom).

| | Member 1 | Member 2 | Member 3 | Member 4 |
|---|---|---|---|---|
| **Role** | ER + Normalization | Schema + Queries | Triggers, Procedures + Insights | Frontend + Backend |
| **Owns files** | `docs/er-diagram.md`, `docs/normalization.md` | `sql/01_schema.sql`, `sql/03_views.sql`, `sql/06_queries.sql` | `sql/04_triggers.sql`, `sql/05_procedures.sql`, `docs/insights.md`, `tools/generate_seed.py`, `sql/02_seed.sql` | `app.py`, `db.py`, `report_queries.py`, `templates/`, `static/`, `README.md` |
| **Report chapters** | 3 (ER), 5 (Normalization) | 4 (Schema), 7 (Queries) | 6.1–6.2, 8 (Insights), 9 (Testing) | 2, 6.3–6.4, 10 (Screenshots) |
| **Demo in viva** | Draw/show the ER diagram; walk UNF → BCNF | Run Q03, Q05, Q09, Q14, Q18 from the Reports page with Show SQL | New Sale with insufficient stock (rollback), Mark PO Received, show `SHOW TRIGGERS` | Start the app, tour all 6 pages, show a parameterized query in `db.py` |

---

### Member 1 – ER Model & Normalization
**Must explain:**
- The 12 entities: strong vs weak (`so_item`, `po_item`) vs associative (`stock`, `product_supplier`)
- Cardinality (1:N, M:N) and total vs partial participation, using real examples
- Mapping rules, especially M:N → junction table with a composite PK
- The anomalies in the sales register; the FDs; partial vs transitive dependency; why each table is in BCNF
- Why `total_amount` isn't stored but `unit_price` is

**Likely questions:** viva Q2, Q3, Q10–Q15.

### Member 2 – Schema, Views & Queries
**Must explain:**
- Every constraint type in `01_schema.sql`, and ON DELETE CASCADE vs RESTRICT (with the product-delete demo)
- Why each index exists; that InnoDB auto-indexes PK/FK/UNIQUE
- Each view and what it hides; that a view stores no data
- Joins (inner/left/self), subqueries (IN, NOT IN, correlated, EXISTS, derived table), GROUP BY vs HAVING, CTE and window functions (RANK, running SUM, LAG)

**Likely questions:** viva Q4–Q9, Q16–Q21, Q25.

### Member 3 – Triggers, Procedures, Transactions & Insights
**Must explain:**
- BEFORE vs AFTER triggers, `NEW`/`OLD`, `SIGNAL SQLSTATE '45000'`
- The upsert `INSERT … ON DUPLICATE KEY UPDATE` in the PO trigger
- `place_sales_order`: IN/OUT params, JSON item list, WHILE loop, `START TRANSACTION`, EXIT HANDLER → ROLLBACK → RESIGNAL
- ACID using our sale example; why the seed is loaded *before* the triggers
- How the sample data was generated (simulation), plus all 10 insights with their numbers and the query behind each

**Likely questions:** viva Q22–Q24; "how did you get this number?" for any insight.

### Member 4 – Web App (Flask + Bootstrap + Chart.js)
**Must explain:**
- Request flow: browser → Flask route → `db.py` → MySQL → rows → Jinja template → HTML
- Parameterized queries (`%s`) and why they prevent SQL injection
- How the app calls a stored procedure (`cursor.callproc`) and reads the OUT parameter
- How MySQL errors (1644 SIGNAL, 1451 FK, 1062 duplicate, 3819 CHECK) become friendly messages (`db_error_message`)
- How dashboard data is passed to Chart.js (`tojson`); why Bootstrap/Chart.js are bundled locally
- How the Reports page reads `06_queries.sql` so the shown SQL is exactly what ran

**Likely questions:** "Where is the SQL for this page?", "What if someone types `' OR 1=1 --` in search?", "Why no ORM?"

---

## Everyone must know (examiners often ask anyone)
1. What the business is and what problem StockSense solves (2 sentences)
2. The 12 table names and how a sale flows: `sales_order` → `so_item` → trigger → `stock` + `stock_movement`
3. What a PK, FK, view, trigger and transaction are (one line each)
4. Three headline insights: **December peak ₹5.14 L**, **Ludhiana 14% on-time**, **₹2.77 L dead stock**
5. How to run the project (README steps)

## Suggested timeline (2 weeks)
| Days | Work |
|---|---|
| 1–2 | All: understand the business; M1 drafts the ER diagram, team reviews |
| 3–4 | M1 normalization; M2 schema; M3 seed data |
| 5–7 | M2 views + queries; M3 triggers + procedures; M4 Flask skeleton + Products CRUD |
| 8–10 | M3 insights; M4 Sales, PO, Low Stock, Reports pages + dashboard |
| 11–12 | All: test cases, screenshots, report chapters |
| 13–14 | Mock viva: each member questions another member on their part |
