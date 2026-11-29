# Viva Questions – with short answers and examples from StockSense

## A. Basics & Keys

**1. What is a DBMS, and why not just use Excel?**
Software that stores data in an organised way and controls access to it. Unlike a spreadsheet it gives integrity constraints, concurrent multi-user access, transactions (ACID), security, and a query language (SQL). Our original "sales register" Excel had update/insert/delete anomalies (see normalization.md).

**2. What is a primary key? A candidate key? A super key?**
- *Super key*: any set of columns that uniquely identifies a row, e.g. `(product_id, name)`.
- *Candidate key*: a **minimal** super key. `product` has two: `product_id` and `sku`.
- *Primary key*: the candidate key we choose (`product_id`). The others become *alternate keys* (`sku UNIQUE`).

**3. What is a composite key? Give an example.**
A key made of 2+ columns. `stock(product_id, warehouse_id)`: neither column alone is unique, but the pair is.

**4. What is a foreign key?**
A column that refers to the primary key of another table, which enforces *referential integrity*. `sales_order.customer_id → customer.customer_id`: you cannot create an order for a customer who doesn't exist.

**5. Surrogate vs natural key: why use `product_id` when `sku` is already unique?**
A surrogate key (`product_id`, AUTO_INCREMENT) is short, never changes, and is fast to join on. A natural key (SKU, GSTIN) can change or be mistyped. We keep the natural keys as UNIQUE.

## B. Constraints

**6. Which constraints did you use?**
PRIMARY KEY, FOREIGN KEY, NOT NULL, UNIQUE, CHECK and DEFAULT, all in `01_schema.sql`. Examples: `CHECK (selling_price >= cost_price)`, `CHECK (quantity >= 0)` on stock, a GSTIN format check with `REGEXP_LIKE`, and `DEFAULT 'PENDING'` for PO status.

**7. What is the difference between ON DELETE CASCADE and RESTRICT?**
- `CASCADE`: deleting the parent deletes the children too. Deleting a sales order deletes its `so_item` lines.
- `RESTRICT`: the delete is refused while children exist. You can't delete a product that appears in `so_item`, which protects sales history. (Try it on the Products page.)

**8. Can a UNIQUE column contain NULL?**
Yes, and in MySQL several NULLs are allowed. `customer.gstin` is UNIQUE but NULL for small unregistered shops.

**9. What happens when a CHECK constraint fails?**
MySQL 8 rejects the statement with error 3819. E.g. setting a stock quantity to −5 gives `Check constraint 'chk_stock_qty' is violated`. (MySQL only enforces CHECK from version 8.0.16 onwards.)

## C. ER & Normalization

**10. How is an M:N relationship converted into tables?**
Create a junction table whose PK is the two foreign keys together, plus any relationship attributes. Product–Supplier became `product_supplier(product_id, supplier_id, supply_price, lead_time_days)`.

**11. What is a weak entity? Do you have one?**
An entity that can't be identified without its owner. `so_item` is identified by `(so_id, product_id)` and has no meaning without its sales order, so it uses `ON DELETE CASCADE`.

**12. What are insert, update and delete anomalies?**
- Insert: you can't add a new shop without inventing an order.
- Update: a shop's phone stored in 30 rows gets changed in only 29.
- Delete: deleting the only order of a shop loses the shop's details.

All three appear in our unnormalized sales register.

**13. Explain 1NF, 2NF, 3NF and BCNF in one line each.**
- 1NF: atomic values, no repeating groups.
- 2NF: 1NF and no partial dependency on part of a composite key.
- 3NF: 2NF and no transitive dependency (non-key → non-key).
- BCNF: every determinant is a candidate key.

**14. Why is there no `total_amount` column in `sales_order`?**
It is derived from `SUM(quantity × unit_price)` of its lines. Storing it would be redundant and could go out of sync. The view `v_order_totals` computes it.

**15. Isn't storing `unit_price` in `so_item` redundant?**
No. It is the price *charged on that day*, a different fact from today's list price. In our data prices rose 3% on 1-Jul-2026, so old orders keep their old prices.

## D. Queries

**16. Join vs subquery: when do you use which?**
A join combines columns from several tables into one result (Q02). A subquery answers a question that is then used as a filter or value (Q08: "customers NOT IN recent buyers"). Many queries can be written both ways. Joins are usually faster, while subqueries can be easier to read. A *correlated* subquery (Q09) runs once per outer row.

**17. IN vs EXISTS?**
`IN` compares a value against a list returned by the subquery (Q07). `EXISTS` only checks whether *any* row exists and stops at the first match (Q10), which is often faster for large tables. **Watch out:** `NOT IN` returns nothing if the subquery contains a NULL.

**18. WHERE vs HAVING?**
WHERE filters **rows before** grouping. HAVING filters **groups after** GROUP BY and can use aggregates. Q14: `HAVING SUM(quantity*unit_price) > 100000` couldn't be written in WHERE.

**19. What is a LEFT JOIN, and how do you find "products never sold"?**
A LEFT JOIN keeps every row from the left table, with NULLs where there is no match. Q03: `product LEFT JOIN so_item … WHERE so_item.product_id IS NULL` returns 3 products.

**20. What is a window function? How is it different from GROUP BY?**
It computes over a set of rows *without collapsing them*. Q18 uses `RANK() OVER (PARTITION BY category …)`, Q19 a running total with `SUM() OVER (ORDER BY month)`, and Q20 `LAG()` for the previous month's revenue. GROUP BY gives one row per group, while window functions keep every row.

## E. Views, Triggers, Procedures

**21. What is a view? Does it store data?**
A saved SELECT that acts like a virtual table. It stores **no data** and is re-run on every query. It simplifies complex joins (`v_low_stock` is built on `v_current_stock`) and can hide columns for security.

**22. Trigger vs stored procedure?**
| Trigger | Stored procedure |
|---|---|
| Runs **automatically** on INSERT/UPDATE/DELETE | Runs only when **called** (`CALL place_sales_order(...)`) |
| No parameters; uses `NEW` / `OLD` | IN / OUT / INOUT parameters |
| e.g. `trg_so_item_reduce_stock` | e.g. `place_sales_order` |
| Can't contain COMMIT/ROLLBACK | Can control transactions |

**23. What does SIGNAL do in your trigger?**
It raises a user-defined error (`SQLSTATE '45000'`), which aborts the INSERT. Our trigger raises *"Insufficient stock for "Zari Thread Gold": available 6, requested 50"*, and Flask shows it in a red alert.

## F. Transactions & Indexes

**24. What is ACID? Show it in your project.**
- **Atomicity:** `place_sales_order` saves the header and all lines or none of them. If line 2 fails, the EXIT HANDLER does `ROLLBACK`.
- **Consistency:** constraints and triggers keep stock ≥ 0 and FKs valid.
- **Isolation:** concurrent sales don't see each other's half-finished work (InnoDB default is REPEATABLE READ).
- **Durability:** after `COMMIT` the order survives a crash (InnoDB redo log).

Side effect to mention: a rolled-back insert still uses up its AUTO_INCREMENT value, so ids can have gaps.

**25. What is an index? Why not index every column?**
A B+-tree structure that finds rows without scanning the whole table, like the index of a book. We index `sales_order(order_date)` for monthly reports, and use a composite `(customer_id, order_date)` for a customer's history. InnoDB auto-indexes PKs, UNIQUE columns and FKs. More indexes slow down INSERT/UPDATE and use space, so we only index columns that are often searched, joined or sorted. Check with `EXPLAIN SELECT …`.

---

### Bonus quick-fire
- *DDL vs DML?* DDL defines structure (CREATE, ALTER, DROP); DML changes data (INSERT, UPDATE, DELETE, SELECT).
- *DELETE vs TRUNCATE vs DROP?* DELETE removes chosen rows (can roll back, fires triggers); TRUNCATE removes all rows fast; DROP removes the table itself.
- *Why parameterized queries?* They prevent **SQL injection**: values are sent separately from the SQL text (`%s` in `db.py`).
- *What is a CTE?* A named temporary result (`WITH last_sale AS (...)`, Q17) that makes long queries readable.
