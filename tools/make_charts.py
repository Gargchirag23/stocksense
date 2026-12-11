"""Business-analysis charts for StockSense, drawn with pandas + matplotlib.

Every chart is one SQL query (the database does the joins and aggregation),
then a little pandas for the last step, then a matplotlib figure.

usage:
    python tools/make_charts.py            # data from the online version's SQLite copy (web/*.txt)
    python tools/make_charts.py --mysql    # data from your MySQL database (needs .env)

writes:
    docs/charts/NN_name.png   one PNG per chart
    docs/charts/charts.json   question, SQL and insight for each chart (used by make_report.py)
    web/charts/               a copy for the online version's Insights page (SQLite run only)

The Flask app calls render_all() for its Insights page, so there the charts are
redrawn from the live MySQL data.
"""
import json
import os
import shutil
import sqlite3
import sys
import threading
from datetime import timedelta

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt            # noqa: E402
import matplotlib.ticker as mticker        # noqa: E402
from matplotlib.patches import Patch      # noqa: E402
import pandas as pd                        # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "charts")
USE_MYSQL = "--mysql" in sys.argv

# ---------- colours (reference data-viz palette) ----------
BLUE, BLUE_DARK, BLUE_LIGHT = "#257de0", "#0f4a96", "#b6d5f8"
ORANGE = "#f47230"
GREY, GREY_LIGHT = "#a3a3a3", "#e4e4e4"
CRITICAL, WARNING, GOOD = "#dc3c3d", "#f2a600", "#008a17"
INK, INK_2 = "#191919", "#666666"
SEQ = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 10, "axes.titlesize": 12.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 26, "axes.labelsize": 10, "axes.labelcolor": INK_2,
    "axes.edgecolor": "#c8c8c8", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": INK_2, "ytick.color": INK_2, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "legend.fontsize": 9, "figure.dpi": 100, "savefig.dpi": 200,
    "text.color": INK,
})


def rupees(v, _=None):
    """Indian-style short money label: 1.2L, 45K."""
    v = float(v)
    if abs(v) >= 99_500:
        return f"₹{v / 1e5:.1f}L"
    if abs(v) >= 1e3:
        return f"₹{v / 1e3:.0f}K"
    return f"₹{v:.0f}"


def inr(v):
    """₹12,34,567 (Indian digit grouping)."""
    s = f"{int(round(v)):d}"
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return "₹" + ",".join(parts + [tail]) if parts else "₹" + tail


# ---------- data ----------
class DB:
    def __init__(self, mysql=None):
        self.mysql = USE_MYSQL if mysql is None else mysql
        if self.mysql:
            sys.path.insert(0, ROOT)
            import db   # the project's own connection code: password comes from .env
            self.conn = db.get_connection()
        else:
            self.conn = sqlite3.connect(":memory:")
            for f in ("schema", "seed", "logic"):
                with open(os.path.join(ROOT, "web", f + ".txt"), encoding="utf-8") as fh:
                    self.conn.executescript(fh.read())

    def close(self):
        self.conn.close()

    def df(self, sql, params=()):
        if self.mysql:
            cur = self.conn.cursor()
            cur.execute(sql.replace("?", "%s"), params)
            cols = [d[0] for d in cur.description]
            rows = [[float(v) if type(v).__name__ == "Decimal" else v for v in r] for r in cur.fetchall()]
            cur.close()
            return pd.DataFrame(rows, columns=cols)
        return pd.read_sql_query(sql, self.conn, params=params)


def finish(fig, ax, name, subtitle, note=None):
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9.5, color=INK_2, va="bottom")
    if note:
        fig.text(0.01, 0.01, note, fontsize=8, color=INK_2, ha="left", va="bottom")
    fig.savefig(os.path.join(OUT, name + ".png"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


# =====================================================================
# 1. Pareto / ABC analysis
# =====================================================================
SQL_PARETO = """SELECT p.sku, p.name, SUM(si.quantity * si.unit_price) AS revenue
FROM so_item si
JOIN product p ON p.product_id = si.product_id
GROUP BY p.product_id, p.sku, p.name
ORDER BY revenue DESC"""


def chart_pareto(db):
    d = db.df(SQL_PARETO)
    total = d.revenue.sum()
    d["cum_pct"] = d.revenue.cumsum() / total * 100
    d["cls"] = ["A" if c <= 80 or i == 0 else ("B" if c <= 95 else "C")
                for i, c in enumerate(d.cum_pct.shift(fill_value=0))]
    colors = {"A": BLUE_DARK, "B": BLUE, "C": BLUE_LIGHT}

    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = range(len(d))
    ax.bar(x, d.revenue / total * 100, color=[colors[c] for c in d.cls], width=0.78)
    ax.plot(x, d.cum_pct, color=ORANGE, lw=2, marker="o", ms=3.5, label="Cumulative share of revenue")
    ax.axhline(80, color=GREY, lw=1, ls="--")
    ax.text(len(d) - 0.5, 81.5, "80% of revenue", ha="right", fontsize=8.5, color=INK_2)
    ax.set_xticks(list(x))
    ax.set_xticklabels(d.sku, rotation=70, ha="right", fontsize=7.5)
    ax.set_ylabel("Share of total revenue (%)")
    ax.set_ylim(0, 105)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    ax.grid(axis="x", visible=False)
    handles = ax.get_legend_handles_labels()[0] + [
        Patch(color=colors[c], label=f"{c} items ({(d.cls == c).sum()})") for c in "ABC"]
    ax.legend(handles=handles, loc="center right")
    ax.set_title("Revenue share by product, largest first (Pareto / ABC)")

    a = d[d.cls == "A"]
    a_share = a.revenue.sum() / total * 100
    finish(fig, ax, "01_pareto_abc",
           f"Bars: each product's share of {inr(total)} total revenue. Line: running total.")
    return {
        "id": "01_pareto_abc", "title": "Which few products bring in most of the revenue? (ABC analysis)",
        "concept": "JOIN, SUM with GROUP BY, ORDER BY; running total in pandas",
        "sql": SQL_PARETO,
        "insight": (f"{len(a)} of {len(d)} products sold (A items, {len(a) * 100 // len(d)}%) bring in "
                    f"{a_share:.1f}% of revenue. The top product, {d.name[0]}, alone is "
                    f"{d.revenue[0] / total * 100:.1f}%. A items should never run out of stock; "
                    f"C items ({(d.cls == 'C').sum()}) are candidates for smaller orders."),
    }


# =====================================================================
# 2. Days of stock cover
# =====================================================================
SQL_COVER = """SELECT p.sku, p.name,
       COALESCE(s.on_hand, 0) AS on_hand,
       COALESCE(d.sold_90, 0) AS sold_90,
       l.lead_days
FROM product p
LEFT JOIN (SELECT product_id, SUM(quantity) AS on_hand
           FROM stock GROUP BY product_id) s ON s.product_id = p.product_id
LEFT JOIN (SELECT si.product_id, SUM(si.quantity) AS sold_90
           FROM so_item si JOIN sales_order so ON so.so_id = si.so_id
           WHERE so.order_date >= ?            -- last 90 days
           GROUP BY si.product_id) d ON d.product_id = p.product_id
LEFT JOIN (SELECT product_id, MIN(lead_time_days) AS lead_days
           FROM product_supplier GROUP BY product_id) l ON l.product_id = p.product_id
WHERE p.is_active = 1"""

REORDER_DAYS, OVERSTOCK_DAYS, CAP = 30, 180, 400


def chart_cover(db, since):
    d = db.df(SQL_COVER, (since,))
    d["per_day"] = d.sold_90 / 90
    d["cover"] = [o / r if r > 0 else float("inf") for o, r in zip(d.on_hand, d.per_day)]
    d = d.sort_values("cover", ascending=False).reset_index(drop=True)

    def colour(c):
        if c < REORDER_DAYS:
            return CRITICAL
        if c > OVERSTOCK_DAYS:
            return WARNING
        return GREY

    fig, ax = plt.subplots(figsize=(9, 7.4))
    y = range(len(d))
    shown = [min(c, CAP) for c in d.cover]
    ax.barh(y, shown, color=[colour(c) for c in d.cover], height=0.72)
    ax.scatter(d.lead_days, y, color=INK, s=14, zorder=3, label="Supplier lead time (days)")
    for i, c in enumerate(d.cover):
        txt = "no sales in 90 days" if c == float("inf") else (f"{c:.0f} d" if c < CAP else f"{c:.0f} d ▸")
        ax.text(max(min(c, CAP), REORDER_DAYS) + 5, i, txt, va="center", fontsize=7.5, color=INK_2)
    ax.axvline(REORDER_DAYS, color=CRITICAL, lw=1, ls="--")
    ax.axvline(OVERSTOCK_DAYS, color="#b37a00", lw=1, ls="--")
    ax.text(REORDER_DAYS + 3, len(d) - 0.2, "reorder now (< 30 days)", fontsize=8, color=CRITICAL, va="bottom")
    ax.text(OVERSTOCK_DAYS + 3, len(d) - 0.2, "overstocked (> 180 days)", fontsize=8, color="#8a5d00", va="bottom")
    ax.set_yticks(list(y))
    ax.set_yticklabels(d.sku, fontsize=7.5)
    ax.set_xlim(0, CAP + 95)
    ax.set_ylim(-0.7, len(d) + 0.6)
    ax.set_xlabel("Days the current stock will last at the last 90 days' sales rate")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="center right")
    ax.set_title("Days of stock cover per product (all warehouses)")

    low = d[d.cover < REORDER_DAYS].sort_values("cover")
    over = d[(d.cover > OVERSTOCK_DAYS)]
    dead = d[d.cover == float("inf")]
    finish(fig, ax, "02_stock_cover",
           f"Stock on hand ÷ average daily sales since {since}. Bars past {CAP} days are cut short.")
    low_txt = ", ".join(f"{r.name} ({r.cover:.0f} days)" for r in low.itertuples()) or "none"
    return {
        "id": "02_stock_cover", "title": "Which items will run out soon, and which are overstocked?",
        "concept": "Derived tables (subqueries in FROM), LEFT JOIN, COALESCE, WHERE on a date",
        "sql": SQL_COVER.replace("?", f"'{since}'"),
        "insight": (f"Reorder now: {low_txt}. Every product still lasts longer than its supplier's lead time "
                    f"(at most {int(d.lead_days.max())} days), so nothing runs out before a new order can arrive. "
                    f"{len(over)} products have more than {OVERSTOCK_DAYS} days of stock, "
                    f"{len(dead)} of them with no sale at all in 90 days."),
    }


# =====================================================================
# 3. Margin vs units sold (product portfolio)
# =====================================================================
SQL_PORTFOLIO = """SELECT p.sku, p.name,
       ROUND((p.selling_price - p.cost_price) * 100.0 / p.selling_price, 1) AS margin_pct,
       SUM(si.quantity) AS units,
       SUM(si.quantity * (si.unit_price - p.cost_price)) AS profit
FROM product p
JOIN so_item si ON si.product_id = p.product_id
GROUP BY p.product_id, p.sku, p.name, p.selling_price, p.cost_price"""


def chart_portfolio(db):
    d = db.df(SQL_PORTFOLIO)
    mx, my = d.units.median(), d.margin_pct.median()
    fig, ax = plt.subplots(figsize=(9, 5.6))
    size = 40 + 900 * d.profit / d.profit.max()
    ax.scatter(d.units, d.margin_pct, s=size, color=BLUE, alpha=0.55, edgecolor="white", linewidth=1.5)
    ax.axvline(mx, color=GREY, lw=1, ls="--")
    ax.axhline(my, color=GREY, lw=1, ls="--")
    xmax, ymin, ymax = d.units.max() * 1.08, d.margin_pct.min() - 1.5, d.margin_pct.max() + 2
    ax.set_xlim(0, xmax)
    ax.set_ylim(ymin, ymax)
    q = dict(fontsize=9, color=INK_2, fontweight="bold")
    ax.text(xmax * 0.98, ymax - 0.4, "Stars: high margin, sells well", ha="right", va="top", **q)
    ax.text(xmax * 0.02, ymax - 0.4, "Niche: high margin, sells little", ha="left", va="top", **q)
    ax.text(xmax * 0.98, ymin + 0.4, "Volume drivers: low margin, sells well", ha="right", va="bottom", **q)
    ax.text(xmax * 0.02, ymin + 0.4, "Review: low margin, sells little", ha="left", va="bottom", **q)
    for r in d.nlargest(5, "profit").itertuples():
        ax.annotate(r.sku, (r.units, r.margin_pct), xytext=(6, 6), textcoords="offset points", fontsize=8)
    ax.set_xlabel("Units sold (all time)")
    ax.set_ylabel("Profit margin (%)")
    ax.set_title("Profit margin vs units sold per product")
    finish(fig, ax, "03_margin_vs_volume",
           "Bubble size = profit earned. Dashed lines = median units and median margin. Top 5 by profit labelled.")
    stars = d[(d.units >= mx) & (d.margin_pct >= my)]
    review = d[(d.units < mx) & (d.margin_pct < my)]
    best = d.loc[d.profit.idxmax()]
    return {
        "id": "03_margin_vs_volume", "title": "Which products are worth pushing?",
        "concept": "JOIN, SUM with GROUP BY, arithmetic expressions in SELECT",
        "sql": SQL_PORTFOLIO,
        "insight": (f"{len(stars)} products are stars (above-median margin and sales), led by {best['name']}, "
                    f"which earned the most profit ({inr(best.profit)}). {len(review)} products sit in the "
                    f"review corner (below-median margin and sales): candidates for a price rise or for dropping."),
    }


# =====================================================================
# 4. Supplier on-time delivery (uses the view)
# =====================================================================
SQL_SUPPLIER = """SELECT supplier, pos_received, on_time, late, on_time_pct, avg_delay_days
FROM v_supplier_performance
WHERE pos_received > 0
ORDER BY on_time_pct"""


def chart_supplier(db):
    d = db.df(SQL_SUPPLIER)
    fig, ax = plt.subplots(figsize=(9, 3.9))
    y = range(len(d))
    ax.barh(y, d.on_time, color=BLUE, height=0.6, label="On time")
    ax.barh(y, d.late, left=d.on_time, color=CRITICAL, height=0.6, label="Late")
    for i, r in enumerate(d.itertuples()):
        ax.text(r.pos_received + 0.4, i, f"{r.on_time_pct:.0f}% on time · avg delay {r.avg_delay_days:.1f} d",
                va="center", fontsize=8.5, color=INK_2)
    ax.set_yticks(list(y))
    ax.set_yticklabels(d.supplier)
    ax.set_xlim(0, d.pos_received.max() * 1.75)
    ax.set_xlabel("Purchase orders received")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", ncol=2)
    ax.set_title("Purchase orders received on time vs late, per supplier")
    finish(fig, ax, "04_supplier_delivery", "From view v_supplier_performance (received_date vs expected_date).")
    worst = d.iloc[0]
    return {
        "id": "04_supplier_delivery", "title": "Which suppliers deliver late?",
        "concept": "VIEW (v_supplier_performance: LEFT JOIN, CASE inside SUM, GROUP BY)",
        "sql": SQL_SUPPLIER,
        "insight": (f"{worst.supplier} is on time for only {worst.on_time_pct:.0f}% of orders, "
                    f"with an average delay of {worst.avg_delay_days:.1f} days. Orders from them should be placed "
                    f"earlier, or the expected lead time raised. The other suppliers are on time "
                    f"{d.on_time_pct.iloc[1:].min():.0f}% to {d.on_time_pct.max():.0f}% of the time."),
    }


# =====================================================================
# 5. Money tied up in slow stock
# =====================================================================
SQL_SLOW = """SELECT p.sku, p.name,
       SUM(st.quantity) AS on_hand,
       SUM(st.quantity) * p.cost_price AS value_at_cost,
       (SELECT MAX(so.order_date)
        FROM so_item si JOIN sales_order so ON so.so_id = si.so_id
        WHERE si.product_id = p.product_id) AS last_sold
FROM product p
JOIN stock st ON st.product_id = p.product_id
GROUP BY p.product_id, p.sku, p.name, p.cost_price
HAVING SUM(st.quantity) > 0"""


def chart_slow(db, today):
    d = db.df(SQL_SLOW)
    d["last_sold"] = pd.to_datetime(d.last_sold)
    d["idle"] = [(pd.Timestamp(today) - t).days if pd.notna(t) else None for t in d.last_sold]
    slow = d[(d.idle.isna()) | (d.idle >= 30)].copy()
    slow["label"] = ["never sold" if pd.isna(i) else f"last sale {int(i)} days ago" for i in slow.idle]
    slow["key"] = slow.idle.fillna(10_000)
    slow = slow.sort_values("value_at_cost").reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(9, 3.9))
    y = range(len(slow))
    cols = [CRITICAL if (pd.isna(i) or i >= 90) else WARNING for i in slow.idle]
    ax.barh(y, slow.value_at_cost, color=cols, height=0.6)
    for i, r in enumerate(slow.itertuples()):
        ax.text(r.value_at_cost + slow.value_at_cost.max() * 0.01, i,
                f"{inr(r.value_at_cost)}  ({int(r.on_hand)} units, {r.label})", va="center", fontsize=8.5, color=INK_2)
    ax.set_yticks(list(y))
    ax.set_yticklabels([f"{r.name}" for r in slow.itertuples()], fontsize=8.5)
    ax.set_xlim(0, slow.value_at_cost.max() * 1.6)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(rupees))
    ax.set_xlabel("Stock value at cost price")
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Patch(color=CRITICAL, label="No sale in 90+ days"),
                       Patch(color=WARNING, label="No sale in 30 to 89 days")], loc="lower right")
    ax.set_title("Stock value of products with no sale in the last 30 days")
    finish(fig, ax, "05_slow_stock", f"Correlated subquery finds each product's last sale date (as of {today}).")
    dead = slow[(slow.idle.isna()) | (slow.idle >= 90)]
    return {
        "id": "05_slow_stock", "title": "How much money is stuck in stock that is not selling?",
        "concept": "Correlated subquery (MAX order_date per product), JOIN, GROUP BY with HAVING",
        "sql": SQL_SLOW,
        "insight": (f"{len(dead)} products have not sold in 90 days or more, holding {inr(dead.value_at_cost.sum())} "
                    f"at cost; {int(dead.idle.isna().sum())} of them have never sold. This stock could be offered at a "
                    f"discount or bundled with A items, and no new purchase orders should be raised for it."),
    }


# =====================================================================
# 6. Warehouse x category stock value (heatmap)
# =====================================================================
SQL_HEAT = """SELECT w.name AS warehouse, c.name AS category,
       SUM(st.quantity * p.cost_price) AS value_at_cost
FROM stock st
JOIN warehouse w ON w.warehouse_id = st.warehouse_id
JOIN product p   ON p.product_id   = st.product_id
JOIN category c  ON c.category_id  = p.category_id
GROUP BY w.name, c.name"""


def chart_heat(db):
    d = db.df(SQL_HEAT)
    t = d.pivot_table(index="warehouse", columns="category", values="value_at_cost", fill_value=0)
    t = t[t.sum().sort_values(ascending=False).index]
    t = t.loc[t.sum(axis=1).sort_values(ascending=False).index]
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("seq", SEQ)
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.imshow(t.values, cmap=cmap, aspect="auto", vmin=0)
    vmax = t.values.max()
    for i in range(t.shape[0]):
        for j in range(t.shape[1]):
            v = t.values[i, j]
            ax.text(j, i, rupees(v) if v else "–", ha="center", va="center", fontsize=9,
                    color="white" if v > vmax * 0.55 else INK)
    ax.set_xticks(range(t.shape[1]))
    ax.set_xticklabels(t.columns, rotation=20, ha="right")
    ax.set_yticks(range(t.shape[0]))
    ax.set_yticklabels(t.index)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Stock value at cost, by warehouse and category")
    gaps = int((t.values == 0).sum())
    finish(fig, ax, "06_warehouse_heatmap",
           "Darker = more money in stock." + (" – = none of that category held there." if gaps else ""))
    share = t.sum(axis=1) / t.values.sum() * 100
    top_cell = d.loc[d.value_at_cost.idxmax()]
    return {
        "id": "06_warehouse_heatmap", "title": "Where is our stock money sitting?",
        "concept": "Four-table JOIN, SUM with GROUP BY on two columns; pivot in pandas",
        "sql": SQL_HEAT,
        "insight": (f"{share.index[0]} holds {share.iloc[0]:.0f}% of all stock value. The biggest single cell is "
                    f"{top_cell.category} in {top_cell.warehouse} ({inr(top_cell.value_at_cost)}). "
                    + (f"{share.index[-1]} holds only {share.iloc[-1]:.0f}%, so it can be refilled by transfer from "
                       f"{share.index[0]} before raising a new purchase order." if not gaps else
                       "Warehouses with gaps (–) can be refilled by transfer before raising a new purchase order.")),
    }


# =====================================================================
# 7. Seasonality by category (small multiples)
# =====================================================================
SQL_SEASON = """SELECT c.name AS category, so.order_date,
       SUM(si.quantity * si.unit_price) AS revenue
FROM sales_order so
JOIN so_item si  ON si.so_id = so.so_id
JOIN product p   ON p.product_id = si.product_id
JOIN category c  ON c.category_id = p.category_id
GROUP BY c.name, so.order_date"""


def chart_season(db):
    d = db.df(SQL_SEASON)
    d["month"] = pd.to_datetime(d.order_date).dt.to_period("M")
    m = d.groupby(["category", "month"]).revenue.sum().unstack(0).fillna(0).sort_index()
    order = m.sum().sort_values(ascending=False).index
    n = len(order)
    cols = 4
    rows = -(-n // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(9, 2.35 * rows + 0.4), sharex=True)
    axes = axes.ravel()
    labels = [p.strftime("%b %y") for p in m.index]
    x = range(len(m))
    peaks = {}
    for ax, cat in zip(axes, order):
        v = m[cat]
        ax.bar(x, v, color=BLUE, width=0.75)
        k = int(v.values.argmax())
        ax.bar([k], [v.iloc[k]], color=BLUE_DARK, width=0.75)
        peaks[cat] = (m.index[k].strftime("%b %Y"), v.sum())
        ax.set_title(cat, fontsize=9.5, pad=4)
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(rupees))
        ax.yaxis.set_major_locator(mticker.MaxNLocator(3))
        ax.tick_params(axis="y", labelsize=7.5)
        ax.set_xticks([0, len(m) // 2, len(m) - 1])
        ax.set_xticklabels([labels[0], labels[len(m) // 2], labels[-1]], fontsize=7.5)
        ax.grid(axis="x", visible=False)
    for ax in axes[n:]:
        ax.axis("off")
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    fig.text(0.01, 0.985, "Monthly revenue per category, " + m.index[0].strftime("%b %Y") + " to " +
             m.index[-1].strftime("%b %Y"), ha="left", va="top", fontsize=12.5, fontweight="bold")
    fig.text(0.01, 0.935, "Each panel has its own scale. Darker bar = that category's best month.",
             fontsize=9.5, color=INK_2, ha="left", va="top")
    fig.savefig(os.path.join(OUT, "07_seasonality.png"), bbox_inches="tight", facecolor="white")
    plt.close(fig)

    winter = [c for c in order if peaks[c][0][:3] in ("Nov", "Dec", "Jan")]
    in_winter = m.index.month.isin([11, 12, 1])
    w_share = (m[in_winter].sum() / m.sum() * 100).sort_values(ascending=False)
    s = w_share.index[0]
    return {
        "id": "07_seasonality", "title": "Do sales change with the season?",
        "concept": "Four-table JOIN, SUM with GROUP BY; months grouped in pandas",
        "sql": SQL_SEASON,
        "insight": (f"{s} is strongly seasonal: {w_share.iloc[0]:.0f}% of its yearly revenue comes in just "
                    f"3 months (Nov, Dec, Jan), and it sells almost nothing in summer. Categories whose best month "
                    f"is in Nov to Jan: {', '.join(winter) or 'none'}. "
                    f"Purchase orders for these should be placed by October so stock is in place before the rush."),
    }


# =====================================================================
# 8. Customer concentration
# =====================================================================
SQL_CUST = """SELECT c.shop_name, c.city,
       COUNT(DISTINCT so.so_id) AS orders,
       SUM(si.quantity * si.unit_price) AS revenue
FROM customer c
JOIN sales_order so ON so.customer_id = c.customer_id
JOIN so_item si     ON si.so_id = so.so_id
GROUP BY c.customer_id, c.shop_name, c.city
ORDER BY revenue DESC"""


def chart_customers(db):
    d = db.df(SQL_CUST)
    total = d.revenue.sum()
    top = d.head(10).iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 4.3))
    y = range(len(top))
    ax.barh(y, top.revenue, color=[BLUE_DARK if i >= len(top) - 3 else BLUE for i in y], height=0.65)
    for i, r in enumerate(top.itertuples()):
        ax.text(r.revenue + total * 0.002, i, f"{rupees(r.revenue)}  ·  {r.revenue / total * 100:.1f}%  ·  {r.orders} orders",
                va="center", fontsize=8.5, color=INK_2)
    ax.set_yticks(list(y))
    ax.set_yticklabels([f"{r.shop_name} ({r.city})" for r in top.itertuples()], fontsize=8.5)
    ax.set_xlim(0, top.revenue.max() * 1.45)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(rupees))
    ax.set_xlabel("Revenue")
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Top 10 of {len(d)} customers by revenue")
    finish(fig, ax, "08_top_customers", f"Labels: revenue · share of {inr(total)} total · number of orders.")
    t3 = d.head(3).revenue.sum() / total * 100
    t10 = d.head(10).revenue.sum() / total * 100
    return {
        "id": "08_top_customers", "title": "How much do we depend on a few customers?",
        "concept": "Three-table JOIN, COUNT(DISTINCT), SUM with GROUP BY, ORDER BY",
        "sql": SQL_CUST,
        "insight": (f"The top 3 customers give {t3:.1f}% of revenue and the top 10 give {t10:.1f}%, led by "
                    f"{d.shop_name[0]} ({d.revenue[0] / total * 100:.1f}%). With {t3:.0f}% of revenue from just 3 of "
                    f"{len(d)} shops, losing one of them would hurt badly: they deserve priority delivery and "
                    f"credit terms, and the next customers are worth growing to spread the risk."),
    }


_lock = threading.Lock()     # pyplot is not thread-safe; Flask may serve two requests at once


def render_all(db, out_dir):
    """Draws all charts into out_dir, writes charts.json there and returns its contents."""
    global OUT
    with _lock:
        OUT = out_dir
        os.makedirs(out_dir, exist_ok=True)
        last = db.df("SELECT MAX(order_date) AS d FROM sales_order").d[0]
        today = pd.to_datetime(last).date()
        since = (today - timedelta(days=90)).isoformat()
        charts = [chart_pareto(db), chart_cover(db, since), chart_portfolio(db), chart_supplier(db),
                  chart_slow(db, today), chart_heat(db), chart_season(db), chart_customers(db)]
        meta = {"source": "MySQL" if db.mysql else "SQLite (web/*.txt)", "as_of": today.isoformat(),
                "charts": charts}
        with open(os.path.join(out_dir, "charts.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=1, ensure_ascii=False)
        return meta


def main():
    db = DB()
    meta = render_all(db, os.path.join(ROOT, "docs", "charts"))
    db.close()
    if not db.mysql:   # the online version shows the charts drawn from its own sample data
        web = os.path.join(ROOT, "web", "charts")
        os.makedirs(web, exist_ok=True)
        for c in meta["charts"]:
            shutil.copy(os.path.join(ROOT, "docs", "charts", c["id"] + ".png"), web)
        shutil.copy(os.path.join(ROOT, "docs", "charts", "charts.json"), web)
    for c in meta["charts"]:
        print(f"{c['id']}: {c['insight']}")


if __name__ == "__main__":
    main()
