"""Builds docs/StockSense_Study_Guide.pdf: a from-zero study guide for the viva.

    python tools/make_study_guide.py <shots_dir>

<shots_dir> holds fresh screenshots of the online version (01_dashboard.png ...).
The guide is written as HTML and printed to PDF by Microsoft Edge (headless,
over the DevTools protocol), twice: the second pass fills the page numbers
in the contents list. Query results are taken from the SQLite copy of the
seed data in web/ (the same rows as MySQL).
"""
import base64
import html
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request

import websocket

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SHOTS = os.path.abspath(sys.argv[1])
WORK = os.path.join(os.path.dirname(SHOTS), "guide_build")
OUT = os.path.join(ROOT, "docs", "StockSense_Study_Guide.pdf")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
os.makedirs(WORK, exist_ok=True)

esc = html.escape


def uri(path):
    return "file:///" + os.path.abspath(path).replace("\\", "/").replace(" ", "%20")


def shot(name):
    return uri(os.path.join(SHOTS, name + ".png"))


def asset(rel):
    return uri(os.path.join(ROOT, rel))


# ------------------------------------------------------------------ data
db = sqlite3.connect(":memory:")
db.create_function("fn_profit_margin", 1, lambda pid: db.execute(
    "SELECT ROUND((selling_price - cost_price) * 100.0 / selling_price, 2) FROM product WHERE product_id = ?",
    (pid,)).fetchone()[0])
for f in ("schema", "seed", "logic"):
    db.executescript(open(os.path.join(ROOT, "web", f + ".txt"), encoding="utf-8").read())


def rows(sql):
    cur = db.execute(sql)
    return [d[0] for d in cur.description], cur.fetchall()


def parse_queries(text):
    """-- Qnn. Title / -- Question: / -- Concept : / SQL ... ;"""
    out = {}
    for m in re.finditer(r"^-- (Q\d\d)\. (.+?)\n-- Question:\s*(.+?)\n-- Concept\s*:\s*(.+?)\n(.*?;)", text, re.M | re.S):
        out[m.group(1)] = dict(title=m.group(2).strip(), question=m.group(3).strip(),
                               concept=m.group(4).strip(), sql=m.group(5).strip())
    return out


MYSQL_Q = parse_queries(open(os.path.join(ROOT, "sql", "06_queries.sql"), encoding="utf-8").read())
LITE_Q = parse_queries(open(os.path.join(ROOT, "web", "queries.txt"), encoding="utf-8").read())
assert len(MYSQL_Q) == 39 and len(LITE_Q) == 39, (len(MYSQL_Q), len(LITE_Q))
CHARTS = json.load(open(os.path.join(ROOT, "web", "charts", "charts.json"), encoding="utf-8"))["charts"]

COUNTS = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in
          "category product supplier product_supplier warehouse stock customer purchase_order "
          "po_item sales_order so_item stock_movement".split()}


def fmt(v):
    if v is None:
        return '<span class="null">NULL</span>'
    if isinstance(v, float):
        return f"{v:,.1f}" if abs(v) < 1000 else f"{v:,.0f}"
    if isinstance(v, int) and abs(v) >= 10000:
        return f"{v:,}"
    return esc(str(v))


def result_table(cols, data, limit=5, total=None):
    head = "".join(f"<th>{esc(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{fmt(v)}</td>" for v in r) + "</tr>" for r in data[:limit])
    n = total if total is not None else len(data)
    more = f'<div class="more">{n} row{"s" if n != 1 else ""} in all' + (f", first {limit} shown" if n > limit else "") + "</div>"
    return f'<div class="result"><table class="res"><tr>{head}</tr>{body}</table>{more}</div>'


# ------------------------------------------------------------------ building blocks
def table(header, body, cls=""):
    h = "".join(f"<th>{c}</th>" for c in header)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in body)
    return f'<table class="grid {cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def code(text, lang=""):
    long = " long" if text.strip().count("\n") > 26 else ""
    return f'<pre class="code{long}">{esc(text.strip())}</pre>'


def plain(text):
    return f'<div class="box plain"><div class="lbl">In plain words</div>{text}</div>'


def say(text):
    return f'<div class="box say"><div class="lbl">Say this in the viva</div>{text}</div>'


def trap(text):
    return f'<div class="box trap"><div class="lbl">Watch out</div>{text}</div>'


def fig(src, caption, cls=""):
    img = f'<div class="crop"><img src="{src}"></div>' if cls == "wide" else f'<img src="{src}">'
    return f'<figure class="{cls}">{img}<figcaption>{caption}</figcaption></figure>'


CHAPTERS = []   # (number, title, owner) for the contents page


def chapter(num, title, owner, learn, body):
    CHAPTERS.append((num, title, owner))
    items = "".join(f"<li>{x}</li>" for x in learn)
    own = f'<div class="owner">Explained in the viva by <b>{owner}</b></div>' if owner else ""
    return f"""
<section class="chapter" id="ch{num}">
  <div class="ch-head">
    <div class="ch-num">{num}</div>
    <div><h1 data-toc="{num}">{title}</h1>{own}</div>
  </div>
  <div class="learn"><div class="lbl">In this chapter</div><ul>{items}</ul></div>
  {body}
</section>"""


# ================================================================== content
cover = f"""
<section class="cover">
  <div class="cv-top">BMS College of Engineering · Department of CSE · Database Management Systems (26CS3IPDBM)</div>
  <div class="cv-mark"><span></span></div>
  <h1 class="cv-title">StockSense</h1>
  <div class="cv-sub">Inventory &amp; Supply Chain Analytics</div>
  <div class="cv-kind">The complete study guide: from zero to viva-ready</div>
  <p class="cv-blurb">Everything about our DBMS micro project, explained for someone who has never seen a database:
  what the project does, how the database is designed, every table, query, view, trigger and procedure,
  how the website talks to MySQL, and the questions our professor is likely to ask, with answers.</p>
  <table class="cv-team">
    <tr><th>Name</th><th>USN</th><th>Part of the project</th></tr>
    <tr><td>Chirag Garg</td><td>1BF25CS067</td><td>ER model and normalization</td></tr>
    <tr><td>Ayush Das Kathbaniya</td><td>1BF25CS058</td><td>Schema, views and queries</td></tr>
    <tr><td>B R Adithya</td><td>1BF25CS060</td><td>Triggers, procedures and insights</td></tr>
    <tr><td>Gagan Gowda S</td><td>1BF25CS089</td><td>Frontend and backend</td></tr>
  </table>
  <div class="cv-guide">Guide: <b>Antara Roy Choudhury</b>, Associate Professor, Dept. of CSE · Academic year 2026-27</div>
</section>"""

how_to = """
<section class="front">
  <h2 class="front-h">How to use this guide</h2>
  <p>Read it in order the first time. Chapters 1 to 4 assume you know <i>nothing</i> about databases and build the
  vocabulary the rest of the guide uses. After that, each chapter belongs to one team member, who should be able to
  explain it without notes. Everyone should still read every chapter once: professors often ask anybody anything.</p>
  <p>Three kinds of boxes appear throughout:</p>
  <div class="box plain"><div class="lbl">In plain words</div>An everyday explanation of a technical idea, usually with a
  comparison to something you already know.</div>
  <div class="box say"><div class="lbl">Say this in the viva</div>A short, correct sentence you can say out loud as your answer.
  Learn these almost word for word.</div>
  <div class="box trap"><div class="lbl">Watch out</div>A common mistake or a trick follow-up question.</div>
  <p>Chapter 17 is a five-minute demo script, chapter 19 has more than 100 likely viva questions with answers, and the last page is a
  one-page revision sheet for the morning of the viva.</p>
  <h2 class="front-h" style="margin-top:12pt">Contents</h2>
  <div class="toc">@@TOC@@</div>
</section>"""

# ---------------------------------------------------------------- 1
ch1 = chapter(1, "The project in two minutes", "everyone", [
    "What business StockSense is built for, and the problem it solves",
    "What the finished system can do",
    "The tools we used and why",
], f"""
<p class="lead">StockSense is a database-backed web application for a small <b>wholesale business in Bengaluru that sells socks
and threads</b>. The business buys goods from manufacturers (<i>suppliers</i>), keeps them in <b>4 warehouses</b>
(Bengaluru, Hubballi, Mysuru, Mangaluru), and sells them to 45 <b>retail shops</b> (<i>customers</i>) in Karnataka and five
neighbouring states.</p>

<h2>The problem</h2>
<p>Before StockSense, the owner kept everything in one big Excel sheet, a "sales register". Every row was an order, and the
cells contained everything: the shop's name and phone, a list of the items bought, their categories, and the suppliers. This
causes real trouble:</p>
<ul>
<li>The same shop details are typed again on every order, so one phone-number change has to be made in 30 places.</li>
<li>Nobody knows exactly how much stock is left in each warehouse, so items run out without warning.</li>
<li>Nothing stops a mistake, like selling 50 packets when only 6 are in the warehouse.</li>
<li>Simple business questions ("which supplier is always late?", "what sells in winter?") take hours to answer.</li>
</ul>

<h2>What StockSense does</h2>
{table(["Need of the business", "How StockSense handles it"], [
    ["Know the stock in every warehouse", "The <code>stock</code> table holds one row per product per warehouse, always up to date"],
    ["Record sales without mistakes", "A sale is saved by a stored procedure; a trigger blocks it if stock is not enough, and the whole order is rolled back"],
    ["Refill stock in time", "The Low stock page lists items at or below their reorder level, with the cheapest supplier and a suggested quantity"],
    ["Buy from suppliers", "Purchase orders; marking one <i>received</i> makes a trigger add the goods to stock"],
    ["Trace every change", "Every IN and OUT is written to an audit table, <code>stock_movement</code>, automatically"],
    ["Answer business questions", "39 report queries and 8 Python charts (Insights page)"],
])}

<h2>The numbers to remember</h2>
<div class="stats">
  <div><b>12</b><span>tables</span></div><div><b>6</b><span>views</span></div><div><b>4</b><span>triggers</span></div>
  <div><b>2 + 1</b><span>procedures + function</span></div><div><b>39</b><span>report queries</span></div><div><b>8</b><span>Python charts</span></div>
</div>
<p>The sample data covers <b>24 months (December 2024 to November 2026)</b>: {COUNTS['product']} products in {COUNTS['category']} categories,
{COUNTS['supplier']} suppliers, {COUNTS['customer']} customer shops, {COUNTS['sales_order']} sales orders with {COUNTS['so_item']} order lines,
{COUNTS['purchase_order']} purchase orders and {COUNTS['stock_movement']:,} stock movements, across {COUNTS['warehouse']} warehouses.
Total sales are about ₹67.4 lakh, with a profit of about ₹14.2 lakh; year 2 sold 28.8% more than year 1.</p>

<h2>Tools we used</h2>
{table(["Layer", "Tool", "Why this one"], [
    ["Database", "MySQL 8", "Free, widely used, and supports everything the syllabus asks for: CHECK constraints, views, triggers, stored procedures, window functions"],
    ["Backend", "Python 3 + Flask, mysql-connector-python", "Flask is small enough to read completely; we write every SQL statement by hand (no ORM) so the SQL is visible"],
    ["Frontend", "HTML, Jinja2 templates, Bootstrap 5, Chart.js", "Bootstrap gives a clean layout quickly; Chart.js draws the dashboard charts"],
    ["Analysis", "pandas + matplotlib", "Turns SQL results into the 8 Insights charts"],
    ["Online version", "SQLite compiled to WebAssembly (sql.js)", "The same database running inside the browser, so anyone can try it without installing MySQL"],
])}
{say("“StockSense is an inventory and supply-chain database for a socks-and-threads wholesaler in Bengaluru. It replaces an Excel register with 12 normalized tables in MySQL, keeps stock correct automatically using triggers and a transactional stored procedure, and answers business questions with 39 SQL reports and 8 charts, all through a Flask web app.”")}
""")

# ---------------------------------------------------------------- 2
ch2 = chapter(2, "Database basics from zero", "everyone", [
    "What data, a database and a DBMS are",
    "Tables, rows, columns and data types",
    "Keys: primary, candidate, foreign, composite",
    "What SQL is, and its four families of commands",
    "Relationships between tables",
], f"""
<h2>Data, database, DBMS</h2>
<p><b>Data</b> is any recorded fact: "Sri Lakshmi Textiles bought 10 dozen white ankle socks on 3 December". A
<b>database</b> is an organised collection of such facts, stored so that they can be found and changed easily. A
<b>DBMS</b> (Database Management System) is the software that stores the database and controls every access to it. MySQL is
a DBMS; <code>stocksense</code> is the database it manages for us.</p>
{plain("Think of a library. The books are the <b>data</b>. The shelves, organised by subject with a catalogue, are the <b>database</b>. The librarian, who fetches books, checks who may borrow them, and makes sure nobody walks off with a book without an entry in the register, is the <b>DBMS</b>.")}

<h2>Why not just use Excel?</h2>
{table(["A spreadsheet", "A DBMS like MySQL"], [
    ["Anyone can type anything in any cell", "Rules (constraints) reject wrong data: negative stock, a price below cost, a badly formatted GST number"],
    ["Same fact typed many times, copies drift apart", "Each fact is stored once (normalization) and linked with keys"],
    ["Two people editing at once overwrite each other", "Many users at once, safely (transactions and locking)"],
    ["A half-finished change stays half-finished", "A transaction is all-or-nothing: a failed sale leaves no trace"],
    ["Questions need manual filtering and formulas", "One SQL query answers them, in milliseconds"],
])}

<h2>Tables, rows and columns</h2>
<p>A relational database stores data in <b>tables</b> (also called <i>relations</i>). Each <b>column</b> (<i>attribute</i>) is one kind of
fact and has a <b>data type</b>; each <b>row</b> (<i>tuple</i> or <i>record</i>) is one thing. Here are three rows of our
<code>product</code> table:</p>
{table(["product_id", "sku", "name", "cost_price", "selling_price", "reorder_level"], [
    ["1", "CS-ANK-WHT", "Cotton Ankle Socks White", "240.00", "300.00", "60"],
    ["2", "CS-ANK-BLK", "Cotton Ankle Socks Black", "240.00", "300.00", "60"],
    ["3", "CS-CRW-NVY", "Cotton Crew Socks Navy", "300.00", "380.00", "40"],
], "small")}
<p>Data types we use: <code>INT</code> (whole numbers), <code>DECIMAL(10,2)</code> (money: exact, 2 decimal places, never
<code>FLOAT</code>, which has rounding errors), <code>VARCHAR(n)</code> (text up to n characters), <code>CHAR(15)</code> (exactly 15
characters, used for GSTIN), <code>DATE</code>, <code>DATETIME</code>, <code>BOOLEAN</code> and <code>JSON</code>.</p>
{trap("Never store money in FLOAT. 0.1 + 0.2 in floating point is 0.30000000000000004. DECIMAL stores exact digits, which is why every price in StockSense is DECIMAL(10,2).")}

<h2>Keys</h2>
<p>A <b>key</b> is a column, or a set of columns, whose value tells rows apart.</p>
{table(["Kind of key", "Meaning", "Example in StockSense"], [
    ["Super key", "Any set of columns that identifies a row uniquely (may have extra columns)", "<code>(product_id, name)</code>"],
    ["Candidate key", "A <i>minimal</i> super key: remove any column and it stops being unique", "<code>product_id</code> and <code>sku</code> are both candidate keys of product"],
    ["Primary key (PK)", "The candidate key we choose to identify rows; never NULL, never repeated", "<code>product_id</code>"],
    ["Alternate key", "A candidate key that was not chosen as PK; we mark it UNIQUE", "<code>sku</code>, <code>supplier.gstin</code>, <code>customer.phone</code>"],
    ["Composite key", "A key made of two or more columns", "<code>stock(product_id, warehouse_id)</code>"],
    ["Foreign key (FK)", "A column that must match the PK of another table: the link between tables", "<code>product.category_id</code> → <code>category.category_id</code>"],
    ["Surrogate key", "A meaningless number made up just to be the PK (AUTO_INCREMENT)", "<code>customer_id</code> 1, 2, 3 …"],
    ["Natural key", "A key that already exists in the real world", "<code>sku</code>, GSTIN, phone number"],
])}
{plain("Your USN is your primary key in college: no two students share one, and it never changes. Your name is not a key, because two students can have the same name. Your marks sheet has a column 'USN' that must match a real student: that is a foreign key.")}

<h2>SQL</h2>
<p><b>SQL</b> (Structured Query Language) is the language used to talk to a relational DBMS. You say <i>what</i> you want, not
<i>how</i> to get it; the DBMS works out the how. Its commands fall into four families:</p>
{table(["Family", "Purpose", "Commands"], [
    ["DDL: Data Definition Language", "Create and change the structure", "CREATE, ALTER, DROP, TRUNCATE"],
    ["DML: Data Manipulation Language", "Read and change the data", "SELECT, INSERT, UPDATE, DELETE"],
    ["DCL: Data Control Language", "Permissions", "GRANT, REVOKE"],
    ["TCL: Transaction Control Language", "Group changes into all-or-nothing units", "START TRANSACTION, COMMIT, ROLLBACK, SAVEPOINT"],
])}
{code('''SELECT name, selling_price          -- which columns
FROM   product                       -- from which table
WHERE  selling_price > 500           -- which rows
ORDER  BY selling_price DESC;        -- in what order''')}

<h2>Relationships between tables</h2>
<p>Tables are linked through foreign keys. The number of rows on each side that can be linked is the <b>cardinality</b>:</p>
{table(["Cardinality", "Meaning", "Example"], [
    ["1 : 1", "one row matches at most one row", "(not used in StockSense)"],
    ["1 : N", "one row on the left, many on the right", "one category has many products"],
    ["M : N", "many on both sides", "a product has many suppliers, a supplier supplies many products"],
])}
<p>A 1:N link is just a foreign key on the "many" side. An M:N link needs a separate table in between (a
<b>junction table</b>), as chapter 6 explains.</p>
""")

# ---------------------------------------------------------------- 3
ch3 = chapter(3, "A tour of the application", "everyone", [
    "Every page of StockSense and what it shows",
    "Which database object sits behind each page",
], f"""
<p>StockSense has one top menu: <b>Dashboard, Products, Purchase orders, Low stock, Analysis</b> (a drop-down holding Reports and
Insights) and <b>About</b>, plus a product search box, a <b>+ New sale</b> button and a bell showing how many items are low on
stock. The screenshots are from the online version; the Flask version looks the same.</p>
{fig(shot("01_dashboard"), "Dashboard: four KPI cards, stock movement chart, stock by warehouse, and items needing attention", "wide")}
<h2>The dashboard</h2>
<p>The four cards answer the four questions an owner asks every morning:</p>
{table(["Card", "What it shows", "Where the number comes from"], [
    ["Total SKUs", "61 active products, 47 of them sold in the last 30 days", "<code>COUNT(*)</code> on product; <code>COUNT(DISTINCT product_id)</code> on recent so_item rows"],
    ["Inventory value", "₹17,70,570, up 0.3% from 30 days ago", "<code>SUM(quantity × cost_price)</code> over stock; the change comes from stock_movement"],
    ["Low-stock items", "6, of which 5 are already on order", "view <code>v_low_stock</code>"],
    ["Open purchase orders", "8 orders worth ₹2,20,080", "purchase_order with status PENDING, joined to po_item"],
])}
<p>Below them: a bar chart of units into and out of stock per week (from <code>stock_movement</code>), a ring chart of units per
warehouse (from <code>stock</code>), the items needing attention (from <code>v_low_stock</code>), and three sales charts (monthly
revenue, revenue by category, top 5 products). The period selector changes the window to 30 days, 90 days or 12 months.</p>

{fig(shot("02_products"), "Products: every product with category, prices, margin and stock; search, add, edit, delete", "wide")}
<h2>Products</h2>
<p>Lists all products from the view <code>v_current_stock</code>. You can search by name or SKU, add a product, edit it, or delete
it. Deleting a product that was ever sold is <b>refused</b> by the database, because <code>so_item</code> references it with
<code>ON DELETE RESTRICT</code>; the page shows a friendly message instead of an error.</p>

<h2>New sale</h2>
<p>Pick a shop, a warehouse and up to five products. Clicking <b>Place order</b> calls the stored procedure
<code>place_sales_order</code>. If any line asks for more than the warehouse has, the trigger
<code>trg_so_item_check_stock</code> raises an error and the <b>whole order is rolled back</b>:</p>
{fig(shot("04_sale_blocked_by_trigger"), "A sale blocked by the trigger: 25 Zari Thread Gold requested, 0 in Mysuru. Nothing was saved.", "wide")}
{fig(shot("05_sale_placed"), "A successful sale: the order is saved and the trigger has already reduced stock and written OUT movements", "wide")}

<h2>Purchase orders and Low stock</h2>
<p>Purchase orders lists every order to a supplier, newest first. A <b>Mark received</b> button on pending orders calls the procedure
<code>receive_purchase_order</code>; trigger 4 then adds the goods to stock. The Low stock page shows the view
<code>v_low_stock</code>: items at or below their reorder level, the suggested quantity to order, and the cheapest supplier.</p>
{fig(shot("06_purchase_orders"), "Purchase orders with their status, supplier, warehouse and value", "wide")}
{fig(shot("07_low_stock"), "Low stock: items at or below reorder level with a suggested order and preferred supplier", "wide")}

<h2>Reports, Insights and About</h2>
<p><b>Reports</b> runs any of the 39 queries from <code>sql/06_queries.sql</code> and shows the result next to the exact SQL that ran.
<b>Insights</b> shows the 8 Python charts with their findings. <b>About</b> lists the team and counts the database objects live from
<code>information_schema</code>. The online version adds a <b>SQL console</b> (type any SELECT) and <b>Import CSV</b>.</p>
{fig(shot("08_reports"), "Reports: choose a query, see its result and its SQL", "wide")}
""")

# ---------------------------------------------------------------- 4
ch4 = chapter(4, "How it is built: frontend, backend, database", "Gagan Gowda S (everyone should know the outline)", [
    "The three layers and what each one does",
    "What happens, step by step, when you click a button",
    "The two versions: Flask + MySQL, and the online version",
    "Where each file lives",
], f"""
<h2>Three layers</h2>
<div class="arch">
  <div class="layer l1"><div class="lt">Frontend</div><div class="ls">what the user sees</div>
    <ul><li>HTML pages from Jinja2 templates</li><li>Bootstrap 5 for layout and style</li><li>Chart.js draws charts</li><li>Runs in the browser</li></ul></div>
  <div class="arrow">HTTP request →<br>← HTML page</div>
  <div class="layer l2"><div class="lt">Backend</div><div class="ls">the logic in the middle</div>
    <ul><li>Python + Flask (<code>app.py</code>)</li><li>One function per page (a <i>route</i>)</li><li><code>db.py</code> sends SQL</li><li>Runs on the server</li></ul></div>
  <div class="arrow">SQL →<br>← rows</div>
  <div class="layer l3"><div class="lt">Database</div><div class="ls">where the data and rules live</div>
    <ul><li>MySQL 8</li><li>12 tables + constraints</li><li>6 views, 4 triggers</li><li>2 procedures, 1 function</li></ul></div>
</div>
{plain("A restaurant. The <b>frontend</b> is the dining room and the menu the customer sees. The <b>backend</b> is the waiter, who takes the order to the kitchen and brings the food back. The <b>database</b> is the kitchen with its storeroom, where the food actually is, and where the head chef refuses to cook a dish if an ingredient has run out (that refusal is our trigger).")}

<h2>The most important design decision</h2>
<p>The business rules live <b>inside the database</b>, not in Python. Python never checks stock and never subtracts quantities.
It only calls <code>place_sales_order</code>; MySQL checks stock, reduces it, logs the movement and rolls everything back if
anything fails. So the rules hold even if someone uses a different program, or types SQL directly into MySQL.</p>
{say("“The frontend is HTML with Jinja2, Bootstrap and Chart.js. The backend is Flask, which runs hand-written, parameterized SQL through mysql-connector. MySQL enforces the business rules itself with constraints, triggers and a transactional stored procedure, so the data stays correct no matter which program writes to it.”")}

<h2>One click, step by step: placing a sale</h2>
<ol class="steps">
<li><b>Browser.</b> The user fills the New sale form and clicks Place order. The browser sends a <code>POST</code> request to
<code>/sales/new</code> with the form fields.</li>
<li><b>Flask route.</b> <code>sales_new()</code> in <code>app.py</code> reads the fields, rejects quantities that are not whole
numbers, merges duplicate products, and builds a JSON list: <code>[{{"product_id": 27, "qty": 25}}, …]</code>.</li>
<li><b>db.py.</b> <code>call_procedure("place_sales_order", (customer, warehouse, items_json, 0))</code> opens a connection and
runs <code>cursor.callproc</code>.</li>
<li><b>MySQL procedure.</b> Starts a transaction, inserts the order header into <code>sales_order</code>, then one
<code>so_item</code> row per item.</li>
<li><b>Trigger 1</b> (before each so_item insert) checks the stock. Not enough? It raises an error, the procedure's handler does
<code>ROLLBACK</code>, and nothing is saved.</li>
<li><b>Trigger 2</b> (after each insert) subtracts the quantity from <code>stock</code> and writes an OUT row in
<code>stock_movement</code>.</li>
<li><b>COMMIT.</b> The procedure returns the new order number through its OUT parameter.</li>
<li><b>Back in Flask.</b> On success it reads the order total from <code>v_order_totals</code> and shows a green message; on error,
<code>db_error_message()</code> turns the MySQL error into a red message. Flask then renders the page with Jinja2 and the browser
shows it.</li>
</ol>

<h2>Two versions of the same app</h2>
{table(["", "Flask + MySQL (main project)", "Online version (<code>web/</code> folder)"], [
    ["Database", "MySQL 8 server", "SQLite compiled to WebAssembly (sql.js), inside the browser"],
    ["Backend", "Python Flask on your computer", "None: JavaScript in <code>web/index.html</code> runs the SQL"],
    ["Pages", "Jinja2 templates in <code>templates/</code>", "JavaScript functions (<code>pages.dashboard</code> …) chosen by the part after # in the address"],
    ["Stored procedures", "Real MySQL procedures", "SQLite has none, so the same steps run as a JavaScript transaction"],
    ["Setup needed", "Install MySQL, run 6 SQL files, create <code>.env</code>", "None: open the page"],
])}
<p>The tables, views and triggers are the same in both; only small syntax differences change (for example SQLite's
<code>strftime</code> instead of MySQL's <code>DATE_FORMAT</code>). The online version exists so anyone can try the project
without installing MySQL.</p>

<h2>Where everything lives</h2>
{table(["Path", "What it holds"], [
    ["<code>sql/01_schema.sql</code> … <code>06_queries.sql</code>", "The database, in run order: tables, sample data, views, triggers, procedures, queries"],
    ["<code>app.py</code>", "Flask: every route (page) and its SQL"],
    ["<code>db.py</code>", "The only file that connects to MySQL: <code>query</code>, <code>query_one</code>, <code>execute</code>, <code>call_procedure</code>"],
    ["<code>templates/</code>", "Jinja2 HTML templates; <code>base.html</code> has the menu and footer"],
    ["<code>static/</code>", "Our CSS, plus Bootstrap and Chart.js saved locally (works offline)"],
    ["<code>tools/</code>", "Python scripts: sample-data generator, the 8 charts, diagrams, report"],
    ["<code>web/</code>", "The online version"],
    ["<code>docs/</code>", "ER, normalization, viva notes, report"],
    ["<code>.env</code>", "MySQL password; never uploaded (listed in <code>.gitignore</code>)"],
])}
""")

# ---------------------------------------------------------------- 5
ch5 = chapter(5, "The ER model", "Chirag Garg", [
    "Entities, attributes and relationships",
    "Cardinality and participation",
    "Weak entities and aggregation",
    "How to read our ER diagram",
], f"""
<p>Before creating any table we drew an <b>Entity-Relationship (ER) diagram</b>: a picture of the things the business cares about
and how they are connected. It is drawn in <b>Chen notation</b>.</p>
{table(["Symbol", "Name", "Meaning"], [
    ["Rectangle", "Entity", "A real-world thing we store data about; becomes a table"],
    ["Ellipse", "Attribute", "A property of an entity; becomes a column"],
    ["Underlined attribute", "Key attribute", "Identifies the entity; becomes the primary key"],
    ["Dashed ellipse", "Derived attribute", "Can be calculated, so it is not stored (<code>order_total</code>)"],
    ["Diamond", "Relationship", "How entities are connected"],
    ["1, M, N on the lines", "Cardinality", "How many of each side take part"],
    ["Double line", "Total participation", "Every row of that entity must take part"],
    ["Dashed box", "Aggregation", "A relationship treated as an entity (STOCK)"],
])}

<h2>8 entities</h2>
{table(["Entity", "What it is", "Key"], [
    ["CATEGORY", "A product group: Cotton Socks, Sewing Thread …", "category_id"],
    ["PRODUCT", "An item we sell", "product_id (sku is also unique)"],
    ["SUPPLIER", "A manufacturer we buy from", "supplier_id (gstin is also unique)"],
    ["WAREHOUSE", "A storage place", "warehouse_id"],
    ["CUSTOMER", "A retail shop that buys from us", "customer_id"],
    ["PURCHASE_ORDER", "Our order <i>to</i> a supplier", "po_id"],
    ["SALES_ORDER", "A shop's order <i>to</i> us", "so_id"],
    ["STOCK_MOVEMENT", "One IN or OUT of stock (audit log)", "movement_id"],
])}

<h2>10 relationships</h2>
{table(["Relationship", "Between", "Cardinality", "Read it as"], [
    ["BELONGS_TO", "PRODUCT – CATEGORY", "N : 1", "every product belongs to exactly one category (total)"],
    ["SUPPLIES", "SUPPLIER – PRODUCT", "M : N", "attributes supply_price, lead_time_days"],
    ["STORED_IN", "PRODUCT – WAREHOUSE", "M : N", "attributes quantity, last_updated; this is STOCK"],
    ["ORDERED_FROM", "PURCHASE_ORDER – SUPPLIER", "N : 1", "every PO goes to one supplier (total)"],
    ["DELIVERED_TO", "PURCHASE_ORDER – WAREHOUSE", "N : 1", "every PO arrives at one warehouse (total)"],
    ["PO_LINE", "PURCHASE_ORDER – PRODUCT", "M : N", "attributes quantity, unit_cost"],
    ["PLACES", "CUSTOMER – SALES_ORDER", "1 : N", "every order belongs to one shop; a new shop may have none"],
    ["SHIPS_FROM", "SALES_ORDER – WAREHOUSE", "N : 1", "every order ships from one warehouse (total)"],
    ["SO_LINE", "SALES_ORDER – PRODUCT", "M : N", "attributes quantity, unit_price"],
    ["LOGS", "STOCK – STOCK_MOVEMENT", "1 : N", "each movement changes one stock row"],
])}

<h2>Ideas to understand</h2>
<p><b>Cardinality</b> is the maximum number of rows that can be linked: one or many. <b>Participation</b> is the minimum:
<i>total</i> (every row must take part, drawn as a double line) or <i>partial</i> (taking part is optional). Every product
must have a category (total), but a category may have no products yet (partial).</p>
<p><b>Relationship attributes.</b> <code>supply_price</code> belongs to neither the product nor the supplier alone: the same product
costs different amounts from different suppliers. So it is an attribute of the SUPPLIES relationship.</p>
<p><b>Weak entity.</b> An order line (a row of <code>so_item</code> or <code>po_item</code>) has no meaning without its order. Its key
borrows the owner's key: <code>(so_id, product_id)</code>. If the order is deleted, its lines go too (<code>ON DELETE CASCADE</code>).
In the diagram these appear as the M:N relationships SO_LINE and PO_LINE.</p>
<p><b>Aggregation.</b> STOCK_MOVEMENT is linked to a particular <i>stock row</i> (a product in a warehouse), not to a product
or a warehouse alone. So the STORED_IN relationship is boxed and treated as an entity, STOCK, which then takes part in LOGS.</p>
{say("“We have 8 entities and 10 relationships. Four relationships are many-to-many, each with its own attributes, so each became its own table. STOCK is an aggregation, because each stock movement belongs to one product-in-a-warehouse. Order total is a derived attribute, so we compute it in a view instead of storing it.”")}
<figure class="full rot"><img src="{asset('docs/diagrams/er_diagram_portrait.png')}"><figcaption>The StockSense ER diagram (Chen notation). Turn the page sideways to read it.</figcaption></figure>
""")

# ---------------------------------------------------------------- 6
TABLE_INFO = [
    ("category", "category_id", "—", "Product groups"),
    ("product", "product_id", "category_id → category", "Items we sell; sku UNIQUE"),
    ("supplier", "supplier_id", "—", "Manufacturers; gstin UNIQUE + format check"),
    ("product_supplier", "(product_id, supplier_id)", "both", "Who supplies what, at what price (M:N)"),
    ("warehouse", "warehouse_id", "—", "3 storage places"),
    ("stock", "(product_id, warehouse_id)", "both", "Quantity of each product in each warehouse (M:N)"),
    ("customer", "customer_id", "—", "Retail shops; phone UNIQUE, gstin UNIQUE but may be NULL"),
    ("purchase_order", "po_id", "supplier_id, warehouse_id", "Orders to suppliers; status PENDING / RECEIVED / CANCELLED"),
    ("po_item", "(po_id, product_id)", "both", "Lines of a purchase order"),
    ("sales_order", "so_id", "customer_id, warehouse_id", "Orders from shops; no total column"),
    ("so_item", "(so_id, product_id)", "both", "Lines of a sales order; keeps the price charged"),
    ("stock_movement", "movement_id", "(product_id, warehouse_id) → stock", "Audit log of every IN and OUT"),
]
ch6 = chapter(6, "From ER diagram to 12 tables", "Chirag Garg and Ayush Das Kathbaniya", [
    "The mapping rules from ER to tables",
    "All 12 tables, their keys and row counts",
    "Why two design choices are deliberate",
], f"""
<h2>Mapping rules</h2>
{table(["ER construct", "Rule", "Result"], [
    ["Strong entity", "Becomes a table; key attribute becomes the PK", "category, product, supplier, warehouse, customer, purchase_order, sales_order, stock_movement"],
    ["1 : N relationship", "Put the PK of the '1' side as a FK in the 'N' table", "<code>product.category_id</code>, <code>sales_order.customer_id</code> …"],
    ["Total participation on the N side", "That FK is NOT NULL", "a product cannot exist without a category"],
    ["M : N relationship", "New junction table; PK = both FKs together; relationship attributes become its columns", "product_supplier, stock, po_item, so_item"],
    ["Weak entity", "PK = owner's key + partial key; FK with ON DELETE CASCADE", "so_item, po_item"],
    ["Derived attribute", "Not stored; computed by a view", "order_total in <code>v_order_totals</code>"],
])}
<p>4 M:N relationships give 4 junction tables, plus 8 entity tables: <b>12 tables</b>.</p>
<h2>The 12 tables</h2>
{table(["#", "Table", "Primary key", "Foreign keys", "Rows", "Holds"],
       [[str(i + 1), f"<code>{t}</code>", k, fk, f"{COUNTS[t]:,}", d] for i, (t, k, fk, d) in enumerate(TABLE_INFO)], "small")}
{fig(asset("docs/diagrams/schema_diagram.png"), "Schema diagram: every table with its columns; arrows go from a foreign key to the primary key it refers to", "schema")}

<h2>Two deliberate choices professors ask about</h2>
<p><b>1. There is no <code>total_amount</code> column in <code>sales_order</code>.</b> The total can always be calculated as
<code>SUM(quantity × unit_price)</code> of the order's lines. Storing it would be <i>redundant</i>: if a line changed and the total
didn't, the database would contradict itself. The view <code>v_order_totals</code> computes it whenever needed.</p>
<p><b>2. <code>so_item.unit_price</code> is stored even though <code>product.selling_price</code> exists.</b> They are different facts:
the price <i>charged on that day</i> versus <i>today's</i> list price. Our data has a 3% price rise on 1 July 2026; old orders must
keep their old prices, or past invoices and revenue would change by themselves.</p>
{say("“The order total is derived data, so storing it would be redundant. But the unit price on an order line is a historical fact, different from the current price, so it must be stored.”")}
<h2>The DDL for one table</h2>
{code('''CREATE TABLE so_item (
    so_id       INT           NOT NULL,
    product_id  INT           NOT NULL,
    quantity    INT           NOT NULL,
    unit_price  DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (so_id, product_id),                       -- composite key
    CONSTRAINT chk_soi_qty   CHECK (quantity > 0),
    CONSTRAINT chk_soi_price CHECK (unit_price > 0),
    CONSTRAINT fk_soi_so      FOREIGN KEY (so_id) REFERENCES sales_order(so_id)
        ON DELETE CASCADE ON UPDATE CASCADE,               -- lines die with the order
    CONSTRAINT fk_soi_product FOREIGN KEY (product_id) REFERENCES product(product_id)
        ON DELETE RESTRICT ON UPDATE CASCADE               -- a sold product cannot be deleted
);''')}
""")

# ---------------------------------------------------------------- 7
ch7 = chapter(7, "Normalization: from a messy register to BCNF", "Chirag Garg", [
    "What anomalies are, with our own examples",
    "Functional dependencies",
    "1NF, 2NF, 3NF and BCNF, one step at a time",
], f"""
<p><b>Normalization</b> is the process of splitting a badly designed table into well-designed ones, so that every fact is stored
exactly once. We start from the owner's Excel sales register and end at our schema.</p>
<h2>Step 0: the unnormalized register (UNF)</h2>
{table(["order_no", "date", "shop_name", "shop_city", "shop_phone", "items", "supplier_details"], [
    ["101", "03-12-2025", "Sri Lakshmi Textiles", "Bengaluru", "9845011111", "CS-ANK-WHT : Cotton Ankle Socks White : Cotton Socks : 10 : 291, WS-THM-BLK : Thermal Socks Black : Woollen &amp; Thermal : 6 : 699", "Tiruppur Knitwear (Tiruppur), Ludhiana Woollen Mills (Ludhiana)"],
    ["102", "05-12-2025", "Hubballi Vastra Bhandar", "Hubballi", "9448010101", "WS-THM-BLK : Thermal Socks Black : Woollen &amp; Thermal : 8 : 699", "Ludhiana Woollen Mills (Ludhiana), Tiruppur Knitwear (Tiruppur)"],
    ["103", "05-12-2025", "Sri Lakshmi Textiles", "Bengaluru", "9845011111", "ST-COT-WHT : Cotton Sewing Thread White : Sewing Thread : 12 : 223", "Erode Cotton Spinners (Erode), Kolkata Thread House (Kolkata)"],
], "small")}
<h2>The anomalies</h2>
{table(["Anomaly", "What goes wrong in the register"], [
    ["Insertion", "A new shop, Panaji Kids Wear, has not ordered yet. There is no row to put it in without inventing a fake order. A new product can't be recorded until someone buys it."],
    ["Update", "Sri Lakshmi Textiles changes its phone number. It appears in 30+ rows. Miss one and the sheet shows two phone numbers for the same shop."],
    ["Deletion", "Order 102 is Hubballi Vastra Bhandar's only order. Delete it (cancelled) and the shop's city and phone are lost too."],
    ["Redundancy", "\"Thermal Socks Black : Woollen &amp; Thermal\" is typed in every order containing it: wasted space and typos."],
])}
<h2>Functional dependencies</h2>
<p>A <b>functional dependency</b> X → Y means: if two rows have the same X, they must have the same Y. "X determines Y."</p>
{code('''FD1  order_no              -> order_date, shop_phone
FD2  shop_phone            -> shop_name, shop_city          (a phone identifies a shop)
FD3  sku                   -> product_name, category_name, cost_price, list_price
FD4  category_name         -> category_description
FD5  (order_no, sku)       -> qty, unit_price               (price charged on THAT order)
FD6  supplier_gstin        -> supplier_name, supplier_city
FD7  (sku, supplier_gstin) -> supply_price, lead_time_days''')}

<h2>1NF: atomic values</h2>
<p><b>Rule:</b> every cell holds one value; no lists, no repeating groups. We split the <code>items</code> list into one row per item
(key: <code>(order_no, sku)</code>), and the supplier list into a separate relation with key <code>(sku, supplier_gstin)</code>, since
a product's suppliers are a fact about the product, not about the order.</p>
{table(["order_no", "order_date", "shop_phone", "shop_name", "shop_city", "sku", "product_name", "category", "qty", "unit_price"], [
    ["101", "03-12-2025", "9845011111", "Sri Lakshmi Textiles", "Bengaluru", "CS-ANK-WHT", "Cotton Ankle Socks White", "Cotton Socks", "10", "291"],
    ["101", "03-12-2025", "9845011111", "Sri Lakshmi Textiles", "Bengaluru", "WS-THM-BLK", "Thermal Socks Black", "Woollen &amp; Thermal", "6", "699"],
    ["102", "05-12-2025", "9448010101", "Hubballi Vastra Bhandar", "Hubballi", "WS-THM-BLK", "Thermal Socks Black", "Woollen &amp; Thermal", "8", "699"],
], "small")}
<p>Now in 1NF, but shop and product details still repeat, so all the anomalies remain.</p>

<h2>2NF: no partial dependency</h2>
<p><b>Rule:</b> 1NF, and no non-key column depends on only <i>part</i> of a composite key. With key <code>(order_no, sku)</code>:</p>
<ul><li><code>order_date, shop_*</code> depend only on <code>order_no</code>: partial.</li>
<li><code>product_name, category, cost_price</code> depend only on <code>sku</code>: partial.</li>
<li>Only <code>qty, unit_price</code> depend on the whole key.</li></ul>
{table(["2NF table", "Key", "Columns"], [
    ["ORDER", "order_no", "order_date, shop_phone, shop_name, shop_city"],
    ["PRODUCT", "sku", "product_name, category_name, category_desc, cost_price, list_price"],
    ["ORDER_ITEM", "(order_no, sku)", "qty, unit_price"],
    ["SUPPLIER", "supplier_gstin", "supplier_name, supplier_city"],
    ["PRODUCT_SUPPLIER", "(sku, supplier_gstin)", "supply_price, lead_time_days"],
])}
{trap("A table whose key is a single column is automatically in 2NF: there is no 'part' of the key to depend on.")}

<h2>3NF: no transitive dependency</h2>
<p><b>Rule:</b> 2NF, and no non-key column depends on another non-key column.</p>
<ul><li>ORDER: <code>order_no → shop_phone → shop_name, shop_city</code>. Transitive, so the shop moves to its own table, CUSTOMER.</li>
<li>PRODUCT: <code>sku → category_name → category_desc</code>. Transitive, so CATEGORY gets its own table.</li></ul>
<p>We also give every table a surrogate key (<code>customer_id</code>, <code>product_id</code> …) and keep the natural keys (phone, sku,
gstin) as UNIQUE. The result is exactly our tables <code>customer, sales_order, so_item, category, product, supplier,
product_supplier</code>.</p>
{plain("3NF in one line: every non-key column must depend on “the key, the whole key, and nothing but the key”. <i>The key</i> is 1NF, <i>the whole key</i> is 2NF, <i>nothing but the key</i> is 3NF.")}

<h2>BCNF: every determinant is a key</h2>
<p><b>Rule:</b> for every dependency X → Y, X must be a super key. We checked every table: the only determinants are the primary
key and the UNIQUE alternate keys (<code>sku</code>, <code>gstin</code>, <code>phone</code>, category <code>name</code>), all candidate
keys. So <b>every table is in BCNF</b>.</p>
<p>The anomalies are gone: a new shop is just a row in <code>customer</code>; a phone is stored once; deleting an order deletes only
<code>sales_order</code> and <code>so_item</code> rows, and the shop survives.</p>
<p>Finally we added the tables the register never covered: <code>warehouse</code>, <code>stock</code>, <code>purchase_order</code>,
<code>po_item</code> and <code>stock_movement</code>, all in BCNF.</p>
{trap("“Doesn't city → state break 3NF in customer?” In India a city name does not decide the state (there are two Aurangabads), so it is not a true functional dependency. If it were, we would add a CITY(city, state) table.")}
{say("“1NF removes repeating groups, 2NF removes partial dependencies on part of a composite key, 3NF removes transitive dependencies between non-key columns, and in BCNF every determinant is a candidate key. All 12 of our tables are in BCNF.”")}
<figure class="full rot"><img src="{asset('docs/diagrams/normalization_portrait.png')}"><figcaption>Normalization from the register (UNF) to BCNF. Turn the page sideways to read it.</figcaption></figure>
""")

# ---------------------------------------------------------------- 8
ch8 = chapter(8, "Constraints, keys and indexes", "Ayush Das Kathbaniya", [
    "The six kinds of constraint and where we used each",
    "What happens on delete: CASCADE versus RESTRICT",
    "Indexes: what they are and which ones we made",
], f"""
<p>A <b>constraint</b> is a rule the database enforces on every insert and update. If a statement breaks a rule, MySQL rejects it,
whichever program sent it.</p>
{table(["Constraint", "What it does", "Examples in StockSense"], [
    ["PRIMARY KEY", "Unique and not NULL; identifies each row", "<code>product_id</code>; composite <code>(product_id, warehouse_id)</code> in stock"],
    ["FOREIGN KEY", "Value must exist in the referenced table (referential integrity)", "<code>sales_order.customer_id → customer</code>; composite FK in stock_movement"],
    ["NOT NULL", "Column must have a value", "product name, prices, order dates"],
    ["UNIQUE", "No two rows share the value (NULLs allowed)", "<code>sku</code>, <code>supplier.gstin</code>, <code>customer.phone</code>, warehouse name"],
    ["CHECK", "A condition every row must satisfy", "<code>selling_price &gt;= cost_price</code>; stock <code>quantity &gt;= 0</code>; status IN (…); GSTIN format with REGEXP_LIKE; lead time BETWEEN 1 AND 60"],
    ["DEFAULT", "Value used when none is given", "<code>status DEFAULT 'PENDING'</code>; <code>unit DEFAULT 'dozen pairs'</code>; <code>reorder_level DEFAULT 20</code>"],
])}
{code('''CONSTRAINT chk_product_price CHECK (selling_price >= cost_price),   -- never sell below cost
CONSTRAINT chk_stock_qty     CHECK (quantity >= 0),                 -- stock never negative
CONSTRAINT chk_supplier_gstin
    CHECK (REGEXP_LIKE(gstin, '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$', 'c'))''')}
<p>A GSTIN like <code>33AABCT1234F1Z5</code> is a 2-digit state code, a 10-character PAN, an entity number, the letter Z and a check
character. The CHECK rejects anything else.</p>

<h2>On delete: CASCADE versus RESTRICT</h2>
{table(["Rule", "Meaning", "Where and why"], [
    ["ON DELETE CASCADE", "Deleting the parent deletes its children", "Deleting a sales order deletes its so_item lines; deleting a product deletes its product_supplier links"],
    ["ON DELETE RESTRICT", "Delete is refused while children exist", "A product in so_item or po_item cannot be deleted: sales history must survive. A supplier with POs, a customer with orders, a warehouse with stock: all protected"],
    ["ON UPDATE CASCADE", "If a PK value changes, FKs follow", "On all our foreign keys"],
])}
<p>Try it: delete a product that was sold, on the Products page. MySQL refuses with error 1451, and Flask shows "This record is used
by other records (orders / stock history), so it cannot be deleted."</p>
{trap("MySQL enforces CHECK constraints only from version 8.0.16. Older versions parse them and silently ignore them. That is one reason we need MySQL 8.")}

<h2>Indexes</h2>
<p>An <b>index</b> is a sorted structure (a B+ tree in InnoDB) that lets MySQL find rows without reading the whole table, like the
index at the back of a textbook. InnoDB already indexes every primary key, UNIQUE column and foreign key. We added six more for the
columns we search, filter or sort on often:</p>
{code('''CREATE INDEX idx_product_name    ON product(name);                     -- product search box
CREATE INDEX idx_customer_city   ON customer(city);                    -- group / filter by city
CREATE INDEX idx_so_date         ON sales_order(order_date);           -- monthly reports
CREATE INDEX idx_so_cust_date    ON sales_order(customer_id, order_date);  -- a customer's history
CREATE INDEX idx_po_status       ON purchase_order(status);            -- pending POs
CREATE INDEX idx_sm_product_time ON stock_movement(product_id, moved_at);  -- movement history''')}
{plain("Why not index every column? Each index must be updated on every INSERT, UPDATE and DELETE, and takes disk space. Indexes make reading faster and writing slower, so you index only what you search often. <code>EXPLAIN SELECT …</code> shows whether a query uses an index.")}
""")

# ---------------------------------------------------------------- 9
VIEWS = [
    ("v_current_stock", "Every active product with its category, total quantity over all warehouses and stock value at cost",
     "LEFT JOIN (keeps products with no stock row), COALESCE, GROUP BY", "Products page, dashboard"),
    ("v_low_stock", "Products at or below reorder level, with suggested order quantity, cheapest supplier and pending POs",
     "a view built on another view; correlated subqueries with ORDER BY … LIMIT 1", "Low stock page, bell, dashboard"),
    ("v_order_totals", "Each sales order with line count, units and its total (the derived attribute)",
     "JOIN, SUM, GROUP BY", "New sale page, Q11"),
    ("v_monthly_sales", "Orders, units, revenue, cost and profit per month",
     "DATE_FORMAT, GROUP BY on an expression, COUNT(DISTINCT)", "dashboard chart, Q19, Q20"),
    ("v_supplier_performance", "On-time % and average delay of every supplier",
     "LEFT JOIN, CASE inside SUM, NULLIF to avoid dividing by 0, DATEDIFF", "Insights chart 4"),
    ("v_product_sales", "Lifetime units, revenue and profit per product (0 for never sold)",
     "LEFT JOIN, COALESCE", "dashboard top 5, Q18"),
]
lc, lr = rows("SELECT product_name, total_qty, reorder_level, suggested_order_qty, preferred_supplier, pending_po_count FROM v_low_stock")
ch9 = chapter(9, "Views", "Ayush Das Kathbaniya", [
    "What a view is and what it is not",
    "Our 6 views and what each is used for",
], f"""
<p>A <b>view</b> is a saved SELECT statement with a name. You query it exactly like a table, but it <b>stores no data</b>: every time
you use it, MySQL runs its SELECT on the current tables. So a view is always up to date.</p>
{plain("A view is like a saved filter in your phone's photo gallery called “Trip to Goa”. It doesn't copy any photos; it is just a rule that shows the matching photos from the main gallery every time you open it.")}
<p>Why use views: they hide complicated joins behind a simple name, they let several pages share one definition, and they can hide
columns a user should not see (security).</p>
{table(["View", "Gives you", "SQL ideas it uses", "Used by"], [[f"<code>{a}</code>", b, c, d] for a, b, c, d in VIEWS], "small")}
<h2>A closer look: v_low_stock</h2>
{code('''CREATE OR REPLACE VIEW v_low_stock AS
SELECT  cs.product_id, cs.sku, cs.product_name, cs.category,
        cs.total_qty, cs.reorder_level,
        (cs.reorder_level * 2 - cs.total_qty) AS suggested_order_qty,   -- refill to 2x reorder level
        (SELECT s.name FROM product_supplier ps
           JOIN supplier s ON s.supplier_id = ps.supplier_id
          WHERE ps.product_id = cs.product_id
          ORDER BY ps.supply_price, ps.lead_time_days
          LIMIT 1)                        AS preferred_supplier,        -- cheapest, then fastest
        (SELECT COUNT(*) FROM po_item pi
           JOIN purchase_order po ON po.po_id = pi.po_id
          WHERE pi.product_id = cs.product_id AND po.status = 'PENDING') AS pending_po_count
FROM v_current_stock cs                                                   -- a view on a view
WHERE cs.total_qty <= cs.reorder_level;''')}
<p>Today it returns:</p>
{result_table(lc, lr)}
{trap("“Can you INSERT into a view?” Only into a simple view (one table, no GROUP BY, DISTINCT or aggregates). Ours all use joins or GROUP BY, so they are read-only, which is what we want.")}
""")

# ---------------------------------------------------------------- 10
SECTIONS = {"Q01": "A. Joins", "Q07": "B. Subqueries", "Q12": "C. Aggregation: GROUP BY and HAVING", "Q17": "D. CTE and window functions",
            "Q21": "E. Conditions in WHERE", "Q27": "F. CASE, set operations and ALL", "Q34": "G. More GROUP BY, dates and window functions"}
EXPLAIN = {
    "Q01": "Joins each product to its category and calls our function <code>fn_profit_margin</code> inside the SELECT.",
    "Q02": "Five tables joined in a chain: order → customer, warehouse, lines → product. <code>LIMIT 15</code> keeps the latest lines.",
    "Q03": "A LEFT JOIN keeps every product; products with no sale get NULLs on the right, and <code>WHERE si.product_id IS NULL</code> keeps only those.",
    "Q04": "The status condition is in the <code>ON</code>, not the WHERE, so suppliers with no pending PO still appear, with 0.",
    "Q05": "A <b>self join</b>: so_item joined to itself on the same order. <code>a.product_id &lt; b.product_id</code> stops a product pairing with itself and stops (A,B) and (B,A) both appearing.",
    "Q06": "The M:N relationship read back through its junction table.",
    "Q07": "Three nested subqueries: category id → its products → orders containing them → those shops.",
    "Q08": "<code>NOT IN</code>: shops that are not in the list of recent buyers. Dates are measured from the latest order in the data.",
    "Q09": "A <b>correlated</b> subquery: it uses <code>p.category_id</code> from the outer query, so it runs again for each product.",
    "Q10": "<code>EXISTS</code> stops at the first matching row: \"is there at least one late PO?\"",
    "Q11": "A subquery in FROM (a <b>derived table</b>, which must have an alias) computes each shop's average; the outer query compares it to the overall average.",
    "Q12": "Several aggregates per group, and a subquery for the grand total to get each category's share.",
    "Q13": "GROUP BY product, ORDER BY revenue, LIMIT 10. <code>COUNT(DISTINCT so_id)</code> counts orders, not lines.",
    "Q14": "<code>HAVING</code> filters groups after aggregation; this condition could not go in WHERE.",
    "Q15": "MIN, MAX, AVG, SUM and COUNT together, per warehouse.",
    "Q16": "<code>CASE</code> inside <code>SUM</code> counts late and on-time POs in one pass; <code>DATEDIFF</code> gives the delay.",
    "Q17": "A <b>CTE</b> (<code>WITH last_sale AS …</code>) names a temporary result, then the main query uses it like a table.",
    "Q18": "<code>RANK() OVER (PARTITION BY category ORDER BY revenue DESC)</code> ranks products within each category without collapsing rows.",
    "Q19": "<code>SUM(revenue) OVER (ORDER BY sale_month)</code> is a running total.",
    "Q20": "<code>LAG(revenue)</code> reads the previous month's value, so growth % can be computed row by row.",
    "Q21": "<code>BETWEEN 300 AND 500</code> includes both ends. AND is applied before OR, so the brackets around the OR are needed: without them every Knitting Wool item would come back, whatever its price.",
    "Q22": "In LIKE, <code>%</code> means any text and <code>_</code> exactly one character, so <code>'__-ANK-%'</code> means two letters, then -ANK-, then anything. NOT LIKE removes the white ones.",
    "Q23": "NULL means \"not known\", so <code>gstin = NULL</code> is never true; only <code>IS NULL</code> finds the missing values. <code>COALESCE</code> shows a label instead of NULL.",
    "Q24": "<code>IN (...)</code> is a short way to write several ORs; the date BETWEEN keeps only October 2026.",
    "Q25": "Date conditions: still PENDING and the expected date is before the last day of the data. <code>DATEDIFF</code> gives the days overdue.",
    "Q26": "<code>is_active = FALSE</code> picks discontinued products; HAVING keeps only those that still hold stock.",
    "Q27": "A searched CASE gives each product a stock status; the CASE is in a derived table so the outer query can GROUP BY its result.",
    "Q28": "A simple CASE compares one value (the state) with each WHEN. The tax is computed, not stored, like the order total.",
    "Q29": "The CTE totals each category per year using CASE inside SUM; <code>NULLIF(x, 0)</code> turns 0 into NULL, so a new category gives NULL instead of a divide-by-zero error.",
    "Q30": "LEFT JOIN keeps shops with no orders; their NULL total fails every WHEN and falls to ELSE.",
    "Q31": "<code>UNION ALL</code> stacks three different queries into one list. Each part must have the same number of columns with matching types.",
    "Q32": "IN and NOT IN with subqueries compare the two years; UNION joins the new and lost shops into one result.",
    "Q33": "<code>&gt; ALL (subquery)</code> is true only if the price beats every value the subquery returns, i.e. beats its maximum.",
    "Q34": "<code>HAVING COUNT(*) &gt; 1</code> keeps products with more than one supplier; MAX − MIN gives the price gap.",
    "Q35": "<code>DAYNAME</code> and <code>DAYOFWEEK</code> group orders by weekday; DAYOFWEEK keeps Monday-to-Saturday order.",
    "Q36": "<code>ROW_NUMBER()</code> numbers products 1, 2, 3 … inside each warehouse; the outer query keeps rows 1 to 3 (top-N per group).",
    "Q37": "<code>NTILE(4)</code> splits the shops into four groups of nearly equal size by total purchases (quartiles).",
    "Q38": "CASE inside SUM splits each supplier's deliveries into year 1 and year 2 in one pass, so the two years can be compared side by side.",
    "Q39": "A condition on an aggregate must go in HAVING: <code>MIN(order_date) &gt;= '2025-10-01'</code> keeps products whose first sale came late.",
}
qparts = []
for qid in sorted(MYSQL_Q):
    if qid in SECTIONS:
        qparts.append(f'<h2 class="qsec">{SECTIONS[qid]}</h2>')
    m = MYSQL_Q[qid]
    try:
        cols, data = rows(LITE_Q[qid]["sql"].rstrip(";"))
        res = result_table(cols, data, 4)
    except Exception as e:  # pragma: no cover
        res = f"<p>(no result: {esc(str(e))})</p>"
    qparts.append(f"""<div class="query">
  <div class="qtop"><div class="qh"><span class="qid">{qid}</span><span class="qt">{esc(m['title'])}</span></div>
  <div class="qq"><b>Question:</b> {esc(m['question'])}<br><b>SQL idea:</b> {esc(m['concept'])}</div>
  {code(m['sql'])}</div>
  <p class="qx">{EXPLAIN[qid]}</p>
  {res}
</div>""")
ch10 = chapter(10, "The 39 report queries", "Ayush Das Kathbaniya", [
    "Every query: the business question, the SQL, the idea it shows, and its result",
    "Joins, subqueries, aggregation, CTEs, window functions and every kind of condition",
    "The differences professors like to test",
], f"""
<p>All 39 queries are in <code>sql/06_queries.sql</code>, grouped by SQL concept. The Reports page reads that file, so the SQL shown on
screen is exactly the SQL that ran. Results below are from the sample data (first rows only). "Last N days" is counted back
from the latest order in the data, so the results don't change with today's date.</p>
<h2>Differences to know cold</h2>
{table(["Pair", "Difference"], [
    ["INNER JOIN vs LEFT JOIN", "INNER keeps only matching rows; LEFT keeps every left row, with NULLs where nothing matches (Q03, Q04)"],
    ["WHERE vs HAVING", "WHERE filters rows before grouping; HAVING filters groups after, and can use SUM, COUNT … (Q14)"],
    ["IN vs EXISTS", "IN compares to a list of values (Q07); EXISTS only asks whether any row exists and stops at the first (Q10)"],
    ["Subquery vs correlated subquery", "A plain subquery runs once; a correlated one uses outer columns and runs once per outer row (Q09)"],
    ["GROUP BY vs window function", "GROUP BY collapses each group to one row; a window function keeps every row and adds a computed column (Q18–Q20)"],
    ["RANK vs DENSE_RANK vs ROW_NUMBER", "Ties: RANK gives 1,1,3; DENSE_RANK gives 1,1,2; ROW_NUMBER gives 1,2,3 (Q36)"],
    ["= NULL vs IS NULL", "Any comparison with NULL is unknown, never true; use IS NULL / IS NOT NULL (Q23)"],
    ["UNION vs UNION ALL", "UNION removes duplicate rows (extra work); UNION ALL keeps every row (Q31, Q32)"],
    ["Simple CASE vs searched CASE", "Simple: CASE x WHEN 'a' THEN …; searched: CASE WHEN condition THEN … (Q28, Q27)"],
])}
{trap("NOT IN with a subquery that returns even one NULL gives no rows at all, because “x NOT IN (1, NULL)” is never true. Q08 is safe because customer_id in sales_order is NOT NULL. NOT EXISTS does not have this problem.")}
{''.join(qparts)}
""")

# ---------------------------------------------------------------- 11
ch11 = chapter(11, "Triggers", "B R Adithya", [
    "What a trigger is; BEFORE versus AFTER; NEW and OLD",
    "Our 4 triggers, line by line",
    "SIGNAL, and the upsert in trigger 4",
], f"""
<p>A <b>trigger</b> is a block of SQL that MySQL runs <b>automatically</b> when a row is inserted, updated or deleted in a particular
table. Nobody calls it. Inside it, <code>NEW.column</code> is the row being written and <code>OLD.column</code> is the row as it was
before an update or delete.</p>
{plain("A trigger is like a motion-sensor light. You don't switch it on; walking past (inserting a row) switches it on by itself, every time, for everyone.")}
{table(["#", "Trigger", "When", "What it does"], [
    ["1", "<code>trg_so_item_check_stock</code>", "BEFORE INSERT on so_item", "Looks up the order's warehouse and that product's stock there. If it is less than the quantity, raises an error with SIGNAL, which cancels the insert."],
    ["2", "<code>trg_so_item_reduce_stock</code>", "AFTER INSERT on so_item", "Subtracts the quantity from stock and writes an OUT row in stock_movement."],
    ["3", "<code>trg_po_before_receive</code>", "BEFORE UPDATE on purchase_order", "Refuses any change to a PO that is already RECEIVED or CANCELLED; fills received_date when status becomes RECEIVED."],
    ["4", "<code>trg_po_after_receive</code>", "AFTER UPDATE on purchase_order", "When status changes PENDING → RECEIVED, adds every PO line to stock and writes IN rows in stock_movement."],
])}
<h2>Trigger 1: blocking a sale</h2>
{code('''CREATE TRIGGER trg_so_item_check_stock
BEFORE INSERT ON so_item
FOR EACH ROW
BEGIN
    DECLARE v_wh INT;  DECLARE v_available INT;
    DECLARE v_name VARCHAR(100);  DECLARE v_msg VARCHAR(255);

    SELECT warehouse_id INTO v_wh FROM sales_order WHERE so_id = NEW.so_id;

    SELECT COALESCE(MAX(quantity), 0) INTO v_available      -- 0 if there is no stock row
      FROM stock WHERE product_id = NEW.product_id AND warehouse_id = v_wh;

    IF v_available < NEW.quantity THEN
        SELECT name INTO v_name FROM product WHERE product_id = NEW.product_id;
        SET v_msg = CONCAT('Insufficient stock for "', v_name, '": available ',
                           v_available, ', requested ', NEW.quantity);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;   -- user-defined error
    END IF;
END''')}
<p><code>SIGNAL SQLSTATE '45000'</code> raises a user-defined error. The INSERT fails, and MySQL reports error number 1644 with our
message, which Flask shows to the user word for word.</p>
<h2>Trigger 2: reducing stock</h2>
{code('''CREATE TRIGGER trg_so_item_reduce_stock
AFTER INSERT ON so_item
FOR EACH ROW
BEGIN
    DECLARE v_wh INT;
    SELECT warehouse_id INTO v_wh FROM sales_order WHERE so_id = NEW.so_id;
    UPDATE stock SET quantity = quantity - NEW.quantity
     WHERE product_id = NEW.product_id AND warehouse_id = v_wh;
    INSERT INTO stock_movement (product_id, warehouse_id, movement_type, quantity, ref_type, ref_id)
    VALUES (NEW.product_id, v_wh, 'OUT', NEW.quantity, 'SO', NEW.so_id);
END''')}
<h2>Trigger 4: receiving goods, with an upsert</h2>
{code('''INSERT INTO stock (product_id, warehouse_id, quantity)
SELECT pi.product_id, NEW.warehouse_id, pi.quantity
  FROM po_item pi WHERE pi.po_id = NEW.po_id
ON DUPLICATE KEY UPDATE quantity = stock.quantity + pi.quantity;''')}
<p><code>INSERT … ON DUPLICATE KEY UPDATE</code> is an <b>upsert</b>: insert a new stock row, or, if that (product, warehouse) pair
already exists (a duplicate primary key), add to its quantity instead.</p>
{trap("Why use BEFORE for the check but AFTER for the stock update? A BEFORE trigger can still stop the row from being written. The AFTER trigger should only run once the line is really saved, so stock is never reduced for a line that failed.")}
{trap("The triggers are created after the sample data is loaded (file 04 runs after file 02). Otherwise loading 813 historical order lines would fire them and change the stock a second time.")}
{say("“A trigger runs automatically on insert, update or delete. Our BEFORE trigger on so_item checks stock and uses SIGNAL to reject an order line if there isn't enough; the AFTER trigger reduces stock and writes the audit log. On purchase orders, receiving a PO adds the goods to stock with an upsert.”")}
""")

# ---------------------------------------------------------------- 12
ch12 = chapter(12, "Stored procedures, the function, and transactions", "B R Adithya", [
    "Procedure versus function versus trigger",
    "place_sales_order, line by line",
    "Transactions and ACID, using our own sale",
], f"""
<p>A <b>stored procedure</b> is a named block of SQL saved inside the database and run with <code>CALL</code>. It can take
<b>IN</b> parameters, return values through <b>OUT</b> parameters, use variables, IF and loops, and control transactions. A
<b>function</b> returns one value and can be used inside a SELECT.</p>
{table(["", "Trigger", "Stored procedure", "Function"], [
    ["Runs when", "automatically, on INSERT/UPDATE/DELETE", "only when called: <code>CALL …</code>", "inside an expression: <code>SELECT fn(…)</code>"],
    ["Parameters", "none (uses NEW and OLD)", "IN, OUT, INOUT", "IN only"],
    ["Returns", "nothing", "OUT parameters, result sets", "exactly one value"],
    ["Transactions", "cannot COMMIT or ROLLBACK", "can", "cannot"],
    ["Ours", "4 triggers", "<code>place_sales_order</code>, <code>receive_purchase_order</code>", "<code>fn_profit_margin</code>"],
])}
<h2>place_sales_order</h2>
{code('''CREATE PROCEDURE place_sales_order(
    IN  p_customer_id  INT,
    IN  p_warehouse_id INT,
    IN  p_items        JSON,         -- '[{"product_id":1,"qty":5},{"product_id":4,"qty":2}]'
    OUT p_so_id        INT)
BEGIN
    DECLARE i INT DEFAULT 0;  DECLARE n INT;
    DECLARE v_pid INT;  DECLARE v_qty INT;  DECLARE v_price DECIMAL(10,2);

    DECLARE EXIT HANDLER FOR SQLEXCEPTION    -- on ANY error below:
    BEGIN
        ROLLBACK;                            --   undo everything
        RESIGNAL;                            --   and pass the original error up
    END;

    IF NOT EXISTS (SELECT 1 FROM customer WHERE customer_id = p_customer_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Customer does not exist.';
    END IF;
    SET n = JSON_LENGTH(p_items);
    IF n IS NULL OR n = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'An order needs at least one item.';
    END IF;

    START TRANSACTION;
        INSERT INTO sales_order (customer_id, warehouse_id, order_date, status)
        VALUES (p_customer_id, p_warehouse_id, CURDATE(), 'CONFIRMED');
        SET p_so_id = LAST_INSERT_ID();          -- the new order number

        WHILE i < n DO                           -- one so_item row per JSON element
            SET v_pid = JSON_EXTRACT(p_items, CONCAT('$[', i, '].product_id'));
            SET v_qty = JSON_EXTRACT(p_items, CONCAT('$[', i, '].qty'));
            SELECT selling_price INTO v_price FROM product WHERE product_id = v_pid;
            INSERT INTO so_item (so_id, product_id, quantity, unit_price)
            VALUES (p_so_id, v_pid, v_qty, v_price);   -- triggers 1 and 2 fire here
            SET i = i + 1;
        END WHILE;
    COMMIT;
END''')}
<p><b>Why JSON?</b> An order has any number of items, but a procedure has a fixed list of parameters. Passing the items as one JSON
array lets one CALL carry the whole order. Flask calls it with <code>cursor.callproc("place_sales_order", (1, 1, items_json, 0))</code>
and reads the order number back from the 4th (OUT) value.</p>
<p><code>receive_purchase_order(po_id)</code> checks that the PO exists and is PENDING, then in a transaction sets its status to
RECEIVED, which fires triggers 3 and 4.</p>
<h2>The function</h2>
{code('''CREATE FUNCTION fn_profit_margin(p_product_id INT) RETURNS DECIMAL(6,2)
READS SQL DATA
BEGIN
    DECLARE v_margin DECIMAL(6,2);
    SELECT ROUND((selling_price - cost_price) / selling_price * 100, 2) INTO v_margin
      FROM product WHERE product_id = p_product_id;
    RETURN v_margin;
END
-- usage:  SELECT name, fn_profit_margin(product_id) FROM product;''')}

<h2>Transactions and ACID</h2>
<p>A <b>transaction</b> is a group of statements that succeed or fail <i>together</i>. A sale touches several tables (sales_order,
so_item, stock, stock_movement); a half-saved sale would be a disaster. ACID names the four guarantees:</p>
{table(["Property", "Meaning", "In StockSense"], [
    ["Atomicity", "All or nothing", "If the 3rd line of an order fails the stock check, the handler rolls back the header and lines 1 and 2 too"],
    ["Consistency", "Every transaction takes the database from one valid state to another", "CHECK, FK and the triggers keep stock ≥ 0 and every reference valid"],
    ["Isolation", "Transactions running at once don't see each other's unfinished work", "InnoDB's default level, REPEATABLE READ; row locks while stock is updated"],
    ["Durability", "Once committed, it survives a crash or power cut", "InnoDB writes to its redo log before COMMIT returns"],
])}
{plain("Withdrawing cash at an ATM: the bank must reduce your balance <i>and</i> give you the notes. If the machine jams after reducing the balance, the whole thing is reversed. That is atomicity. A sale in StockSense works the same way.")}
{trap("A rolled-back INSERT still uses up its AUTO_INCREMENT number, so order numbers can have gaps (e.g. 251 then 253). That is normal and correct.")}
{say("“place_sales_order inserts the order header and every line inside one transaction. The trigger checks stock for each line; if any line fails, the EXIT HANDLER rolls back the whole order and RESIGNAL passes the error to Flask. That is atomicity.”")}
""")

# ---------------------------------------------------------------- 13
chart_parts = []
for i, c in enumerate(CHARTS, 1):
    chart_parts.append(f"""<div class="chart">
<h3>{i}. {esc(c['title'])}</h3>
{fig(asset('web/charts/' + c['id'] + '.png'), 'SQL used: ' + esc(c['concept']), 'chartimg')}
<p><b>Finding:</b> {esc(c['insight'])}</p></div>""")
ch13 = chapter(13, "Data analysis: the sample data and 8 insights", "B R Adithya", [
    "How the 24 months of sample data were made",
    "The 8 business charts and what each one tells the owner",
], f"""
<h2>Where the data comes from</h2>
<p>The sample data is not random rows. <code>tools/generate_seed.py</code> runs a small <b>day-by-day simulation</b> of the business from
1 December 2024 to 28 November 2026 and writes <code>sql/02_seed.sql</code>:</p>
<ol><li>Fixed master data: 10 categories, 63 products, 10 suppliers, 4 warehouses, 45 shops in Karnataka and 5 other states.</li>
<li>About 875 sales orders over two years with real seasonal patterns: a winter peak, a Diwali peak, a school-reopening peak,
and about 29% growth in the second year.</li>
<li>Each day it receives purchase orders due that day, ships that day's sales from stock, and on review days raises purchase
orders for anything running low.</li>
<li>Every stock change is also written to <code>stock_movement</code>, so opening stock + IN − OUT always equals the final stock.</li></ol>
<p>Patterns were built in on purpose, so the analysis has something to find: Ludhiana Woollen Mills is usually late; one supplier
improves and another gets worse in year 2; 4 products never sell; a short-lived fad product; discontinued and newly launched lines;
a fourth warehouse opened in June 2026; shops without a GSTIN; a shop lost after year 1 and new shops in year 2; overdue purchase
orders; woollen socks spike in winter; a 3% price rise every July. <code>random.seed(42)</code> makes the output identical every time.</p>
{plain("Each chart below starts as an SQL query. Python (pandas) receives the rows, does a little arithmetic like running totals, and matplotlib draws the picture. SQL fetches and summarises; Python only draws.")}
<h2>The 8 insights</h2>
{''.join(chart_parts)}
""")

# ---------------------------------------------------------------- 14
ch14 = chapter(14, "The backend: Flask and db.py", "Gagan Gowda S", [
    "Routes: which URL runs which function",
    "How Python talks to MySQL, and why it is safe",
    "How database errors become friendly messages",
], f"""
<h2>Routes</h2>
<p>Flask maps each URL to a Python function with <code>@app.route</code>. GET requests show a page; POST requests change data.</p>
{table(["URL", "Function", "What it does"], [
    ["<code>/</code>", "dashboard()", "KPI cards and charts; reads <code>?days=30/90/365</code>"],
    ["<code>/products</code>", "products()", "List and search, from <code>v_current_stock</code>"],
    ["<code>/products/new</code>, <code>/products/&lt;id&gt;/edit</code>", "product_new(), product_edit()", "Form; INSERT or UPDATE with <code>execute()</code>"],
    ["<code>/products/&lt;id&gt;/delete</code> (POST)", "product_delete()", "DELETE; FK RESTRICT may refuse it"],
    ["<code>/sales/new</code>", "sales_new()", "Form; on POST calls <code>place_sales_order</code>"],
    ["<code>/purchase-orders</code>", "purchase_orders()", "List of POs with value"],
    ["<code>/purchase-orders/&lt;id&gt;/receive</code> (POST)", "po_receive()", "Calls <code>receive_purchase_order</code>"],
    ["<code>/low-stock</code>", "low_stock()", "<code>SELECT * FROM v_low_stock</code>"],
    ["<code>/reports</code>", "reports()", "Runs a query from 06_queries.sql and shows its SQL"],
    ["<code>/insights</code>", "insights()", "The 8 charts and findings"],
    ["<code>/about</code>", "about()", "Team, and object counts from information_schema"],
])}
<h2>db.py: the only file that talks to MySQL</h2>
{code('''def query(sql, params=None):
    """Run a SELECT and return all rows as a list of dictionaries."""
    conn = get_connection()                  # settings come from .env
    try:
        cur = conn.cursor(dictionary=True)   # row["column_name"]
        cur.execute(sql, params or ())
        return cur.fetchall()
    finally:
        conn.close()                         # always close, even after an error

def execute(sql, params=None):
    """INSERT / UPDATE / DELETE: commit, or roll back on error."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()''')}
<p>There are four helpers: <code>query</code> (many rows), <code>query_one</code> (first row or None), <code>execute</code> (changes)
and <code>call_procedure</code> (CALL a stored procedure and read its OUT values). No ORM: every SQL statement is written by hand,
which makes the project easy to explain.</p>
<h2>Parameterized queries stop SQL injection</h2>
{code('''# SAFE: the value travels separately from the SQL text
query("SELECT * FROM product WHERE name LIKE %s", ("%" + text + "%",))

# UNSAFE (never done): the value becomes part of the SQL itself
query("SELECT * FROM product WHERE name LIKE '%" + text + "%'")''')}
<p>If someone types <code>' OR 1=1 --</code> into the search box, the unsafe version would turn it into SQL and return (or, with other
input, delete) everything. With <code>%s</code>, the connector sends the text as a plain value, so MySQL searches for products literally
named <code>' OR 1=1 --</code> and finds none.</p>
<h2>Turning MySQL errors into messages</h2>
{code('''def db_error_message(err):
    if err.errno == 1644:  return err.msg     # our SIGNAL from a trigger or procedure
    if err.errno == 1451:  return "This record is used by other records ..., so it cannot be deleted."
    if err.errno == 1062:  return "Duplicate value: " + err.msg    # UNIQUE / PRIMARY KEY
    if err.errno == 3819:  return "A rule was broken: " + err.msg  # CHECK constraint
    return f"Database error {err.errno}: {err.msg}"''')}
<p>Flask shows these with <code>flash()</code> as a coloured alert at the top of the page. The database decides what is allowed; Flask
only explains it to the user.</p>
<h2>Configuration and secrets</h2>
<p>The MySQL host, user and password are read from a <code>.env</code> file with python-dotenv. That file is listed in
<code>.gitignore</code>, so the password never goes to GitHub.</p>
""")

# ---------------------------------------------------------------- 15
ch15 = chapter(15, "The frontend: templates, Bootstrap and Chart.js", "Gagan Gowda S", [
    "How Jinja2 templates turn rows into HTML",
    "Bootstrap and our own stylesheet",
    "How chart data gets from SQL to Chart.js",
    "The online version in the browser",
], f"""
<h2>Jinja2 templates</h2>
<p>A template is an HTML file with placeholders. Flask fills them with data from SQL: <code>{{{{ value }}}}</code> prints a value and
<code>{{% for … %}}</code> repeats a block for each row. Every page <i>extends</i> <code>base.html</code>, which holds the menu and footer
once for all pages.</p>
{code('''{% extends "base.html" %}
{% block content %}
<table class="table">
  {% for p in products %}
  <tr><td>{{ p.sku }}</td><td>{{ p.product_name }}</td><td>{{ p.total_qty }}</td></tr>
  {% endfor %}
</table>
{% endblock %}''')}
{trap("Jinja2 escapes values automatically, so a product named &lt;script&gt; is shown as text, not run as code. This protects against cross-site scripting (XSS).")}
<h2>Bootstrap and our stylesheet</h2>
<p>Bootstrap 5 provides the grid (rows and columns that rearrange on phones), cards, buttons, tables, forms, the collapsing phone menu
and the Analysis drop-down. <code>static/css/style.css</code> holds our own look: the navy menu bar, blue accents, KPI cards and status
dots. Bootstrap and Chart.js are saved in <code>static/vendor/</code>, so the app works without internet during the demo.</p>
<h2>From SQL to a chart</h2>
<ol class="steps"><li>The <code>dashboard()</code> route runs SQL, for example monthly revenue from <code>v_monthly_sales</code>.</li>
<li>It builds Python lists: labels (months) and values (revenue).</li>
<li>The template writes them into the page as JSON: <code>{{{{ charts | tojson }}}}</code>.</li>
<li>Chart.js in the browser reads that JSON and draws the bars.</li></ol>
<h2>The online version</h2>
<p><code>web/index.html</code> contains every page as a JavaScript function. The part of the address after <code>#</code>
(<code>#dashboard</code>, <code>#products</code> …) decides which function draws the page; this is called hash routing.
<b>sql.js</b> is SQLite compiled to WebAssembly, so a real SQL database runs inside the browser. It loads the same schema, seed data,
views and triggers from <code>web/schema.txt</code>, <code>seed.txt</code> and <code>logic.txt</code>. Changes are kept in the browser's
storage, and a button resets the data.</p>
""")

# ---------------------------------------------------------------- 16
ch16 = chapter(16, "Limitations and future scope", "everyone", [
    "Honest limits of the project",
    "What we would add next",
], f"""
<h2>Limitations</h2>
<ul>
<li><b>No login.</b> Anyone who can open the app can change data. A real deployment needs user accounts and roles (owner, clerk).</li>
<li><b>No invoices, payments or GST returns.</b> StockSense tracks stock and sales value, not accounting.</li>
<li><b>One price per product.</b> No discounts or customer-specific prices.</li>
<li><b>No transfers between warehouses.</b> Stock moves only through purchases and sales.</li>
<li><b>Sample data is simulated,</b> not from a real shop, though it follows realistic patterns.</li>
<li><b>No automatic reorder.</b> The Low stock page suggests, but a person raises the purchase order.</li>
</ul>
<h2>Future scope</h2>
<ul>
<li>Login with roles, using MySQL users and GRANT, plus a login page in Flask.</li>
<li>Warehouse transfers as a new movement type, handled by a procedure and triggers.</li>
<li>Demand forecasting from the 12-month history, to suggest reorder levels per season.</li>
<li>Barcode scanning for SKUs, and GST invoice generation.</li>
<li>Deploying to a cloud server with a managed MySQL database.</li>
</ul>
{say("“The main limitation is that there is no login yet, so anyone with the link can change data. The next step would be user roles with MySQL GRANT and a login page, followed by warehouse transfers and seasonal demand forecasting.”")}
""")

# ---------------------------------------------------------------- 17
ch17 = chapter(17, "The five-minute demo script", "everyone", [
    "What to click, in which order, and what to say",
], f"""
<p>Use the Flask + MySQL version if MySQL is installed and working on the demo laptop; otherwise the online version (in the
<code>web</code> folder, run <code>python -m http.server 8765</code> and open <code>http://localhost:8765</code>). Practise this exact
order at least twice.</p>
{table(["#", "Do this", "Say this"], [
    ["1", "Open the <b>Dashboard</b>", "“This is the owner's morning view: 61 active products, ₹17.7 lakh of stock, 6 items low on stock, 5 of them already on order. The charts show stock in and out per week and stock per warehouse.”"],
    ["2", "Open <b>Products</b>, search “thermal”", "“Products come from the view v_current_stock, which joins products, categories and stock across all four warehouses.”"],
    ["3", "Try to <b>delete</b> a product that was sold", "“MySQL refuses: so_item references it with ON DELETE RESTRICT, so sales history can never be lost.”"],
    ["4", "<b>+ New sale</b> → <i>Fill the “not enough stock” example</i> → Place order", "“Line 2 asks for 25 Zari Thread Gold, but Mysuru has 0. Trigger 1 raised an error with SIGNAL, and the procedure rolled back the whole order, including line 1. Nothing was saved: that is atomicity.”"],
    ["5", "Change the quantity to one that fits → Place order", "“Now the order is saved. Look at Latest stock movements on the right: trigger 2 has already reduced stock and written OUT rows.”"],
    ["6", "<b>Purchase orders</b> → Mark received on a PENDING one", "“Trigger 4 adds every line to stock with an upsert and logs IN movements; trigger 3 fills the received date.”"],
    ["7", "<b>Low stock</b>", "“This is the view v_low_stock, built on v_current_stock. It suggests how much to order and from the cheapest supplier.”"],
    ["8", "<b>Analysis → Reports</b>, run Q18 and open Show SQL", "“Every report shows its SQL. Q18 uses the window function RANK() OVER PARTITION BY category.”"],
    ["9", "<b>Analysis → Insights</b>", "“SQL summarises the data, Python draws it. For example, Ludhiana Woollen Mills is on time only 14% of the time, so orders to them should go earlier.”"],
    ["10", "<b>About</b>", "“The object counts are read live from information_schema: 12 tables, 6 views, 4 triggers, 2 procedures, 1 function.”"],
])}
{trap("If MySQL refuses to start during the viva, don't panic: switch to the online version, which has the same tables, views, triggers and data, and say so.")}
""")

# ---------------------------------------------------------------- 18
GLOSSARY = [
    ("ACID", "Atomicity, Consistency, Isolation, Durability: the four guarantees of a transaction"),
    ("Aggregate function", "Computes one value from many rows: COUNT, SUM, AVG, MIN, MAX"),
    ("Aggregation (ER)", "Treating a relationship as an entity so it can take part in another relationship (STOCK)"),
    ("Anomaly", "A problem caused by redundant data: insertion, update or deletion anomaly"),
    ("Attribute", "A property of an entity; a column"),
    ("AUTO_INCREMENT", "MySQL generates the next number for a surrogate key"),
    ("B+ tree", "The balanced tree structure InnoDB uses for indexes"),
    ("BCNF", "Boyce-Codd Normal Form: every determinant is a candidate key"),
    ("Candidate key", "A minimal set of columns that identifies a row"),
    ("Cardinality", "How many rows can be linked on each side of a relationship: 1:1, 1:N, M:N"),
    ("CHECK", "A constraint: a condition every row must satisfy"),
    ("COMMIT / ROLLBACK", "Make a transaction's changes permanent / undo them"),
    ("Correlated subquery", "A subquery that uses a column of the outer query; runs once per outer row"),
    ("CTE", "Common Table Expression: a named temporary result, WITH name AS (…)"),
    ("DDL / DML", "Statements that define structure / that read and change data"),
    ("Derived attribute", "A value that can be computed, so it is not stored (order total)"),
    ("Derived table", "A subquery in the FROM clause; must have an alias"),
    ("Entity", "A thing we store data about; becomes a table"),
    ("Foreign key", "A column whose value must exist as a key in another table"),
    ("Functional dependency", "X → Y: equal X values always have equal Y values"),
    ("Index", "A structure that finds rows quickly without scanning the whole table"),
    ("InnoDB", "MySQL's default storage engine: transactions, row locks, foreign keys"),
    ("Junction table", "A table that implements an M:N relationship; its key combines two foreign keys"),
    ("ORM", "Object-Relational Mapper: a library that writes SQL for you. We did not use one"),
    ("Parameterized query", "SQL with %s placeholders; values sent separately, preventing SQL injection"),
    ("Participation", "Total (every row must take part) or partial (optional)"),
    ("Primary key", "The chosen key: unique, never NULL"),
    ("Redundancy", "The same fact stored more than once"),
    ("Referential integrity", "Every foreign key value points to a row that exists"),
    ("SIGNAL", "Raises a user-defined error from SQL code; SQLSTATE '45000'"),
    ("SQL injection", "An attack where user input is executed as SQL"),
    ("Stored procedure", "Named SQL code saved in the database and run with CALL"),
    ("Surrogate key", "A made-up number used as the primary key"),
    ("Transaction", "A group of statements that succeed or fail together"),
    ("Trigger", "SQL that runs automatically on INSERT, UPDATE or DELETE"),
    ("Upsert", "Insert, or update if the key already exists: INSERT … ON DUPLICATE KEY UPDATE"),
    ("View", "A saved SELECT used like a table; stores no data"),
    ("Weak entity", "An entity identified only through its owner (an order line)"),
    ("Window function", "Computes over a set of rows without collapsing them: RANK, LAG, SUM OVER"),
]
ch18 = chapter(18, "Glossary", "", ["Every technical term in this guide, in one line"],
               '<dl class="gloss">' + "".join(f"<dt>{esc(a)}</dt><dd>{esc(b)}</dd>" for a, b in GLOSSARY) + "</dl>")

# ---------------------------------------------------------------- 19  viva questions
Q = [
 ("About the project", [
  ("Explain your project in one minute.", "StockSense is an inventory and supply-chain database for a socks-and-threads wholesaler in Bengaluru with 4 warehouses, 45 retail customers and 10 suppliers. It replaces an Excel register with 12 normalized tables in MySQL. Stock is kept correct automatically by triggers and a transactional stored procedure, and 39 SQL reports plus 8 charts answer business questions. A Flask web app is the front end."),
  ("Why did you choose this topic?", "Inventory is a real problem for small Indian wholesalers who still use registers or Excel, and it naturally needs every DBMS topic in the syllabus: entities with M:N relationships, constraints, transactions (a sale touches 4 tables), triggers for stock, and analysis queries."),
  ("Who are the users of your system?", "The owner (dashboard, insights, reports), the sales clerk (new sale), and the store-keeper (purchase orders, receiving goods, low stock)."),
  ("What problem does the old Excel register have?", "Repeating groups in cells, the same shop and product details typed again and again, update/insert/delete anomalies, no rules stopping wrong data, no all-or-nothing saving, and slow answers to questions."),
  ("What is the most important feature of your project?", "Stock can never become wrong: a sale goes through one stored procedure in a transaction, a BEFORE trigger refuses lines without enough stock, an AFTER trigger reduces stock and logs it, and a failure anywhere rolls back the whole order."),
  ("Is the data real?", "No. It is generated by our Python script as a day-by-day simulation of 24 months, with realistic seasonal patterns and some deliberate problems (a late supplier, items that never sell), so the analysis has real things to find. random.seed(42) makes it reproducible."),
  ("How many tables, views, triggers and procedures do you have?", "12 tables, 6 views, 4 triggers, 2 stored procedures, 1 function, 39 report queries, 6 extra indexes."),
  ("What did you learn from this project?", "How a design moves from an ER diagram to normalized tables, and that the database itself should enforce business rules (constraints, triggers, transactions) rather than the application."),
 ]),
 ("Database basics", [
  ("What is a DBMS? Give examples.", "Software that stores, organises and controls access to a database: MySQL, PostgreSQL, Oracle, SQL Server, SQLite."),
  ("What is the difference between a database and a DBMS?", "The database is the data itself (our stocksense tables); the DBMS is the software that manages it (MySQL)."),
  ("What is an RDBMS?", "A DBMS that stores data in tables (relations) linked by keys, and is queried with SQL. MySQL is an RDBMS."),
  ("Advantages of a DBMS over a file system?", "Less redundancy, integrity constraints, concurrent access, transactions and recovery, security and permissions, and a query language."),
  ("What is a schema and what is an instance?", "The schema is the structure (table definitions); an instance is the data in it at one moment. Our schema is 01_schema.sql; today's rows are an instance."),
  ("What are the three levels of data abstraction?", "Physical (how data is stored on disk), logical (tables and relationships: our schema), and view (what a user sees: our 6 views)."),
  ("What is data independence?", "Changing one level without affecting the one above: e.g. adding an index (physical) doesn't change any query (logical)."),
  ("What is metadata? Where did you use it?", "Data about data. MySQL keeps it in information_schema; our About page counts tables, views, triggers and routines from there."),
  ("What is a tuple, an attribute and a domain?", "A tuple is a row, an attribute is a column, and a domain is the set of allowed values for a column (e.g. status IN PENDING, RECEIVED, CANCELLED)."),
  ("What is the degree and cardinality of a table?", "Degree is the number of columns; cardinality is the number of rows. product has degree 9 and cardinality 31."),
 ]),
 ("Keys and constraints", [
  ("Difference between primary key and unique key?", "Both forbid duplicates. A table has one primary key and it can't be NULL; it can have many UNIQUE keys and they may be NULL (customer.gstin)."),
  ("Super key vs candidate key vs primary key?", "Super key: any unique set of columns. Candidate key: a minimal super key. Primary key: the candidate key chosen. product has candidate keys product_id and sku; product_id is the PK."),
  ("Why use product_id when sku is already unique?", "A surrogate key is short, never changes and makes joins fast; a natural key like SKU can be renamed or mistyped. We keep sku UNIQUE so it still can't repeat."),
  ("What is a composite key? Example?", "A key of two or more columns. stock(product_id, warehouse_id): neither alone is unique, the pair is."),
  ("What is a composite foreign key? Do you have one?", "A foreign key of several columns. stock_movement(product_id, warehouse_id) references stock(product_id, warehouse_id), so every movement belongs to a real stock row."),
  ("What is referential integrity?", "Every foreign key value must match an existing primary key. You can't create an order for customer 99 if customer 99 doesn't exist."),
  ("ON DELETE CASCADE vs RESTRICT vs SET NULL?", "CASCADE deletes children with the parent (order lines with the order). RESTRICT refuses the delete while children exist (a sold product). SET NULL keeps the children but blanks the FK; we didn't need it."),
  ("Which constraints did you use?", "PRIMARY KEY, FOREIGN KEY, NOT NULL, UNIQUE, CHECK and DEFAULT. Examples: CHECK (selling_price >= cost_price), CHECK (quantity >= 0), a GSTIN format check with REGEXP_LIKE, DEFAULT 'PENDING'."),
  ("Can a UNIQUE column have NULLs?", "Yes, and MySQL allows several NULLs. Small unregistered shops have no GSTIN, so customer.gstin is NULL for them but still UNIQUE when given."),
  ("What happens if a CHECK constraint is violated?", "MySQL rejects the statement with error 3819, e.g. Check constraint 'chk_stock_qty' is violated. Flask shows “A rule was broken”."),
  ("Why DECIMAL for money and not FLOAT?", "FLOAT is binary and approximate (0.1 + 0.2 ≠ 0.3). DECIMAL(10,2) stores exact digits, which money needs."),
  ("Why CHAR(15) for GSTIN but VARCHAR for names?", "A GSTIN is always exactly 15 characters, so fixed length fits; names vary in length, so VARCHAR saves space."),
 ]),
 ("ER model", [
  ("What is an ER diagram?", "A diagram of the entities, their attributes and the relationships between them, drawn before creating tables. Ours uses Chen notation: 8 entities, 10 relationships."),
  ("What is the difference between an entity and an entity set?", "An entity is one thing (the shop Ganesh Hosiery); an entity set is all of them (CUSTOMER)."),
  ("What is cardinality? Give one of each kind from your project.", "The number of linked rows on each side. 1:N: a customer places many orders. M:N: products and suppliers. We have no 1:1."),
  ("What is participation?", "Whether every row must take part. Every product must belong to a category (total, double line); a new customer may have no orders yet (partial)."),
  ("What is a weak entity? Do you have one?", "An entity that can't be identified without its owner. An order line (so_item, po_item) needs its order's id; its key is (so_id, product_id) and it is deleted with the order."),
  ("What is a derived attribute?", "One that can be computed from others, so it isn't stored. order_total is derived from the order lines; the view v_order_totals computes it."),
  ("What is aggregation in ER?", "Treating a relationship as an entity. STORED_IN (product in warehouse) becomes STOCK, and STOCK_MOVEMENT is linked to it through LOGS."),
  ("How is an M:N relationship turned into tables?", "Create a junction table whose primary key is the two foreign keys together, and put the relationship's attributes in it: product_supplier(product_id, supplier_id, supply_price, lead_time_days)."),
  ("Where do relationship attributes go?", "In the junction table, because they depend on both sides. supply_price depends on the product and the supplier."),
  ("Composite, multivalued and derived attributes: examples?", "Composite: an address made of city and state. Multivalued: several phone numbers (we avoided it: one phone per shop). Derived: order_total."),
 ]),
 ("Normalization", [
  ("What is normalization and why do it?", "Splitting tables so each fact is stored once. It removes redundancy and the insertion, update and deletion anomalies."),
  ("Explain insertion, update and deletion anomalies with your data.", "Insertion: a new shop can't be added without a fake order. Update: a shop's phone stored in 30 rows gets changed in only 29. Deletion: deleting Hubballi Vastra Bhandar's only order loses the shop's details."),
  ("What is a functional dependency?", "X → Y: rows with the same X always have the same Y. sku → product_name."),
  ("Define 1NF, 2NF, 3NF and BCNF.", "1NF: atomic values, no repeating groups. 2NF: 1NF and no partial dependency on part of a composite key. 3NF: 2NF and no transitive dependency. BCNF: every determinant is a candidate key."),
  ("What is a partial dependency? Example?", "A non-key column depending on only part of a composite key. In (order_no, sku), product_name depends only on sku."),
  ("What is a transitive dependency? Example?", "Key → non-key → another non-key. order_no → shop_phone → shop_name, so shops got their own table."),
  ("Difference between 3NF and BCNF?", "3NF allows X → A if A is part of a candidate key; BCNF does not, every determinant must be a super key. Ours are all BCNF."),
  ("What normal form are your tables in?", "BCNF. In every table, the only determinants are the primary key and the UNIQUE candidate keys (sku, gstin, phone, category name)."),
  ("Is denormalization ever good?", "Yes, for read speed in reports or data warehouses. We kept the tables normalized and used views for convenient reading instead."),
  ("Doesn't so_item.unit_price duplicate product.selling_price?", "No, they are different facts: the price charged then, and the price now. After the 3% rise on 1 July 2026 they differ, and old invoices must not change."),
 ]),
 ("SQL queries", [
  ("Types of SQL commands?", "DDL (CREATE, ALTER, DROP, TRUNCATE), DML (SELECT, INSERT, UPDATE, DELETE), DCL (GRANT, REVOKE), TCL (COMMIT, ROLLBACK, SAVEPOINT)."),
  ("Types of joins?", "INNER (matching rows only), LEFT and RIGHT (all rows of one side), FULL OUTER (both; MySQL needs a UNION), CROSS (every combination), and a self join (a table with itself, Q05)."),
  ("How do you find products that were never sold?", "product LEFT JOIN so_item, then WHERE so_item.product_id IS NULL (Q03). It finds 3 products."),
  ("What is a self join? Where did you use it?", "Joining a table to itself. Q05 joins so_item to itself on the same so_id to find products bought together."),
  ("WHERE vs HAVING?", "WHERE filters rows before grouping; HAVING filters groups after GROUP BY and can use aggregates, e.g. HAVING SUM(...) > 100000 in Q14."),
  ("What is a subquery? A correlated subquery?", "A query inside another. A correlated subquery uses the outer query's columns and runs once per outer row, like Q09's average price of the same category."),
  ("IN vs EXISTS?", "IN checks a value against a list; EXISTS only checks whether any row exists and stops at the first. EXISTS is often faster on large data, and NOT EXISTS is safe with NULLs."),
  ("Why can NOT IN return nothing?", "If the subquery returns a NULL, “x NOT IN (…, NULL)” is never true, so no rows come back. Use NOT EXISTS or make sure the column is NOT NULL."),
  ("What is a CTE?", "A Common Table Expression, WITH name AS (…): a named temporary result that makes a long query readable. Q17 uses last_sale."),
  ("What is a window function? How is it different from GROUP BY?", "It calculates across related rows but keeps every row. GROUP BY gives one row per group. Q18 RANK() OVER (PARTITION BY category), Q19 running SUM() OVER, Q20 LAG()."),
  ("RANK vs DENSE_RANK vs ROW_NUMBER?", "With a tie for first: RANK 1,1,3; DENSE_RANK 1,1,2; ROW_NUMBER 1,2,3."),
  ("COUNT(*) vs COUNT(column) vs COUNT(DISTINCT column)?", "COUNT(*) counts rows; COUNT(col) skips NULLs; COUNT(DISTINCT col) counts different values. Q13 uses COUNT(DISTINCT so_id) to count orders, not lines."),
  ("DELETE vs TRUNCATE vs DROP?", "DELETE removes chosen rows, can be rolled back and fires triggers. TRUNCATE removes all rows quickly and resets AUTO_INCREMENT. DROP removes the table itself."),
  ("UNION vs UNION ALL?", "UNION removes duplicate rows; UNION ALL keeps them and is faster."),
  ("What does COALESCE do?", "Returns its first non-NULL argument. v_current_stock uses COALESCE(SUM(quantity), 0) so products with no stock show 0, not NULL."),
  ("What does the CASE expression do in Q16?", "SUM(CASE WHEN received_date > expected_date THEN 1 ELSE 0 END) counts the late purchase orders inside the same GROUP BY."),
 ]),
 ("Views, triggers, procedures", [
  ("What is a view? Does it store data?", "A saved SELECT used like a table. It stores no data; it re-runs on the current tables each time."),
  ("Why use views?", "To hide complex joins behind a simple name, reuse one definition in many pages, and restrict which columns a user can see."),
  ("Can you update a view?", "Only a simple one (single table, no GROUP BY, DISTINCT or aggregates). Ours use joins and GROUP BY, so they are read-only."),
  ("What is a materialized view?", "A view whose result is stored and refreshed periodically. MySQL doesn't have them; ours are normal views."),
  ("What is a trigger? BEFORE vs AFTER?", "SQL that runs automatically on INSERT, UPDATE or DELETE. A BEFORE trigger can check or change the row and can stop it; an AFTER trigger runs once the row is saved."),
  ("What are NEW and OLD?", "NEW is the row being inserted or the new version in an update; OLD is the row before an update or delete."),
  ("What does SIGNAL SQLSTATE '45000' do?", "Raises a user-defined error, which cancels the statement. Trigger 1 uses it to say “Insufficient stock for …: available 0, requested 25”."),
  ("Why are the triggers created after the seed data?", "So loading the historical order lines doesn't fire them and change the stock a second time."),
  ("Trigger vs stored procedure?", "A trigger runs automatically and has no parameters; a procedure runs only when called, takes IN/OUT parameters and can use COMMIT and ROLLBACK."),
  ("Procedure vs function?", "A procedure is called with CALL and returns values through OUT parameters; a function returns exactly one value and can be used inside SELECT, like fn_profit_margin."),
  ("Why is the item list passed as JSON?", "An order has any number of items, but a procedure has fixed parameters. One JSON array carries all the items in one CALL; JSON_LENGTH and JSON_EXTRACT read it."),
  ("What do EXIT HANDLER and RESIGNAL do?", "If any SQL error happens, the handler runs ROLLBACK and exits the procedure; RESIGNAL passes the original error on to Flask so the user sees the real reason."),
  ("What is DELIMITER $$ for?", "A procedure body has many semicolons. Changing the client's statement end to $$ lets the whole CREATE statement be sent at once."),
  ("What is an upsert?", "Insert, or update if the key already exists. Trigger 4 uses INSERT … ON DUPLICATE KEY UPDATE quantity = quantity + new quantity."),
 ]),
 ("Transactions, concurrency, indexes", [
  ("What is a transaction?", "A group of statements treated as one unit: all succeed (COMMIT) or none do (ROLLBACK)."),
  ("Explain ACID with your project.", "Atomicity: a failed line rolls back the whole order. Consistency: constraints and triggers keep stock ≥ 0. Isolation: two sales at once don't see each other's half-done work. Durability: after COMMIT the order survives a crash."),
  ("What if two clerks sell the last 5 units at the same time?", "InnoDB locks the stock row being updated, so the second sale waits. When it continues, it sees the new stock and the trigger stops it if not enough is left; the CHECK (quantity >= 0) is a final safety net."),
  ("What isolation levels exist? Which one does MySQL use?", "READ UNCOMMITTED, READ COMMITTED, REPEATABLE READ and SERIALIZABLE. InnoDB's default is REPEATABLE READ."),
  ("What are dirty reads, non-repeatable reads and phantoms?", "Dirty: reading uncommitted changes. Non-repeatable: the same row reads differently twice in one transaction. Phantom: new rows appear in a repeated range query."),
  ("What is a deadlock?", "Two transactions each wait for a lock the other holds. InnoDB detects it and rolls one back."),
  ("Why are there gaps in order numbers?", "A rolled-back insert still uses its AUTO_INCREMENT number. That is normal."),
  ("What is an index? Which ones did you create?", "A B+ tree that finds rows without scanning the table. We added indexes on product(name), customer(city), sales_order(order_date), sales_order(customer_id, order_date), purchase_order(status) and stock_movement(product_id, moved_at)."),
  ("Why not index every column?", "Every index slows INSERT, UPDATE and DELETE and uses space. We index only columns often searched, joined or sorted."),
  ("Clustered vs non-clustered index?", "In InnoDB the table is stored in primary-key order (clustered index); other indexes are secondary and point to the primary key."),
  ("How do you check if a query uses an index?", "Put EXPLAIN before the SELECT; it shows the index chosen and the number of rows examined."),
 ]),
 ("The application", [
  ("Explain your frontend and backend.", "Frontend: HTML from Jinja2 templates, Bootstrap 5 and Chart.js, running in the browser. Backend: Python Flask; each URL is a route function that runs SQL through db.py (mysql-connector) and renders a template. MySQL enforces the rules."),
  ("Why Flask and not Django?", "Flask is small and has no built-in ORM, so all our SQL is visible and explainable, which suits a DBMS project."),
  ("Why no ORM?", "An ORM writes SQL for you and hides it. For a DBMS course we wanted every query hand-written and visible."),
  ("How does Python connect to MySQL?", "mysql-connector-python opens a connection with the host, user and password from .env; db.py's helpers run queries with a cursor and close the connection."),
  ("What is SQL injection and how did you prevent it?", "Typing SQL into an input so it runs as code, like ' OR 1=1 --. We use parameterized queries (%s placeholders), so input is always sent as data."),
  ("How does Flask call a stored procedure?", "cursor.callproc(\"place_sales_order\", (customer, warehouse, items_json, 0)); the returned tuple holds the OUT parameter, the new order number."),
  ("How does a database error reach the user?", "Flask catches mysql.connector.Error; db_error_message maps 1644 (our SIGNAL), 1451 (FK), 1062 (duplicate) and 3819 (CHECK) to friendly text shown with flash()."),
  ("What is GET vs POST?", "GET fetches a page and should not change data; POST sends a form that changes data (new sale, delete, receive)."),
  ("What is Jinja2?", "Flask's template engine: {{ }} prints values, {% for %} loops over rows, and templates extend base.html. It escapes values to prevent XSS."),
  ("How does chart data get to Chart.js?", "The route builds Python lists from SQL, the template writes them as JSON with the tojson filter, and Chart.js draws them in the browser."),
  ("Where is the password stored?", "In a .env file read by python-dotenv. It is in .gitignore, so it is never uploaded."),
  ("What is the online version?", "The same app running fully in the browser: sql.js is SQLite compiled to WebAssembly, loaded with the same schema, data, views and triggers. Procedures are replaced by JavaScript transactions."),
 ]),
 ("Analysis and insights", [
  ("Give three insights from your data.", "December is the peak month (₹5.14 lakh in Dec 2025) and sales grew 28.8% in year 2; Ludhiana Woollen Mills is on time only 14% of the time; about ₹2.77 lakh is stuck in 6 products that have not sold in 180 days."),
  ("What is ABC analysis?", "Ranking products by revenue: A items bring most of it (here 17 products give 80.6%), C items little. A items must never run out."),
  ("How did you compute supplier on-time %?", "The view v_supplier_performance: for RECEIVED POs, SUM(CASE WHEN received_date <= expected_date THEN 1 ELSE 0 END) divided by COUNT, with NULLIF to avoid dividing by zero."),
  ("What is dead stock and how did you find it?", "Stock that isn't selling. Q17 uses a CTE for each product's last sale date and keeps products with stock and no sale in 180 days."),
  ("Why use Python if SQL already summarises the data?", "SQL fetches and aggregates; pandas does small steps like running totals and pivots, and matplotlib draws the charts."),
  ("What does the dashboard's inventory value change mean?", "Stock value today minus 30 days ago, computed from net stock_movement quantities × cost price. Here it fell 8.4%: more stock went out than came in."),
 ]),
 ("Tricky follow-ups", [
  ("Delete a customer who has orders. What happens?", "MySQL refuses (error 1451), because sales_order references the customer with ON DELETE RESTRICT. Order history is protected."),
  ("Set a product's selling price below its cost. What happens?", "CHECK (selling_price >= cost_price) rejects it with error 3819."),
  ("Insert an order line directly in MySQL, without the app. Is stock still checked?", "Yes. The rules are in triggers, so they run for every insert, whichever program sends it."),
  ("Receive the same purchase order twice?", "The procedure allows only PENDING POs, and trigger 3 refuses any change to a RECEIVED or CANCELLED PO, so stock can't be added twice."),
  ("What if the same product is picked on two lines of one sale?", "so_item's key is (so_id, product_id), so a second row would be a duplicate. Flask merges the two lines into one before calling the procedure."),
  ("Where is the order total stored?", "Nowhere: it is derived, computed by the view v_order_totals as SUM(quantity × unit_price)."),
  ("How would you add warehouse transfers?", "Add a TRANSFER reference type and a procedure that, in one transaction, subtracts from one stock row and adds to another, logging OUT and IN movements."),
  ("How would you add users and roles?", "A users table with hashed passwords and a role column, a login page in Flask, and MySQL users with GRANT giving each role only the privileges it needs."),
  ("If you had 10 lakh orders, what would you change?", "Check slow queries with EXPLAIN and add indexes, use pagination in lists, keep summary tables for reports, and partition sales_order by date."),
 ]),
]
qa_html = []
n = 0
for group, items in Q:
    qa_html.append(f'<h2 class="qg">{esc(group)}</h2>')
    for q, a in items:
        n += 1
        qa_html.append(f'<div class="qa"><div class="q"><span>{n}</span>{esc(q)}</div><div class="a">{esc(a)}</div></div>')
QCOUNT = n
ch19 = chapter(19, "Questions the professor may ask", "everyone", [
    f"{QCOUNT} likely viva questions, grouped by topic, each with a short answer",
    "Cover the answer, say yours out loud, then check",
], f"""<p>Answers are short on purpose: say the answer, then give the example from StockSense. Examiners care more about the example than
about a textbook definition.</p>{''.join(qa_html)}""")

# ---------------------------------------------------------------- revision sheet
rev = """
<section class="chapter rev" id="rev">
  <h1 data-toc="R">One-page revision sheet</h1>
  <div class="revgrid">
   <div><h3>The project</h3><p>Socks-and-threads wholesaler, Bengaluru. 4 warehouses, 45 shops, 10 suppliers, 63 products, 10 categories.
   24 months of data, Dec 2024 to Nov 2026. Sales ₹67.4 L, profit ₹14.2 L, year 2 +28.8%.</p></div>
   <div><h3>Counts</h3><p>12 tables · 6 views · 4 triggers · 2 procedures · 1 function · 39 queries · 8 charts · 6 extra indexes</p></div>
   <div><h3>12 tables</h3><p>category, product, supplier, product_supplier, warehouse, stock, customer, purchase_order, po_item,
   sales_order, so_item, stock_movement</p></div>
   <div><h3>ER</h3><p>8 entities, 10 relationships (4 M:N → junction tables). Weak: order lines. Aggregation: STOCK. Derived: order_total.</p></div>
   <div><h3>Normal forms</h3><p>1NF atomic · 2NF no partial dependency · 3NF no transitive dependency · BCNF every determinant a key. All tables BCNF.</p></div>
   <div><h3>Sale flow</h3><p>CALL place_sales_order → START TRANSACTION → sales_order → so_item → trigger 1 checks stock (SIGNAL) → trigger 2 reduces stock + OUT log → COMMIT, or EXIT HANDLER ROLLBACK + RESIGNAL.</p></div>
   <div><h3>Purchase flow</h3><p>CALL receive_purchase_order → UPDATE status RECEIVED → trigger 3 sets date / blocks closed POs → trigger 4 upserts stock + IN log.</p></div>
   <div><h3>Views</h3><p>v_current_stock, v_low_stock (view on a view), v_order_totals, v_monthly_sales, v_supplier_performance, v_product_sales</p></div>
   <div><h3>Query concepts</h3><p>Q01–06 joins (Q03 LEFT JOIN IS NULL, Q05 self join) · Q07–11 subqueries (IN, NOT IN, correlated, EXISTS, derived) · Q12–16 GROUP BY/HAVING/CASE · Q17 CTE · Q18 RANK · Q19 running SUM · Q20 LAG · Q21–26 BETWEEN, LIKE, IS NULL, IN, dates · Q27–33 CASE, UNION, ALL · Q34–39 HAVING, weekday, ROW_NUMBER, NTILE</p></div>
   <div><h3>Delete rules</h3><p>CASCADE: order → its lines, product → supplier links. RESTRICT: sold/purchased product, customer with orders, supplier with POs, stock history.</p></div>
   <div><h3>Errors Flask maps</h3><p>1644 SIGNAL · 1451 FK restrict · 1062 duplicate · 3819 CHECK</p></div>
   <div><h3>Headline insights</h3><p>December peak ₹5.14 L · Ludhiana 14% on time · ₹2.77 L dead stock · top 3 shops = 30% of revenue · woollen socks: 75% of sales in Nov–Jan</p></div>
   <div><h3>Stack</h3><p>MySQL 8 · Python Flask · mysql-connector (no ORM, %s parameters) · Jinja2 · Bootstrap 5 · Chart.js · pandas + matplotlib · sql.js online</p></div>
   <div><h3>Team</h3><p>Chirag: ER + normalization · Ayush: schema, views, queries · Adithya: triggers, procedures, insights · Gagan: frontend + backend. Guide: Antara Roy Choudhury.</p></div>
  </div>
</section>"""
CHAPTERS.append(("R", "One-page revision sheet", ""))

# ================================================================== styles
CSS = """
@page { size: A4; margin: 17mm 16mm 18mm 16mm; }
:root { --navy:#0f1d3d; --blue:#2563eb; --blue-d:#1d4ed8; --tint:#e8f0fe; --ink:#0f172a; --muted:#5b6b80; --rule:#dbe3ee; --paper:#f6f8fb; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin:0; font-family: Georgia, 'Times New Roman', serif; font-size: 10.4pt; line-height: 1.56; color: var(--ink); }
h1, h2, h3, .lbl, th, .ch-num, .qh, .q, .stats, .owner, .toc, figcaption, .more, .arch, dt, .cv-top, .cv-sub, .cv-kind, .cv-guide, .cv-team, .front-h { font-family: 'Segoe UI', Arial, sans-serif; }
p { margin: 0 0 7pt; }
ul, ol { margin: 0 0 8pt; padding-left: 18pt; }
li { margin-bottom: 2.5pt; }
code { font-family: Consolas, 'Courier New', monospace; font-size: 8.9pt; background: #eef2f8; padding: 0 2.5pt; border-radius: 2pt; color: #12284f; }
h2 { font-size: 13.5pt; color: var(--navy); margin: 15pt 0 6pt; font-weight: 600; break-after: avoid; }
h3 { font-size: 11pt; color: var(--navy); margin: 10pt 0 4pt; font-weight: 600; break-after: avoid; }
.lead { font-size: 11.4pt; line-height: 1.55; }

/* cover */
.cover { height: 258mm; display: flex; flex-direction: column; break-after: page; padding-top: 4mm; }
.cv-top { font-size: 8.8pt; color: var(--muted); letter-spacing: .01em; }
.cv-mark { margin-top: 30mm; width: 18mm; height: 18mm; border-radius: 4mm; background: var(--blue); position: relative; }
.cv-mark span { position: absolute; inset: 5mm; border: 1.6mm solid #fff; border-radius: 1.2mm; }
.cv-title { font-size: 54pt; line-height: 1; margin: 7mm 0 2mm; color: var(--navy); letter-spacing: -.02em; font-weight: 700; }
.cv-sub { font-size: 17pt; color: var(--blue-d); font-weight: 600; }
.cv-kind { margin-top: 13mm; font-size: 14pt; color: var(--ink); font-weight: 600; }
.cv-blurb { margin-top: 3mm; max-width: 150mm; color: #334155; font-size: 11pt; }
.cv-team { margin-top: auto; border-collapse: collapse; width: 100%; font-size: 10pt; }
.cv-team th { text-align: left; color: var(--muted); font-weight: 600; font-size: 8.6pt; border-bottom: 1.2pt solid var(--navy); padding: 4pt 6pt; }
.cv-team td { padding: 5pt 6pt; border-bottom: .6pt solid var(--rule); }
.cv-guide { margin-top: 6mm; font-size: 9.6pt; color: #334155; }

/* front + toc */
.front { break-after: page; }
.front-h { font-size: 18pt; color: var(--navy); margin: 0 0 8pt; font-weight: 700; }
.front .box { margin: 5pt 0; padding: 5pt 10pt; font-size: 9.4pt; }
.front p { font-size: 9.8pt; }
.toc .row { display: flex; align-items: baseline; gap: 6pt; padding: 1.6pt 0; border-bottom: .5pt solid var(--rule); font-size: 10pt; }
.toc .n { width: 16pt; color: var(--blue-d); font-weight: 700; }
.toc .t { flex: 1; }
.toc .o { color: var(--muted); font-size: 8.4pt; }
.toc .p { width: 22pt; text-align: right; font-weight: 600; }

/* chapter */
.chapter { break-before: page; }
.ch-head { display: flex; gap: 12pt; align-items: flex-start; border-bottom: 2pt solid var(--navy); padding-bottom: 8pt; margin-bottom: 10pt; }
.ch-num { font-size: 34pt; line-height: .95; font-weight: 700; color: var(--blue); min-width: 34pt; }
.ch-head h1 { font-size: 21pt; line-height: 1.15; margin: 2pt 0 3pt; color: var(--navy); font-weight: 700; }
.owner { font-size: 9pt; color: var(--muted); }
.learn { background: var(--paper); border-radius: 4pt; padding: 7pt 11pt 3pt; margin-bottom: 10pt; break-inside: avoid; }
.learn ul { margin: 2pt 0 4pt; font-size: 9.8pt; }
.lbl { font-size: 7.8pt; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--muted); margin-bottom: 2pt; }

/* boxes */
.box { border-radius: 4pt; padding: 7pt 11pt; margin: 9pt 0; break-inside: avoid; font-size: 10pt; }
.box.plain { background: #fff8e1; border-left: 3pt solid #d4a017; }
.box.plain .lbl { color: #8a6500; }
.box.say { background: var(--tint); border-left: 3pt solid var(--blue); }
.box.say .lbl { color: var(--blue-d); }
.box.trap { background: #fdeeee; border-left: 3pt solid #c0392b; }
.box.trap .lbl { color: #a12d22; }

/* tables */
table.grid { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.1pt; line-height: 1.4; }
table.grid th { background: var(--navy); color: #fff; text-align: left; font-weight: 600; padding: 4pt 6pt; font-size: 8.6pt; }
table.grid td { padding: 4pt 6pt; border-bottom: .6pt solid var(--rule); vertical-align: top; }
table.grid tr { break-inside: avoid; }
table.grid tbody tr:nth-child(even) td { background: #f8fafd; }
table.small { font-size: 8.3pt; }
table.small td, table.small th { padding: 3pt 4.5pt; }

/* code + results */
pre.code.long { break-inside: auto; }
.qtop { break-inside: avoid; }
pre.code { font-family: Consolas, 'Courier New', monospace; font-size: 8.2pt; line-height: 1.42; background: #0f1d3d; color: #e6edf7; padding: 8pt 10pt; border-radius: 4pt; white-space: pre-wrap; margin: 6pt 0 9pt; break-inside: avoid; }
.result { margin: 4pt 0 6pt; break-inside: avoid; }
table.res { border-collapse: collapse; font-family: 'Segoe UI', Arial, sans-serif; font-size: 7.9pt; width: 100%; }
table.res th { text-align: left; border-bottom: 1pt solid var(--navy); padding: 2.5pt 4pt; color: var(--navy); font-weight: 600; }
table.res td { padding: 2.5pt 4pt; border-bottom: .5pt solid var(--rule); }
.null { color: #94a3b8; font-style: italic; }
.more { font-size: 7.6pt; color: var(--muted); margin-top: 2pt; }

/* queries */
.qsec { border-top: 1pt solid var(--rule); padding-top: 8pt; }
.query { margin: 0 0 12pt; }
.qh { display: flex; align-items: baseline; gap: 7pt; break-after: avoid; }
.qid { background: var(--blue); color: #fff; font-weight: 700; font-size: 9pt; padding: 1pt 6pt; border-radius: 3pt; }
.qt { font-weight: 600; font-size: 11pt; color: var(--navy); }
.qq { font-size: 9.4pt; margin: 3pt 0 0; color: #334155; break-after: avoid; }
.qx { font-size: 9.6pt; }

/* figures */
figure { margin: 8pt 0 12pt; break-inside: avoid; }
figure img { width: 100%; border: .6pt solid var(--rule); border-radius: 3pt; display: block; }
figure.wide .crop { max-height: 150mm; overflow: hidden; border: .6pt solid var(--rule); border-radius: 3pt; }
figure.wide img { border: none; border-radius: 0; }
figure.schema img { border: none; max-height: 170mm; object-fit: contain; }
figure.chartimg img { border: none; max-height: 98mm; width: auto; max-width: 100%; }
figcaption { font-size: 8.4pt; color: var(--muted); margin-top: 3pt; }
figure.full { break-before: page; margin: 0; }
figure.full img { border: none; height: 246mm; width: auto; max-width: 100%; margin: 0 auto; }
.chart { break-inside: avoid; margin-bottom: 8pt; }

/* stats + arch */
.stats { display: grid; grid-template-columns: repeat(6, 1fr); gap: 6pt; margin: 6pt 0 10pt; }
.stats div { background: var(--paper); border-radius: 4pt; padding: 6pt 7pt; }
.stats b { display: block; font-size: 17pt; color: var(--blue-d); line-height: 1.1; }
.stats span { font-size: 8pt; color: var(--muted); }
.arch { display: flex; align-items: stretch; gap: 6pt; margin: 6pt 0 10pt; break-inside: avoid; }
.layer { flex: 1; border-radius: 5pt; padding: 8pt 9pt; font-size: 8.8pt; }
.layer ul { padding-left: 12pt; margin: 4pt 0 0; }
.layer li { margin-bottom: 1pt; }
.l1 { background: #eaf2ff; border: 1pt solid #b7cdf5; }
.l2 { background: #eef1f6; border: 1pt solid #c9d2e0; }
.l3 { background: #0f1d3d; color: #e6edf7; }
.l3 code { background: #22345e; color: #fff; }
.lt { font-weight: 700; font-size: 11pt; }
.ls { font-size: 8pt; opacity: .75; }
.arrow { align-self: center; font-size: 7.8pt; color: var(--muted); text-align: center; width: 52pt; }
ol.steps li { margin-bottom: 4pt; }

/* glossary */
dl.gloss { columns: 2; column-gap: 16pt; font-size: 9.2pt; }
dl.gloss dt { font-weight: 700; color: var(--navy); break-after: avoid; font-size: 9.2pt; }
dl.gloss dd { margin: 0 0 5pt; break-inside: avoid; }

/* Q&A */
.qg { border-bottom: 1pt solid var(--rule); padding-bottom: 3pt; }
.qa { break-inside: avoid; margin: 0 0 7pt; }
.q { font-weight: 600; font-size: 10pt; color: var(--navy); display: flex; gap: 6pt; }
.q span { color: var(--blue); min-width: 20pt; }
.a { padding-left: 26pt; font-size: 9.7pt; }

/* revision */
.rev h1 { font-size: 19pt; color: var(--navy); margin: 0 0 8pt; border-bottom: 2pt solid var(--navy); padding-bottom: 5pt; }
.revgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 6pt 12pt; }
.revgrid div { break-inside: avoid; }
.revgrid h3 { margin: 4pt 0 1pt; font-size: 9.6pt; color: var(--blue-d); }
.revgrid p { font-size: 9.4pt; line-height: 1.5; margin: 0; }
.revgrid { gap: 9pt 14pt; }
"""


def build_html(pages=None):
    toc = []
    for num, title, owner in CHAPTERS:
        p = (pages or {}).get(str(num), "")
        o = f'<span class="o">{esc(owner)}</span>' if owner and owner != "everyone" else ""
        toc.append(f'<div class="row"><span class="n">{num}</span><span class="t">{esc(title)}</span>{o}<span class="p">{p}</span></div>')
    body = (cover + how_to.replace("@@TOC@@", "".join(toc)) + ch1 + ch2 + ch3 + ch4 + ch5 + ch6 + ch7 + ch8 + ch9
            + ch10 + ch11 + ch12 + ch13 + ch14 + ch15 + ch16 + ch17 + ch18 + ch19 + rev)
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>StockSense study guide</title><style>{CSS}</style></head><body>{body}</body></html>'


# ================================================================== print with Edge
def print_pdf(html_path, pdf_path):
    prof = os.path.join(WORK, "edgeprof")
    shutil.rmtree(prof, ignore_errors=True)
    proc = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--remote-debugging-port=9334",
                             f"--user-data-dir={prof}", "--no-first-run", "--allow-file-access-from-files", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                page = [t for t in json.load(urllib.request.urlopen("http://127.0.0.1:9334/json")) if t["type"] == "page"][0]
                break
            except Exception:
                time.sleep(0.3)
        ws = websocket.create_connection(page["webSocketDebuggerUrl"], suppress_origin=True)
        mid = [0]

        def cdp(method, **params):
            mid[0] += 1
            ws.send(json.dumps({"id": mid[0], "method": method, "params": params}))
            while True:
                r = json.loads(ws.recv())
                if r.get("id") == mid[0]:
                    if "error" in r:
                        raise RuntimeError(r["error"])
                    return r.get("result", {})

        cdp("Page.enable")
        cdp("Page.navigate", url=uri(html_path))
        for _ in range(100):
            done = cdp("Runtime.evaluate", expression="document.readyState==='complete' && [...document.images].every(i=>i.complete)",
                       returnByValue=True)["result"].get("value")
            if done:
                break
            time.sleep(0.2)
        time.sleep(0.5)
        footer = ('<div style="width:100%;font-family:Segoe UI,Arial;font-size:7.5pt;color:#5b6b80;padding:0 16mm;'
                  'display:flex;justify-content:space-between"><span>StockSense · study guide</span>'
                  '<span><span class="pageNumber"></span></span></div>')
        data = cdp("Page.printToPDF", printBackground=True, preferCSSPageSize=True, displayHeaderFooter=True,
                   headerTemplate="<span></span>", footerTemplate=footer)["data"]
        with open(pdf_path, "wb") as f:
            f.write(base64.b64decode(data))
        ws.close()
    finally:
        proc.terminate()


def find_pages(pdf_path):
    import pymupdf
    doc = pymupdf.open(pdf_path)
    pages = {}
    texts = [p.get_text() for p in doc]
    start = 0
    for num, title, _ in CHAPTERS:          # chapters come in order: search forward only
        for i in range(start, len(texts)):
            first = [line.strip() for line in texts[i].strip().splitlines()[:5]]
            if not first or "Explained in the viva" in " ".join(first[:1]):
                continue
            head = " ".join(first)              # "10 The 20 report …" or "9", "Views"
            if (num != "R" and head.startswith(f"{num} {title}")) or (num == "R" and first[0] == title):
                pages[str(num)] = str(i + 1)
                start = i + 1
                break
    return pages, len(doc)


html_path = os.path.join(WORK, "study_guide.html")
open(html_path, "w", encoding="utf-8").write(build_html())
print_pdf(html_path, OUT)
pages, total = find_pages(OUT)
open(html_path, "w", encoding="utf-8").write(build_html(pages))
print_pdf(html_path, OUT)
pages2, total = find_pages(OUT)
print("pages:", total, "chapters found:", len(pages2), "of", len(CHAPTERS), "stable:", pages == pages2)
print(pages2)
print("questions:", QCOUNT)
print("wrote", OUT)
