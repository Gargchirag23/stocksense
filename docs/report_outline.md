# Project Report – Chapter Outline

**Title:** StockSense – Inventory & Supply Chain Analytics
**Course:** Database Management Systems (DBMS) – Micro Project, B.Tech CSE, BMS College of Engineering
**Suggested length:** 25–35 pages. Each bullet lists what to write and which project file to copy from.

---

### Front matter
- Title page (college logo, project title, team names + USNs, guide / Lab Batch In-charge, academic year)
- Certificate · Declaration · Acknowledgement
- Table of contents · List of figures · List of tables

### Abstract (½ page)
A small Bengaluru wholesaler of socks and threads manages stock across 4 warehouses, 10 suppliers and 45 retail shops on paper or in spreadsheets, which leads to stock-outs, dead stock and no view of supplier reliability. StockSense is a normalized MySQL 8 database (12 tables, 6 views, 4 triggers, 2 procedures, 1 function) with a Flask web interface, loaded with 24 months of realistic data. Analysis of that data with 39 queries found that sales grew 28.8% in the second year, December is the peak month (₹5.14 lakh), one supplier delivers on time only 14% of the time, ₹2.77 lakh of stock is dead, and 3 shops make up 30% of revenue.

### Chapter 1 – Introduction
1.1 Background: wholesale distribution of hosiery and threads in Karnataka
1.2 **Problem statement**: no single source of truth for stock; manual re-ordering; no insight into suppliers, seasonality or slow-moving items
1.3 **Objectives**
  1. Design an ER model and convert it to a normalized (3NF/BCNF) schema
  2. Enforce business rules with constraints, triggers and transactions
  3. Build a simple web app for daily operations (products, sales, purchases)
  4. Analyse stored data with SQL (joins, subqueries, aggregation, window functions) to give business insights
1.4 Scope and limitations (single business, no login, no billing/GST invoice)

### Chapter 2 – Requirements & Tools
2.1 Functional requirements (the 6 pages)
2.2 Non-functional requirements (integrity, simplicity, runs offline)
2.3 Hardware / software: MySQL 8, Python 3, Flask, mysql-connector-python, Bootstrap 5, Chart.js

### Chapter 3 – ER Model  ← `docs/er-diagram.md`
3.1 Entities and attributes (table)
3.2 **ER diagram** (figure: export the Mermaid diagram from mermaid.live as PNG)
3.3 Relationships, cardinality and participation
3.4 Mapping ER → relational schema (worked example: M:N → `product_supplier`)

### Chapter 4 – Schema Design  ← `sql/01_schema.sql`
4.1 Relational schema (list of 12 tables with PK/FK)
4.2 Constraints table (PK, FK + ON DELETE rules, UNIQUE, CHECK, DEFAULT)
4.3 Indexes and why each was chosen

### Chapter 5 – Normalization  ← `docs/normalization.md`
5.1 Unnormalized sales register and its anomalies
5.2 Functional dependencies
5.3 1NF → 2NF → 3NF → BCNF (tables after each step)
5.4 Final schema matches the implementation

### Chapter 6 – Implementation
6.1 Database objects
  - Views (`03_views.sql`)
  - Triggers (`04_triggers.sql`) with a flow diagram: sale → check stock → reduce stock → log movement
  - Stored procedures & function (`05_procedures.sql`), with the transaction / rollback explanation
6.2 Sample data generation (`tools/generate_seed.py`): the simulation idea and the deliberate patterns
6.3 Backend: Flask routes table (URL → SQL used); parameterized queries
6.4 Frontend: page descriptions

### Chapter 7 – SQL Queries  ← `sql/06_queries.sql`
For each of the 39 queries: business question → SQL → output (screenshot or first rows) → concept.
Group the queries as Joins (Q1–6), Subqueries (Q7–11), Aggregation (Q12–16) and Advanced (Q17–20).

### Chapter 8 – Data Analysis & Insights  ← `docs/insights.md`
The 10 insights with tables and charts. Each one cites its query, followed by recommendations for the business.

### Chapter 9 – Testing
Test cases table (input → expected → actual):
- insufficient stock blocked, and the whole order rolled back
- PO received → stock increases + audit row
- receiving a PO twice → error
- duplicate SKU, price below cost, invalid GSTIN → constraint errors
- deleting a product with history → FK error
- audit check: `opening + IN − OUT = stock` for every row (0 mismatches)

### Chapter 10 – Screenshots  ← `docs/screenshots/`
Dashboard, Products, Edit product, Sales error, Purchase orders, Low stock, Reports with SQL.

### Chapter 11 – Conclusion
What was achieved against each objective, and what the team learnt.

### Chapter 12 – Future Scope
- Login with roles (admin / store keeper) using MySQL users and GRANT
- GST invoice PDF generation
- Automatic PO creation from `v_low_stock` (scheduled EVENT)
- Demand forecasting from `v_monthly_sales`
- Stock transfer between warehouses; barcode scanning
- Deployment on a cloud MySQL server

### References
- Silberschatz, Korth, Sudarshan – *Database System Concepts*, 7th ed.
- Elmasri, Navathe – *Fundamentals of Database Systems*, 7th ed.
- MySQL 8.0 Reference Manual – dev.mysql.com/doc/refman/8.0/en/
- Flask documentation – flask.palletsprojects.com

### Appendix
A. Full `01_schema.sql` · B. Triggers & procedures · C. Viva Q&A (`docs/viva_questions.md`)
