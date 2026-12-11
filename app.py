"""
app.py - StockSense web application (Flask)

Pages
    /                         Dashboard   - inventory overview: KPIs, stock in/out, stock by warehouse,
                                            items needing attention, then the sales charts
    /products                 Products    - list + search, add / edit / delete (CRUD)
    /sales/new                New Sale    - calls stored procedure place_sales_order
    /purchase-orders          POs         - list + "Mark Received" (fires trigger)
    /low-stock                Low Stock   - data from view v_low_stock
    /reports                  Reports     - run any of the 20 analysis queries, see the SQL
    /insights                 Insights    - 8 business charts drawn live with pandas + matplotlib
    /about                    About       - team, tech stack, ER diagram, database objects

Every SQL statement is written by hand (no ORM) and uses %s placeholders.
Run with:  flask run      (or: python app.py)
"""
import json
import os
from datetime import date, datetime, timedelta

import mysql.connector
from flask import Flask, flash, redirect, render_template, request, url_for
from werkzeug.datastructures import MultiDict

from db import call_procedure, execute, query, query_one, query_with_columns
from report_queries import load_queries

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret")   # needed for flash() messages

# Project details shown in the footer and on the About page.
# TODO (team): put your real names, USNs and guide's name here before the viva.
PROJECT = {
    "title": "StockSense",
    "course": "DBMS mini project",
    "department": "Dept. of CSE",
    "college": "BMS College of Engineering",
    "year": "2026-27",
    "guide": "Antara Roy Choudhury, Associate Professor, Dept. of CSE",
    "team": [
        {"name": "Chirag Garg", "usn": "1BF25CS067", "role": "ER model and normalization"},
        {"name": "Ayush Das Kathbaniya", "usn": "1BF25CS058", "role": "Schema, views and queries"},
        {"name": "B R Adithya", "usn": "1BF25CS060", "role": "Triggers, procedures and insights"},
        {"name": "Gagan Gowda S", "usn": "1BF25CS089", "role": "Frontend and backend"},
    ],
}

# the 12 tables, in the order they are created
TABLES = ["category", "product", "supplier", "product_supplier", "warehouse", "stock", "customer",
          "purchase_order", "po_item", "sales_order", "so_item", "stock_movement"]


@app.context_processor
def add_project():
    """Makes `project` (footer) and the low-stock count (bell in the top bar) available in every template."""
    try:
        low = query_one("SELECT COUNT(*) AS n FROM v_low_stock")["n"]
    except mysql.connector.Error:
        low = None                     # database down: the page itself shows the error
    return {"project": PROJECT, "low_stock_count": low}


# ---------------------------------------------------------------- helpers
@app.template_filter("inr")
def inr(value):
    """Format a number the Indian way: 1234567.5 -> 12,34,567.50"""
    if value is None:
        return "-"
    value = float(value)
    sign = "-" if value < 0 else ""
    whole, frac = f"{abs(value):.2f}".split(".")
    if len(whole) > 3:                       # last 3 digits, then groups of 2
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups) + "," + tail
    return f"{sign}{whole}.{frac}"


@app.template_filter("inr0")
def inr0(value):
    """Same as inr but rounded to whole rupees, for summary cards: 21,83,002"""
    if value is None:
        return "-"
    return inr(round(float(value)))[:-3]       # drop the ".00"


def month_label(sale_month):
    """'2025-12' -> 'Dec 25' (for chart labels)"""
    return datetime.strptime(sale_month, "%Y-%m").strftime("%b %y")


def db_error_message(err):
    """Turn a MySQL error into a friendly sentence for the user."""
    if err.errno == 1644:      # SIGNAL SQLSTATE '45000' from our triggers / procedures
        return err.msg
    if err.errno == 1451:      # foreign key RESTRICT
        return "This record is used by other records (orders / stock history), so it cannot be deleted."
    if err.errno == 1062:      # UNIQUE / PRIMARY KEY violation
        return "Duplicate value: " + err.msg
    if err.errno == 3819:      # CHECK constraint failed
        return "A rule was broken: " + err.msg
    return f"Database error {err.errno}: {err.msg}"


# ---------------------------------------------------------------- 1. dashboard
PERIODS = {30: "Last 30 days", 90: "Last 90 days", 365: "Last 12 months"}


def short_range(first, last):
    """date, date -> '10-16 Nov' or '28 Oct-3 Nov'"""
    if first.month == last.month:
        return f"{first.day}-{last.day} {last:%b}"
    return f"{first.day} {first:%b}-{last.day} {last:%b}"


def movement_buckets(daily, as_of, days):
    """Daily IN/OUT totals -> chart buckets: weeks (ending on as_of) for 30/90 days, months for 12 months."""
    if days == 365:
        months = []
        y, m = as_of.year, as_of.month
        for _ in range(12):
            months.insert(0, (y, m))
            y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        buckets = [{"label": date(y, m, 1).strftime("%b %y"), "in": 0, "out": 0, "key": (y, m)} for y, m in months]
        find = {b["key"]: b for b in buckets}
        for d, qty_in, qty_out in daily:
            b = find.get((d.year, d.month))
            if b:
                b["in"] += qty_in
                b["out"] += qty_out
    else:
        buckets = []
        end = as_of
        start_of_period = as_of - timedelta(days=days - 1)
        while end >= start_of_period:
            first = max(end - timedelta(days=6), start_of_period)
            buckets.insert(0, {"label": short_range(first, end), "in": 0, "out": 0, "first": first, "last": end})
            end = first - timedelta(days=1)
        for d, qty_in, qty_out in daily:
            for b in buckets:
                if b["first"] <= d <= b["last"]:
                    b["in"] += qty_in
                    b["out"] += qty_out
                    break
    return [{"label": b["label"], "in": b["in"], "out": b["out"]} for b in buckets]


def as_date(value):
    return value if isinstance(value, date) and not isinstance(value, datetime) else \
        (value.date() if isinstance(value, datetime) else datetime.strptime(str(value)[:10], "%Y-%m-%d").date())


@app.route("/")
def dashboard():
    days = request.args.get("days", 30, type=int)
    days = days if days in PERIODS else 30

    # "today" for the figures = the last day with any stock movement (the sample data ends in Nov 2026)
    last = query_one("SELECT MAX(moved_at) AS d FROM stock_movement")["d"]
    as_of = as_date(last) if last else date.today()
    since = as_of - timedelta(days=days - 1)
    if days == 365:
        since = date(as_of.year - 1 + (as_of.month == 12), as_of.month % 12 + 1, 1)   # first day, 11 months back

    # ---- 4 KPI cards
    skus = query_one("SELECT COUNT(*) AS n FROM product WHERE is_active = 1")["n"]
    sold_skus = query_one("""
        SELECT COUNT(DISTINCT si.product_id) AS n
        FROM so_item si JOIN sales_order so ON so.so_id = si.so_id
        WHERE so.order_date >= %s""", (since,))["n"]
    stock_value = float(query_one("SELECT COALESCE(SUM(stock_value), 0) AS v FROM v_current_stock")["v"])
    # value change in the period = (units in - units out) x cost price, from the movement log
    net_change = float(query_one("""
        SELECT COALESCE(SUM(CASE WHEN m.movement_type = 'IN' THEN m.quantity ELSE -m.quantity END * p.cost_price), 0) AS v
        FROM stock_movement m JOIN product p ON p.product_id = m.product_id
        WHERE m.moved_at >= %s AND m.ref_type <> 'OPENING'""", (since,))["v"])
    value_before = stock_value - net_change
    value_pct = (100 * net_change / value_before) if value_before else None
    low = query_one("""SELECT COUNT(*) AS n, COALESCE(SUM(pending_po_count > 0), 0) AS on_order
                       FROM v_low_stock""")
    open_pos = query_one("""
        SELECT COUNT(DISTINCT po.po_id) AS n, COALESCE(SUM(pi.quantity * pi.unit_cost), 0) AS value
        FROM purchase_order po LEFT JOIN po_item pi ON pi.po_id = po.po_id
        WHERE po.status = 'PENDING'""")
    kpi = {"skus": skus, "sold_skus": sold_skus, "stock_value": stock_value, "value_pct": value_pct,
           "low": low["n"], "low_on_order": int(low["on_order"]), "open_pos": open_pos["n"],
           "open_po_value": float(open_pos["value"])}

    # ---- stock in vs stock out, and stock by warehouse
    daily = query("""
        SELECT DATE(moved_at) AS d,
               SUM(CASE WHEN movement_type = 'IN'  THEN quantity ELSE 0 END) AS qty_in,
               SUM(CASE WHEN movement_type = 'OUT' THEN quantity ELSE 0 END) AS qty_out
        FROM stock_movement
        WHERE moved_at >= %s AND ref_type <> 'OPENING'
        GROUP BY DATE(moved_at)""", (since,))
    movement = movement_buckets([(as_date(r["d"]), int(r["qty_in"]), int(r["qty_out"])) for r in daily], as_of, days)
    warehouses = query("""
        SELECT w.name, COALESCE(SUM(s.quantity), 0) AS units
        FROM warehouse w LEFT JOIN stock s ON s.warehouse_id = w.warehouse_id
        GROUP BY w.warehouse_id, w.name
        ORDER BY units DESC""")
    attention = query("""
        SELECT sku, product_name, preferred_supplier, total_qty, reorder_level, pending_po_count
        FROM v_low_stock
        ORDER BY total_qty / NULLIF(reorder_level, 0)""")

    # ---- sales section (the charts from the old dashboard)
    monthly = query("SELECT sale_month, revenue, profit FROM v_monthly_sales ORDER BY sale_month")
    by_category = query("""
        SELECT c.name AS category, SUM(si.quantity * si.unit_price) AS revenue
        FROM so_item si
        JOIN product p  ON p.product_id  = si.product_id
        JOIN category c ON c.category_id = p.category_id
        GROUP BY c.name
        ORDER BY revenue DESC""")
    top5 = query("SELECT product_name, revenue FROM v_product_sales ORDER BY revenue DESC LIMIT 5")

    # Chart.js needs plain lists of labels and numbers
    charts = {
        "move_labels": [b["label"] for b in movement],
        "move_in": [b["in"] for b in movement],
        "move_out": [b["out"] for b in movement],
        "wh_labels": [r["name"] for r in warehouses],
        "wh_units": [int(r["units"]) for r in warehouses],
        "months": [month_label(r["sale_month"]) for r in monthly],
        "month_revenue": [float(r["revenue"]) for r in monthly],
        "month_profit": [float(r["profit"]) for r in monthly],
        "cat_labels": [r["category"] for r in by_category],
        "cat_values": [float(r["revenue"]) for r in by_category],
        "top_labels": [r["product_name"] for r in top5],
        "top_values": [float(r["revenue"]) for r in top5],
    }
    revenue = sum(charts["month_revenue"])
    return render_template("dashboard.html", kpi=kpi, charts=charts, days=days, periods=PERIODS,
                           as_of=as_of, warehouses=warehouses, attention=attention, revenue=revenue,
                           move_totals=(sum(charts["move_in"]), sum(charts["move_out"])))


# ---------------------------------------------------------------- 2. products (CRUD)
@app.route("/products")
def products():
    search = request.args.get("q", "").strip()
    sql = """
        SELECT p.product_id, p.sku, p.name, c.name AS category, p.unit,
               p.cost_price, p.selling_price, p.reorder_level, p.is_active,
               COALESCE(SUM(s.quantity), 0) AS total_qty
        FROM product p
        JOIN category c   ON c.category_id = p.category_id
        LEFT JOIN stock s ON s.product_id  = p.product_id
        WHERE p.name LIKE %s OR p.sku LIKE %s OR c.name LIKE %s
        GROUP BY p.product_id, p.sku, p.name, c.name, p.unit,
                 p.cost_price, p.selling_price, p.reorder_level, p.is_active
        ORDER BY p.product_id"""
    like = f"%{search}%"                      # the % wildcards go in the VALUE, not the SQL
    rows = query(sql, (like, like, like))
    return render_template("products.html", products=rows, search=search)


def form_as_product():
    """After a failed save, re-show what the user typed (checkbox absent = unticked)."""
    values = request.form.to_dict()
    values["is_active"] = 1 if "is_active" in request.form else 0
    return values


def read_product_form():
    """Collect the product fields from the submitted HTML form."""
    f = request.form
    return (f["sku"].strip().upper(), f["name"].strip(), int(f["category_id"]), f["unit"].strip(),
            float(f["cost_price"]), float(f["selling_price"]), int(f["reorder_level"]),
            1 if f.get("is_active") else 0)


@app.route("/products/new", methods=["GET", "POST"])
def product_new():
    categories = query("SELECT category_id, name FROM category ORDER BY name")
    if request.method == "POST":
        try:
            new_id = execute("""
                INSERT INTO product (sku, name, category_id, unit, cost_price,
                                     selling_price, reorder_level, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""", read_product_form())
            flash(f"Product #{new_id} added.", "success")
            return redirect(url_for("products"))
        except mysql.connector.Error as err:
            flash(db_error_message(err), "danger")
        except ValueError:
            flash("Please enter valid numbers for prices and reorder level.", "danger")
    product = form_as_product() if request.method == "POST" else None
    return render_template("product_form.html", product=product,
                           categories=categories, title="Add Product")


@app.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
def product_edit(product_id):
    categories = query("SELECT category_id, name FROM category ORDER BY name")
    if request.method == "POST":
        try:
            execute("""
                UPDATE product
                   SET sku = %s, name = %s, category_id = %s, unit = %s, cost_price = %s,
                       selling_price = %s, reorder_level = %s, is_active = %s
                 WHERE product_id = %s""", read_product_form() + (product_id,))
            flash("Product updated.", "success")
            return redirect(url_for("products"))
        except mysql.connector.Error as err:
            flash(db_error_message(err), "danger")
        except ValueError:
            flash("Please enter valid numbers for prices and reorder level.", "danger")
    if request.method == "POST":
        product = form_as_product()           # keep the user's typing after an error
    else:
        product = query_one("SELECT * FROM product WHERE product_id = %s", (product_id,))
    if product is None:
        flash("Product not found.", "warning")
        return redirect(url_for("products"))
    return render_template("product_form.html", product=product,
                           categories=categories, title=f"Edit Product #{product_id}")


@app.route("/products/<int:product_id>/delete", methods=["POST"])
def product_delete(product_id):
    try:
        execute("DELETE FROM product WHERE product_id = %s", (product_id,))
        flash("Product deleted.", "success")
    except mysql.connector.Error as err:
        # FK ON DELETE RESTRICT protects products that have sales / purchase / stock history
        flash(db_error_message(err) + " Tip: edit it and untick 'Active' instead.", "danger")
    return redirect(url_for("products"))


# ---------------------------------------------------------------- 3. new sales order
@app.route("/sales/new", methods=["GET", "POST"])
def sales_new():
    if request.method == "POST":
        customer_id = int(request.form["customer_id"])
        warehouse_id = int(request.form["warehouse_id"])

        # build the JSON item list expected by the procedure:  [{"product_id":1,"qty":5}, ...]
        # The same product picked on two lines is merged into one line, because
        # so_item's primary key is (so_id, product_id).
        totals = {}
        bad_qty = False
        for pid, qty in zip(request.form.getlist("product_id"), request.form.getlist("qty")):
            qty = qty.strip()
            if not pid or not qty:
                continue
            if not qty.isdigit():                          # rejects "2.5", "abc", "-3"
                bad_qty = True
                continue
            if int(qty) > 0:
                totals[int(pid)] = totals.get(int(pid), 0) + int(qty)
        items = [{"product_id": pid, "qty": qty} for pid, qty in totals.items()]

        if bad_qty:
            flash("Quantities must be whole numbers.", "warning")
        elif not items:
            flash("Add at least one product with a quantity.", "warning")
        else:
            try:
                # CALL place_sales_order(customer, warehouse, items_json, @so_id)
                result = call_procedure("place_sales_order",
                                        (customer_id, warehouse_id, json.dumps(items), 0))
                so_id = result[3]                              # the OUT parameter
                total = query_one("SELECT order_total FROM v_order_totals WHERE so_id = %s", (so_id,))
                flash(f"Sales order #{so_id} placed. Total Rs. {inr(total['order_total'])}. "
                      f"Stock was reduced by the trigger.", "success")
                return redirect(url_for("sales_new"))
            except mysql.connector.Error as err:
                # e.g. the trigger's SIGNAL: Insufficient stock for "...": available 4, requested 50
                flash("Order NOT saved (transaction rolled back): " + db_error_message(err), "danger")

    customers = query("SELECT customer_id, shop_name, city FROM customer ORDER BY shop_name")
    warehouses = query("SELECT warehouse_id, name FROM warehouse ORDER BY warehouse_id")
    # stock of each product in each warehouse side by side (CASE inside SUM = pivot)
    products_ = query("""
        SELECT p.product_id, p.name, p.selling_price,
               SUM(CASE WHEN s.warehouse_id = 1 THEN s.quantity ELSE 0 END) AS wh1,
               SUM(CASE WHEN s.warehouse_id = 2 THEN s.quantity ELSE 0 END) AS wh2,
               SUM(CASE WHEN s.warehouse_id = 3 THEN s.quantity ELSE 0 END) AS wh3
        FROM product p
        LEFT JOIN stock s ON s.product_id = p.product_id
        WHERE p.is_active = TRUE
        GROUP BY p.product_id, p.name, p.selling_price
        ORDER BY p.name""")
    recent = query("SELECT * FROM v_order_totals ORDER BY so_id DESC LIMIT 5")
    movements = query("""
        SELECT m.movement_id, m.moved_at, p.name AS product, w.name AS warehouse,
               m.movement_type, m.quantity, m.ref_type, m.ref_id
        FROM stock_movement m
        JOIN product p   ON p.product_id   = m.product_id
        JOIN warehouse w ON w.warehouse_id = m.warehouse_id
        ORDER BY m.movement_id DESC LIMIT 6""")
    # after a failed order, re-fill the form with what the user picked
    form = request.form if request.method == "POST" else MultiDict()
    picked = list(zip(form.getlist("product_id"), form.getlist("qty"))) or [("", "")] * 5
    # price and stock of every product for the JavaScript that shows the running total
    stock_info = {p["product_id"]: {"price": float(p["selling_price"]),
                                    "stock": {1: int(p["wh1"]), 2: int(p["wh2"]), 3: int(p["wh3"])}}
                  for p in products_}
    return render_template("sales_new.html", customers=customers, warehouses=warehouses,
                           products=products_, recent=recent, movements=movements,
                           form=form, picked=picked, stock_info=stock_info)


# ---------------------------------------------------------------- 4. purchase orders
@app.route("/purchase-orders")
def purchase_orders():
    status = request.args.get("status", "ALL")
    sql = """
        SELECT po.po_id, s.name AS supplier, w.name AS warehouse, po.order_date,
               po.expected_date, po.received_date, po.status,
               COUNT(pi.product_id)            AS line_count,
               SUM(pi.quantity * pi.unit_cost) AS po_value,
               DATEDIFF(po.received_date, po.expected_date) AS delay_days
        FROM purchase_order po
        JOIN supplier s  ON s.supplier_id  = po.supplier_id
        JOIN warehouse w ON w.warehouse_id = po.warehouse_id
        JOIN po_item pi  ON pi.po_id       = po.po_id
        WHERE (%s = 'ALL' OR po.status = %s)
        GROUP BY po.po_id, s.name, w.name, po.order_date, po.expected_date,
                 po.received_date, po.status
        ORDER BY (po.status = 'PENDING') DESC, po.order_date DESC"""
    rows = query(sql, (status, status))
    return render_template("purchase_orders.html", pos=rows, status=status)


@app.route("/purchase-orders/<int:po_id>/receive", methods=["POST"])
def receive_po(po_id):
    try:
        call_procedure("receive_purchase_order", (po_id,))
        added = query("""
            SELECT p.name, pi.quantity FROM po_item pi
            JOIN product p ON p.product_id = pi.product_id
            WHERE pi.po_id = %s""", (po_id,))
        text = ", ".join(f"{r['name']} +{r['quantity']}" for r in added)
        flash(f"PO #{po_id} received. Trigger added to stock: {text}", "success")
    except mysql.connector.Error as err:
        flash(db_error_message(err), "danger")
    return redirect(url_for("purchase_orders"))


# ---------------------------------------------------------------- 5. low stock
@app.route("/low-stock")
def low_stock():
    rows = query("SELECT * FROM v_low_stock ORDER BY total_qty / NULLIF(reorder_level, 0)")
    return render_template("low_stock.html", items=rows)


# ---------------------------------------------------------------- 6. reports / insights
@app.route("/reports")
def reports():
    all_queries = load_queries()
    selected_id = request.args.get("q", all_queries[0]["id"])
    selected = next((q for q in all_queries if q["id"] == selected_id), all_queries[0])
    columns, rows, error = [], [], None
    try:
        # SQL comes from our own sql/06_queries.sql file - never from the user
        columns, rows = query_with_columns(selected["sql"])
    except mysql.connector.Error as err:
        error = db_error_message(err)
    return render_template("reports.html", queries=all_queries, selected=selected,
                           columns=columns, rows=rows, error=error)


# ---------------------------------------------------------------- 6b. insights: charts drawn with Python
CHARTS_DIR = os.path.join(app.static_folder, "charts")
CHARTS_MAX_AGE = 60   # seconds; redraw at most once a minute unless "Redraw now" is pressed


@app.route("/insights")
def insights():
    # pandas + matplotlib are only needed for this page, so import them here
    import sys
    import time
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
    import make_charts

    meta_file = os.path.join(CHARTS_DIR, "charts.json")
    fresh = os.path.exists(meta_file) and time.time() - os.path.getmtime(meta_file) < CHARTS_MAX_AGE
    error = None
    if request.args.get("redraw") or not fresh:
        try:
            chart_db = make_charts.DB(mysql=True)      # same .env settings as the rest of the app
            try:
                make_charts.render_all(chart_db, CHARTS_DIR)
            finally:
                chart_db.close()
        except mysql.connector.Error as err:
            error = db_error_message(err)
    meta = None
    if os.path.exists(meta_file):
        with open(meta_file, encoding="utf-8") as fh:
            meta = json.load(fh)
    version = int(os.path.getmtime(meta_file)) if meta else 0   # makes the browser reload new images
    return render_template("insights.html", meta=meta, error=error, version=version)


# ---------------------------------------------------------------- 7. about the project
@app.route("/about")
def about():
    # count our own database objects from the data dictionary (information_schema)
    objects = query_one("""
        SELECT (SELECT COUNT(*) FROM information_schema.tables
                 WHERE table_schema = DATABASE() AND table_type = 'BASE TABLE')        AS tables_,
               (SELECT COUNT(*) FROM information_schema.views
                 WHERE table_schema = DATABASE())                                      AS views_,
               (SELECT COUNT(*) FROM information_schema.triggers
                 WHERE trigger_schema = DATABASE())                                    AS triggers_,
               (SELECT COUNT(*) FROM information_schema.routines
                 WHERE routine_schema = DATABASE() AND routine_type = 'PROCEDURE')     AS procedures_,
               (SELECT COUNT(*) FROM information_schema.routines
                 WHERE routine_schema = DATABASE() AND routine_type = 'FUNCTION')      AS functions_""")
    # exact row count of every table (table names come from our own list, not from the user)
    counts_sql = " UNION ALL ".join(f"SELECT '{t}' AS table_name, COUNT(*) AS row_count FROM {t}" for t in TABLES)
    table_rows = query(counts_sql)
    return render_template("about.html", objects=objects, table_rows=table_rows,
                           query_count=len([q for q in load_queries() if q["id"].startswith("Q")]))


if __name__ == "__main__":
    app.run(debug=True)
