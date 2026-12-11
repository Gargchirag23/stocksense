# StockSense – Inventory & Supply Chain Analytics

**DBMS Micro Project** · B.Tech CSE, 2nd year · BMS College of Engineering (VTU)

StockSense is a database for a small **wholesale business in Bengaluru that sells socks and threads**. The business buys from 10 manufacturers (Tiruppur, Ludhiana, Surat, Kolkata, Erode, Ahmedabad, Bhiwandi, Coimbatore, Panipat, Bengaluru), stores goods in 4 warehouses (Bengaluru, Hubballi, Mysuru, Mangaluru) and sells to 45 retail shops in 6 states. It tracks stock, purchase orders and sales orders, and **analyses 24 months of data** to find useful insights.

| Layer | Technology |
|---|---|
| Database | MySQL 8 (tables, constraints, indexes, views, triggers, stored procedures, function) |
| Backend | Python 3 + Flask + mysql-connector-python (**raw SQL, no ORM**) |
| Frontend | HTML + Jinja2 templates + Bootstrap 5 + Chart.js (bundled in `static/vendor`, so it works offline) |

---

## Online version (no installation)

`web/` holds a browser version of the same app: the same tables, triggers, views and 39 queries, running on SQLite (sql.js) inside the browser. Its results match the MySQL version row for row on the seed data. It is published as a private link (share it from the page's Share menu). To run it locally, serve the folder and open it (`python -m http.server` inside `web/`, then go to http://localhost:8000). Opening the file directly will not work, because the browser blocks loading the database files from disk.

The **Import CSV** tab replaces any or all of the 12 tables with your own data: name each file after its table (`product.csv`, `customer.csv`, …), use the tab's "Download CSV" files as templates, and upload. The whole import is one transaction, so a bad value or a broken id link cancels it and shows the file and line. Triggers are paused while loading, like the seed data, so put current quantities in `stock.csv`.

SQLite differences: `DATE_FORMAT` becomes `strftime`, `DATEDIFF` becomes `julianday()`, `SIGNAL` becomes `RAISE(ABORT, …)`, and the stored procedure runs as a transaction from JavaScript. The MySQL files in `sql/` remain the main deliverable for the viva.

## Project structure

```
stocksense/
├── README.md                 ← you are here
├── requirements.txt          ← Python packages
├── .env.example              ← copy to .env and put your MySQL password
├── app.py                    ← Flask routes (all pages)
├── db.py                     ← MySQL connection + query helpers
├── report_queries.py         ← reads the 39 queries from sql/06_queries.sql for the Reports page
├── sql/                      ← RUN IN THIS ORDER
│   ├── 01_schema.sql         ← 12 tables, PK/FK/UNIQUE/CHECK/DEFAULT, indexes
│   ├── 02_seed.sql           ← sample data (Dec-2024 → Nov-2026)
│   ├── 03_views.sql          ← 6 views
│   ├── 04_triggers.sql       ← 4 triggers
│   ├── 05_procedures.sql     ← 2 procedures + 1 function
│   └── 06_queries.sql        ← 39 analysis queries
├── templates/                ← HTML pages (Jinja2)
├── static/                   ← CSS + Bootstrap + Chart.js
├── tools/generate_seed.py    ← script that generated 02_seed.sql (for reference)
├── tools/make_diagrams.py    ← draws the ER, schema and normalization diagrams (docs/diagrams)
├── web/                      ← online version (SQLite in the browser), same pages and queries
│                               (web/vendor, web/css and web/img are copies of static/ - copy again if you change them)
└── docs/                     ← ER diagram, normalization, insights, viva Q&A …
```

---

## Setup on Windows (step by step)

### 1. Install the software (one time)
1. **MySQL 8**: download *MySQL Installer for Windows* from <https://dev.mysql.com/downloads/installer/>. Choose **"Server only"** (or "Developer Default" if you also want MySQL Workbench) and set a **root password**. Remember it.
2. **Python 3.10+**: from <https://www.python.org/downloads/>. ✅ Tick **"Add python.exe to PATH"** during install.

### 2. Create the database
Open **Command Prompt** in the `stocksense` folder (in File Explorer, type `cmd` in the address bar and press Enter), then run the 6 files **in order**:

```bat
mysql -u root -p < sql\01_schema.sql
mysql -u root -p < sql\02_seed.sql
mysql -u root -p < sql\03_views.sql
mysql -u root -p < sql\04_triggers.sql
mysql -u root -p < sql\05_procedures.sql
mysql -u root -p stocksense < sql\06_queries.sql
```
(Enter your MySQL root password each time.)

> **"mysql is not recognized"?** Use the full path, e.g. `"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < sql\01_schema.sql`, or add that `bin` folder to PATH.
>
> **Using MySQL Workbench instead?** Open each file (*File → Open SQL Script*) in the same order and click ⚡ *Execute*.
>
> **Why this order?** The seed data (step 2) is loaded **before** the triggers (step 4). Otherwise the triggers would subtract the 24 months of history from stock a second time.
>
> **To reset everything later**, just run the files again. `01_schema.sql` drops and re-creates the database.

### 3. Set up Python
```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Configure the database password
```bat
copy .env.example .env
notepad .env
```
Set `DB_PASSWORD=` to your MySQL root password and save.

### 5. Run the web app
```bat
flask run
```
Open **<http://127.0.0.1:5000>** in your browser. (Press `Ctrl+C` to stop.) Next time you only need `venv\Scripts\activate` and `flask run`.

---

## Pages

| Page | URL | DBMS concept shown |
|---|---|---|
| Dashboard | `/` | Inventory overview: KPI cards, stock in vs out from `stock_movement` (CASE + GROUP BY), stock per warehouse (LEFT JOIN), items from `v_low_stock`, then the sales charts from `v_monthly_sales` and `v_product_sales` |
| Products | `/products` | CRUD: INSERT / SELECT with LIKE search / UPDATE / DELETE; UNIQUE, CHECK and FK errors shown neatly |
| New Sale | `/sales/new` | `CALL place_sales_order()`, TRANSACTION + ROLLBACK, triggers (stock check with SIGNAL, stock reduce, audit log) |
| Purchase Orders | `/purchase-orders` | `CALL receive_purchase_order()`, AFTER UPDATE trigger adds stock |
| Low Stock | `/low-stock` | `SELECT * FROM v_low_stock` (view on a view + correlated subquery) |
| Reports | `/reports` | All 39 queries + 5 views, with a **Show SQL** button |
| Insights | `/insights` | 8 business charts (ABC analysis, stock cover, suppliers, seasonality …) drawn **live from MySQL with pandas + matplotlib**; the online version shows them for the sample data |
| About | `/about` | Team, ER diagram, and a live count of tables, views, triggers and routines from `information_schema` |

**Before the viva:** put your team's names, USNs and guide's name in `PROJECT` at the top of `app.py` (and the same in `web/index.html`). They appear in the footer and on the About page.

### Demo script for the viva (5 minutes)
1. **Dashboard:** walk through the KPI cards, switch the period (30 days, 90 days, 12 months), show the low-stock items, then the December sales peak.
2. **New Sale:** order 25 × *Zari Thread Gold* from Mysuru. Point out the red *"Insufficient stock"* message (trigger + SIGNAL), and that nothing was saved (ROLLBACK).
3. Order 2 × *Cotton Crew Socks Navy*. It succeeds, and the "Latest stock movements" panel shows the trigger's OUT row.
4. **Purchase Orders → Pending → Mark Received.** The flash message shows the stock added by the trigger, and the Low Stock count drops.
5. **Products:** try deleting *Cotton Ankle Socks White*. The FK `ON DELETE RESTRICT` blocks it.
6. **Reports:** pick Q05 (self join) or Q20 (LAG) and click **Show SQL**.

---

## Demo video

[docs/demo/StockSense_Demo.mp4](docs/demo/StockSense_Demo.mp4): an 84-second captioned walkthrough of every page (dashboard, CRUD and constraint errors, trigger + rollback, purchase order trigger, low-stock view, reports, SQL console).

## Screenshots

**ER diagram (Chen notation)**

![ER diagram](docs/diagrams/er_diagram.png)

**Relational schema diagram**

![Schema diagram](docs/diagrams/schema_diagram.png)

**Normalization**

![Normalization](docs/diagrams/normalization.png)

| | |
|---|---|
| **Dashboard** ![Dashboard](docs/screenshots/01_dashboard.png) | **Products (CRUD + search)** ![Products](docs/screenshots/02_products.png) |
| **Edit product** ![Edit](docs/screenshots/03_product_edit.png) | **New sale, blocked by trigger** ![Sale error](docs/screenshots/04_sales_insufficient_stock.png) |
| **Purchase orders** ![POs](docs/screenshots/05_purchase_orders.png) | **Low stock (view)** ![Low stock](docs/screenshots/06_low_stock.png) |
| **Reports with Show SQL** ![Reports](docs/screenshots/07_reports_show_sql.png) | |

---

## Documentation

| File | Contents |
|---|---|
| [docs/diagrams/](docs/diagrams/) | ER diagram (Chen notation), relational schema diagram and normalization diagram, as SVG and PNG for the report. Made by `python tools/make_diagrams.py`; PNGs by `tools/svg_to_png.ps1` |
| [docs/er-diagram.md](docs/er-diagram.md) | ER diagram (Mermaid), cardinality & participation, ER → table mapping |
| [docs/normalization.md](docs/normalization.md) | UNF → 1NF → 2NF → 3NF → BCNF with anomalies and FDs |
| [docs/insights.md](docs/insights.md) | 10 business insights with real numbers |
| [docs/requirements_mapping.md](docs/requirements_mapping.md) | Faculty requirement → file / query / page |
| [docs/viva_questions.md](docs/viva_questions.md) | 25 viva questions with answers |
| [docs/report_outline.md](docs/report_outline.md) | Chapter outline for the project report |
| [docs/team_split.md](docs/team_split.md) | Who does / explains what (4 members) |
| [docs/report/StockSense_Micro_Project_Report.docx](docs/report/StockSense_Micro_Project_Report.docx) | Micro project report in the college's sample format (cover, certificate, design, implementation, output). Team details go in `docs/report/report_details.json`; rebuild with `python tools/make_report.py` (add `--mysql` to take the query outputs from your MySQL database) |
| [docs/charts/](docs/charts/) | Eight business-analysis charts (ABC analysis, stock cover, margin vs volume, supplier delivery, slow stock, warehouse heatmap, seasonality, top customers), each one SQL query drawn with pandas and matplotlib. Made by `python tools/make_charts.py` (add `--mysql` for your database); used in section 3.5 of the report |
| [docs/StockSense_Project_Report.docx](docs/StockSense_Project_Report.docx) | Full project report (Word, 37 pages). Fill in names/USNs, then right-click the table of contents → Update Field |

## Data at a glance
63 products · 10 categories · 10 suppliers · 4 warehouses · 45 shops in 6 states · 875 sales orders (2,824 lines) · 346 purchase orders · 3,648 stock movements · revenue ₹67.37 lakh over 24 months (Dec-2024 to Nov-2026).
The sample data is generated by `tools/generate_seed.py` (fixed random seed, so it gives the same data every time). It includes deliberate patterns for the analysis: a late supplier, suppliers that got better or worse in the second year, dead stock, discontinued products, new launches and a one-winter fad item, winter and festive peaks, a warehouse that opened mid-year, shops from other states (IGST) and without a GSTIN, lost and new customers, overdue purchase orders, and items below reorder level. Queries Q21 to Q39 show these conditions (BETWEEN, LIKE, IS NULL, IN, CASE, UNION, ALL, HAVING, ROW_NUMBER, NTILE and more).
