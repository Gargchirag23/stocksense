# Requirements Mapping

Where each faculty requirement is demonstrated: the file, the query or object, and the web page.

| # | Faculty requirement | Where it is (file → object) | Shown on web page | Explained in |
|---|---|---|---|---|
| 1 | **ER modelling** | `docs/er-diagram.md`: Mermaid ER diagram, 12 entities, 10 relationships, cardinality (1:N, M:N), total/partial participation, weak entities | — | er-diagram.md §1.2–1.3 |
| 1a | ER → relational mapping | `docs/er-diagram.md` §1.4 (M:N → `product_supplier`, `stock`, `po_item`, `so_item`) | Reports → Q06 | er-diagram.md §1.4 |
| 2 | **Normalization** | `docs/normalization.md`: UNF register, anomalies, 7 FDs, 1NF → 2NF → 3NF → BCNF, final tables = `01_schema.sql` | — | normalization.md |
| 3 | **SQL queries** | `sql/06_queries.sql` (20 numbered queries) | Reports page (dropdown + Show SQL) | each query's header comment |
| 3a | Inner join | Q01 (2 tables), Q02 (5 tables), Q06 (through junction table) | Reports → Q01, Q02, Q06 | |
| 3b | Left (outer) join | Q03 (products never sold), Q04 (suppliers incl. zero pending), Q17; views `v_current_stock`, `v_product_sales` | Reports → Q03, Q04 | |
| 3c | Self join | Q05 (products bought together: `so_item a JOIN so_item b`) | Reports → Q05 | |
| 3d | 3+ table join | Q02 (5 tables), Q05 (4), Q12 (3), Q15 (3) | Reports | |
| 3e | Subquery IN / NOT IN | Q07 (IN, 3 levels deep), Q08 (NOT IN) | Reports → Q07, Q08 | |
| 3f | Correlated subquery | Q09 (above category average); `v_low_stock` (preferred supplier) | Reports → Q09; Low Stock page | |
| 3g | EXISTS | Q10 (suppliers with a late delivery); `place_sales_order` (customer check) | Reports → Q10 | |
| 3h | Subquery in FROM (derived table) | Q11 | Reports → Q11 | |
| 3i | Scalar subquery in SELECT | Q09, Q12 (% share) | Reports → Q12 | |
| 4 | **Aggregation** | COUNT/SUM/AVG/MIN/MAX: Q12–Q16; GROUP BY + HAVING: Q05, Q14 | Dashboard KPIs; Reports → Q12–Q16 | |
| 4a | **Views** | `sql/03_views.sql`: `v_current_stock`, `v_low_stock` (view on view), `v_order_totals`, `v_monthly_sales`, `v_supplier_performance`, `v_product_sales` | Dashboard charts, Low Stock page, Reports → V1–V5 | |
| 5 | **Constraints** | `01_schema.sql`: PRIMARY KEY (simple + composite), FOREIGN KEY with ON DELETE RESTRICT / CASCADE and ON UPDATE CASCADE, NOT NULL, UNIQUE, CHECK (incl. GSTIN REGEXP), DEFAULT | Products page: duplicate SKU / price < cost / delete with history all show friendly errors | viva Q6–Q9 |
| 5a | **Triggers** | `04_triggers.sql`: `trg_so_item_check_stock` (BEFORE INSERT + SIGNAL), `trg_so_item_reduce_stock` (AFTER INSERT + audit log), `trg_po_before_receive` (BEFORE UPDATE), `trg_po_after_receive` (AFTER UPDATE, upsert stock) | New Sale (error + movement log), Purchase Orders → Mark Received | |
| 5b | **Stored procedures / function** | `05_procedures.sql`: `place_sales_order` (IN/OUT params, JSON, WHILE loop), `receive_purchase_order`, `fn_profit_margin()` | New Sale, Purchase Orders, Reports → Q01 (function) | |
| 5c | **Transactions (ACID)** | `place_sales_order`: START TRANSACTION … COMMIT, EXIT HANDLER → ROLLBACK + RESIGNAL | New Sale with one bad line → nothing saved | viva Q24 |
| 5d | **Indexes** | end of `01_schema.sql`: 6 secondary indexes incl. composite `(customer_id, order_date)` | — (try `EXPLAIN` on Q14) | viva Q25 |
| 6 | **Frontend + backend** | `app.py` (Flask, raw parameterized SQL), `db.py`, `templates/*.html` (Bootstrap 5 + Chart.js) | All 6 pages | README |
| 6a | Parameterized queries | every `query()/execute()` in `app.py` uses `%s` placeholders | Products search | db.py docstring |
| 7 | **Data analysis / insights** | `docs/insights.md`: 10 insights with numbers, each citing its query | Dashboard + Reports | insights.md |

## Quick verification commands (MySQL client)

```sql
USE stocksense;
SHOW TABLES;                                  -- 12 tables + 6 views
SHOW FULL TABLES WHERE Table_type = 'VIEW';
SHOW TRIGGERS;
SHOW PROCEDURE STATUS WHERE Db = 'stocksense';
SHOW FUNCTION STATUS  WHERE Db = 'stocksense';
SHOW INDEX FROM sales_order;
SELECT * FROM information_schema.CHECK_CONSTRAINTS WHERE CONSTRAINT_SCHEMA = 'stocksense';
```
