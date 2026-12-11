"""Draws the three design diagrams for the report and the viva:

    docs/diagrams/er_diagram.svg      ER diagram in Chen notation (entities, relationships, attributes)
    docs/diagrams/schema_diagram.svg  relational schema: every table, PK underlined, arrows FK -> PK
    docs/diagrams/normalization.svg   UNF -> 1NF -> 2NF -> 3NF/BCNF with the functional dependencies

Run:  python tools/make_diagrams.py
The positions are written by hand below, so the diagrams stay the same every time.
"""
import math
import re
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "diagrams")

INK = "#1d2433"
MUTED = "#5f6b7a"
ENTITY_FILL = "#e8eaf6"      # light indigo, same family as the app
REL_FILL = "#ffffff"
KEY_FILL = "#ffffff"
ACCENT = "#283593"
FONT = "font-family='Segoe UI, Arial, sans-serif'"


def text_width(s, size=13):
    """Rough width of a string in px (no font metrics available here)."""
    return len(s) * size * 0.56


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_doc(width, height, body):
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
            f"viewBox='0 0 {width} {height}' {FONT}>\n"
            f"<rect width='100%' height='100%' fill='#ffffff'/>\n{body}\n</svg>\n")


# =====================================================================
# 1. ER diagram (Chen notation)
# =====================================================================
class ER:
    def __init__(self):
        self.lines = []     # drawn first, so shapes sit on top of line ends
        self.shapes = []
        self.labels = []
        self.pos = {}       # name -> (x, y)

    def entity(self, name, x, y):
        w, h = text_width(name, 15) + 34, 42
        self.pos[name] = (x, y)
        self.shapes.append(
            f"<rect x='{x - w / 2:.1f}' y='{y - h / 2}' width='{w:.1f}' height='{h}' fill='{ENTITY_FILL}' "
            f"stroke='{INK}' stroke-width='1.6'/>"
            f"<text x='{x}' y='{y + 5}' text-anchor='middle' font-size='15' font-weight='600' fill='{INK}'>{name}</text>")

    def relationship(self, name, x, y):
        hw, hh = text_width(name, 12) / 2 + 30, 30
        self.pos[name] = (x, y)
        self.shapes.append(
            f"<polygon points='{x - hw:.1f},{y} {x},{y - hh} {x + hw:.1f},{y} {x},{y + hh}' fill='{REL_FILL}' "
            f"stroke='{INK}' stroke-width='1.6'/>"
            f"<text x='{x}' y='{y + 4}' text-anchor='middle' font-size='12' font-weight='600' fill='{INK}'>{name}</text>")

    def attribute(self, owner, name, x, y, key=False, derived=False):
        rx, ry = text_width(name, 12) / 2 + 13, 16
        self.line_xy(self.pos[owner], (x, y))
        dash = " stroke-dasharray='5 3'" if derived else ""
        deco = " text-decoration='underline'" if key else ""
        weight = " font-weight='600'" if key else ""
        self.shapes.append(
            f"<ellipse cx='{x}' cy='{y}' rx='{rx:.1f}' ry='{ry}' fill='{KEY_FILL}' stroke='{INK}' stroke-width='1.2'{dash}/>"
            f"<text x='{x}' y='{y + 4}' text-anchor='middle' font-size='12' fill='{INK}'{deco}{weight}>{name}</text>")

    def line_xy(self, a, b, double=False):
        (x1, y1), (x2, y2) = a, b
        if double:   # total participation: two parallel lines
            self.lines.append(f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{INK}' stroke-width='6'/>"
                              f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='#fff' stroke-width='2.4'/>")
        else:
            self.lines.append(f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{INK}' stroke-width='1.4'/>")

    def connect(self, entity, rel, card, total=False, at=None, label_side=1):
        """Line entity -- relationship, with the cardinality written beside the line."""
        a = at or self.pos[entity]
        b = self.pos[rel]
        self.line_xy(a, b, total)
        mx, my = (a[0] * 0.45 + b[0] * 0.55), (a[1] * 0.45 + b[1] * 0.55)
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * 14 * label_side, dx / length * 14 * label_side
        self.labels.append(f"<text x='{mx + nx:.1f}' y='{my + ny + 5:.1f}' text-anchor='middle' font-size='15' "
                           f"font-weight='700' fill='{ACCENT}'>{card}</text>")


def er_diagram():
    d = ER()
    W, H = 1900, 1290

    # ---- aggregation box: STOCK = PRODUCT -- STORED_IN -- WAREHOUSE treated as one unit
    box = (690, 190, 1210, 912)   # x1, y1, x2, y2

    d.entity("CATEGORY", 950, 50)
    d.relationship("BELONGS_TO", 950, 140)
    d.entity("PRODUCT", 950, 400)
    d.relationship("STORED_IN", 950, 580)
    d.entity("WAREHOUSE", 950, 760)
    d.relationship("LOGS", 950, 985)
    d.entity("STOCK_MOVEMENT", 950, 1100)

    d.entity("SUPPLIER", 250, 400)
    d.relationship("SUPPLIES", 600, 400)
    d.relationship("ORDERED_FROM", 250, 580)
    d.entity("PURCHASE_ORDER", 250, 760)
    d.relationship("PO_LINE", 600, 580)
    d.relationship("DELIVERED_TO", 600, 760)

    d.entity("CUSTOMER", 1650, 400)
    d.relationship("PLACES", 1650, 580)
    d.entity("SALES_ORDER", 1650, 760)
    d.relationship("SO_LINE", 1300, 580)
    d.relationship("SHIPS_FROM", 1300, 760)

    # ---- relationships (cardinality; double line = total participation)
    d.connect("CATEGORY", "BELONGS_TO", "1", label_side=-1)
    d.connect("PRODUCT", "BELONGS_TO", "N", total=True, label_side=1)
    d.connect("SUPPLIER", "SUPPLIES", "M")
    d.connect("PRODUCT", "SUPPLIES", "N", label_side=-1)
    d.connect("PRODUCT", "STORED_IN", "M", label_side=-1)
    d.connect("WAREHOUSE", "STORED_IN", "N", label_side=1)
    d.connect("SUPPLIER", "ORDERED_FROM", "1", label_side=-1)
    d.connect("PURCHASE_ORDER", "ORDERED_FROM", "N", total=True, label_side=1)
    d.connect("WAREHOUSE", "DELIVERED_TO", "1", label_side=-1)
    d.connect("PURCHASE_ORDER", "DELIVERED_TO", "N", total=True, label_side=-1)
    d.connect("PURCHASE_ORDER", "PO_LINE", "M", total=True, label_side=-1)
    d.connect("PRODUCT", "PO_LINE", "N", label_side=1)
    d.connect("CUSTOMER", "PLACES", "1", label_side=-1)
    d.connect("SALES_ORDER", "PLACES", "N", total=True, label_side=1)
    d.connect("WAREHOUSE", "SHIPS_FROM", "1", label_side=1)
    d.connect("SALES_ORDER", "SHIPS_FROM", "N", total=True, label_side=1)
    d.connect("SALES_ORDER", "SO_LINE", "M", total=True, label_side=1)
    d.connect("PRODUCT", "SO_LINE", "N", label_side=-1)
    d.connect("STOCK (aggregation)", "LOGS", "1", at=(950, box[3]), label_side=-1)
    d.connect("STOCK_MOVEMENT", "LOGS", "N", total=True, label_side=1)

    # ---- attributes
    d.attribute("CATEGORY", "category_id", 790, 40, key=True)
    d.attribute("CATEGORY", "name", 1100, 28)
    d.attribute("CATEGORY", "description", 1130, 80)

    for name, ang, key in [("is_active", -170, False), ("reorder_level", -150, False), ("unit", -130, False),
                           ("product_id", -110, True), ("sku", -70, False), ("name", -50, False),
                           ("cost_price", -30, False), ("selling_price", -10, False)]:
        r = 190
        d.attribute("PRODUCT", name, round(950 + r * math.cos(math.radians(ang))),
                    round(400 + r * math.sin(math.radians(ang))), key=key)

    d.attribute("STORED_IN", "quantity", 800, 610)
    d.attribute("STORED_IN", "last_updated", 1095, 610)

    d.attribute("WAREHOUSE", "warehouse_id", 790, 835, key=True)
    d.attribute("WAREHOUSE", "name", 875, 878)
    d.attribute("WAREHOUSE", "city", 1025, 878)
    d.attribute("WAREHOUSE", "capacity", 1110, 835)

    d.attribute("STOCK_MOVEMENT", "movement_id", 735, 1075, key=True)
    d.attribute("STOCK_MOVEMENT", "movement_type", 750, 1145)
    d.attribute("STOCK_MOVEMENT", "quantity", 870, 1190)
    d.attribute("STOCK_MOVEMENT", "ref_type", 1030, 1190)
    d.attribute("STOCK_MOVEMENT", "ref_id", 1150, 1145)
    d.attribute("STOCK_MOVEMENT", "moved_at", 1165, 1075)

    for name, ang, key in [("phone", 160, False), ("email", 180, False), ("state", -160, False),
                           ("city", -130, False), ("supplier_id", -100, True), ("name", -70, False),
                           ("gstin", -40, False)]:
        r = 155
        d.attribute("SUPPLIER", name, round(250 + r * math.cos(math.radians(ang))),
                    round(400 + r * math.sin(math.radians(ang))), key=key)
    d.attribute("SUPPLIES", "supply_price", 545, 322)
    d.attribute("SUPPLIES", "lead_time_days", 545, 478)

    d.attribute("PO_LINE", "quantity", 520, 700)
    d.attribute("PO_LINE", "unit_cost", 640, 693)

    for name, ang, key in [("status", 55, False), ("po_id", 92, True), ("order_date", 128, False),
                           ("expected_date", 160, False), ("received_date", 190, False)]:
        r = 155
        d.attribute("PURCHASE_ORDER", name, round(250 + r * math.cos(math.radians(ang))),
                    round(760 + r * math.sin(math.radians(ang))), key=key)

    for name, ang, key in [("credit_limit", 25, False), ("phone", 0, False), ("state", -25, False),
                           ("city", -55, False), ("customer_id", -90, True), ("shop_name", -125, False),
                           ("owner_name", -155, False), ("gstin", 180, False)]:
        r = 165
        d.attribute("CUSTOMER", name, round(1650 + r * math.cos(math.radians(ang))),
                    round(400 + r * math.sin(math.radians(ang))), key=key)

    d.attribute("SO_LINE", "quantity", 1380, 700)
    d.attribute("SO_LINE", "unit_price", 1257, 693)

    for name, ang, key, derived in [("order_total", 20, False, True), ("status", 50, False, False),
                                    ("so_id", 88, True, False), ("order_date", 125, False, False)]:
        r = 155
        d.attribute("SALES_ORDER", name, round(1650 + r * math.cos(math.radians(ang))),
                    round(760 + r * math.sin(math.radians(ang))), key=key, derived=derived)

    agg = (f"<rect x='{box[0]}' y='{box[1]}' width='{box[2] - box[0]}' height='{box[3] - box[1]}' rx='10' "
           f"fill='none' stroke='{ACCENT}' stroke-width='1.6' stroke-dasharray='9 5'/>"
           f"<text x='{box[0] + 12}' y='{box[1] + 22}' font-size='13' font-weight='700' fill='{ACCENT}'>STOCK</text>"
           f"<text x='{box[0] + 12}' y='{box[1] + 38}' font-size='11' fill='{MUTED}'>(aggregation)</text>")

    title = (f"<text x='40' y='46' font-size='24' font-weight='700' fill='{INK}'>StockSense: ER diagram</text>"
             f"<text x='40' y='70' font-size='13' fill='{MUTED}'>Chen notation · 8 entities, 10 relationships</text>")

    # ---- legend (bottom left)
    lx, ly = 40, 1010
    legend = [f"<rect x='{lx}' y='{ly}' width='560' height='250' rx='8' fill='#f6f7f9' stroke='#e1e4ea'/>",
              f"<text x='{lx + 16}' y='{ly + 28}' font-size='14' font-weight='700' fill='{INK}'>How to read it</text>"]
    rows = [
        (f"<rect x='{lx + 20}' y='{ly + 44}' width='70' height='26' fill='{ENTITY_FILL}' stroke='{INK}' stroke-width='1.4'/>",
         "Entity (becomes a table)"),
        (f"<polygon points='{lx + 20},{ly + 89} {lx + 55},{ly + 76} {lx + 90},{ly + 89} {lx + 55},{ly + 102}' fill='#fff' stroke='{INK}' stroke-width='1.4'/>",
         "Relationship: 1:N becomes a foreign key, M:N becomes its own table"),
        (f"<ellipse cx='{lx + 55}' cy='{ly + 121}' rx='35' ry='12' fill='#fff' stroke='{INK}'/>"
         f"<text x='{lx + 55}' y='{ly + 125}' text-anchor='middle' font-size='11' font-weight='600' text-decoration='underline'>key</text>",
         "Attribute; underlined = primary key"),
        (f"<ellipse cx='{lx + 55}' cy='{ly + 151}' rx='35' ry='12' fill='#fff' stroke='{INK}' stroke-dasharray='5 3'/>",
         "Derived attribute (computed by a view, not stored)"),
        (f"<line x1='{lx + 20}' y1='{ly + 181}' x2='{lx + 90}' y2='{ly + 181}' stroke='{INK}' stroke-width='6'/>"
         f"<line x1='{lx + 20}' y1='{ly + 181}' x2='{lx + 90}' y2='{ly + 181}' stroke='#fff' stroke-width='2.4'/>",
         "Total participation (every row must take part)"),
        (f"<rect x='{lx + 20}' y='{ly + 199}' width='70' height='26' rx='5' fill='none' stroke='{ACCENT}' stroke-width='1.4' stroke-dasharray='7 4'/>",
         "Aggregation: a relationship used as an entity"),
    ]
    for i, (shape, words) in enumerate(rows):
        legend.append(shape)
        legend.append(f"<text x='{lx + 108}' y='{ly + 62 + i * 30}' font-size='12.5' fill='{INK}'>{esc(words)}</text>")
    legend.append(f"<text x='{lx + 360}' y='{ly + 62}' font-size='15' font-weight='700' fill='{ACCENT}'>1, M, N</text>")
    legend.append(f"<text x='{lx + 425}' y='{ly + 62}' font-size='12' fill='{INK}'>= cardinality</text>")

    # ---- mapping note (bottom right)
    nx, ny = 1300, 1010
    note = [f"<rect x='{nx}' y='{ny}' width='560' height='250' rx='8' fill='#f6f7f9' stroke='#e1e4ea'/>",
            f"<text x='{nx + 16}' y='{ny + 28}' font-size='14' font-weight='700' fill='{INK}'>ER to tables (01_schema.sql)</text>"]
    for i, line in enumerate([
        "SUPPLIES (M:N)  →  product_supplier(product_id, supplier_id, …)",
        "STORED_IN (M:N)  →  stock(product_id, warehouse_id, quantity, …)",
        "PO_LINE (M:N)  →  po_item(po_id, product_id, quantity, unit_cost)",
        "SO_LINE (M:N)  →  so_item(so_id, product_id, quantity, unit_price)",
        "LOGS (1:N on STOCK)  →  composite FK (product_id, warehouse_id)",
        "1:N relationships  →  FK on the N side, NOT NULL if total",
        "order_total  →  view v_order_totals (derived, not stored)",
    ]):
        note.append(f"<text x='{nx + 16}' y='{ny + 58 + i * 27}' font-size='12.5' fill='{INK}'>{esc(line)}</text>")

    body = "\n".join([title, agg] + d.lines + d.shapes + d.labels + legend + note)
    return svg_doc(W, H, body)


# =====================================================================
# 2. Relational schema diagram (FK -> PK arrows)
# =====================================================================
TABLES = [
    ("category", ["category_id", "name", "description"], ["category_id"]),
    ("product", ["product_id", "sku", "name", "category_id", "unit", "cost_price", "selling_price",
                 "reorder_level", "is_active"], ["product_id"]),
    ("supplier", ["supplier_id", "name", "gstin", "city", "state", "phone", "email"], ["supplier_id"]),
    ("product_supplier", ["product_id", "supplier_id", "supply_price", "lead_time_days"], ["product_id", "supplier_id"]),
    ("warehouse", ["warehouse_id", "name", "city", "capacity"], ["warehouse_id"]),
    ("stock", ["product_id", "warehouse_id", "quantity", "last_updated"], ["product_id", "warehouse_id"]),
    ("stock_movement", ["movement_id", "product_id", "warehouse_id", "movement_type", "quantity", "ref_type",
                        "ref_id", "moved_at"], ["movement_id"]),
    ("customer", ["customer_id", "shop_name", "owner_name", "gstin", "city", "state", "phone", "credit_limit"],
     ["customer_id"]),
    ("purchase_order", ["po_id", "supplier_id", "warehouse_id", "order_date", "expected_date", "received_date",
                        "status"], ["po_id"]),
    ("po_item", ["po_id", "product_id", "quantity", "unit_cost"], ["po_id", "product_id"]),
    ("sales_order", ["so_id", "customer_id", "warehouse_id", "order_date", "status"], ["so_id"]),
    ("so_item", ["so_id", "product_id", "quantity", "unit_price"], ["so_id", "product_id"]),
]

# (from table, [from columns], to table, [to columns]) - straight from the FOREIGN KEY clauses
FKS = [
    ("product", ["category_id"], "category", ["category_id"]),
    ("product_supplier", ["product_id"], "product", ["product_id"]),
    ("product_supplier", ["supplier_id"], "supplier", ["supplier_id"]),
    ("stock", ["product_id"], "product", ["product_id"]),
    ("stock", ["warehouse_id"], "warehouse", ["warehouse_id"]),
    ("stock_movement", ["product_id", "warehouse_id"], "stock", ["product_id", "warehouse_id"]),
    ("purchase_order", ["supplier_id"], "supplier", ["supplier_id"]),
    ("purchase_order", ["warehouse_id"], "warehouse", ["warehouse_id"]),
    ("po_item", ["po_id"], "purchase_order", ["po_id"]),
    ("po_item", ["product_id"], "product", ["product_id"]),
    ("sales_order", ["customer_id"], "customer", ["customer_id"]),
    ("sales_order", ["warehouse_id"], "warehouse", ["warehouse_id"]),
    ("so_item", ["so_id"], "sales_order", ["so_id"]),
    ("so_item", ["product_id"], "product", ["product_id"]),
]


def schema_diagram():
    lane_gap = 13
    name_w = 170                             # column for the table names, left of the cells
    left = 60 + lane_gap * len(FKS) + name_w # tables start right of the arrow lanes and the names
    top = 100
    cell_h = 30
    name_h = 0

    # how many arrows leave below / arrive above each table -> height of the gap under it
    leave = {t[0]: 0 for t in TABLES}
    arrive = {t[0]: 0 for t in TABLES}
    for f in FKS:
        leave[f[0]] += 1
        arrive[f[2]] += 1

    # place tables, one per row
    cells = {}     # (table, column) -> (x_left, x_right, y_top)
    shapes = []
    y = top
    row_top = {}
    gap_after = {}
    names = [t[0] for t in TABLES]
    for i, (tname, cols, pk) in enumerate(TABLES):
        y += arrive[tname] * 9                # room for arrows coming in from above
        row_top[tname] = y
        shapes.append(f"<text x='{left - 14}' y='{y + 20}' text-anchor='end' font-size='14' font-weight='700' "
                      f"fill='{ACCENT}'>{tname.upper()}</text>")
        x = left
        cy = y + name_h
        for c in cols:
            w = max(text_width(c, 12.5) + 22, 62)
            is_pk = c in pk
            shapes.append(f"<rect x='{x:.1f}' y='{cy}' width='{w:.1f}' height='{cell_h}' fill='#ffffff' "
                          f"stroke='{INK}' stroke-width='1.2'/>")
            deco = " text-decoration='underline' font-weight='700'" if is_pk else ""
            shapes.append(f"<text x='{x + w / 2:.1f}' y='{cy + 19}' text-anchor='middle' font-size='12.5' "
                          f"fill='{INK}'{deco}>{c}</text>")
            cells[(tname, c)] = (x, x + w, cy)
            x += w
        nxt = names[i + 1] if i + 1 < len(names) else None
        gap = 22 + leave[tname] * 9 + (arrive[nxt] * 9 if nxt else 0)
        gap_after[tname] = gap
        y = cy + cell_h + gap

    height = y + 30
    width = max(c[1] for c in cells.values()) + 60

    # lanes: longest arrows get the leftmost lanes so lines cross less
    def span(f):
        return names.index(f[0]) - names.index(f[2])
    order = sorted(range(len(FKS)), key=lambda i: -span(FKS[i]))
    lane_x = {fi: 40 + k * lane_gap for k, fi in enumerate(order)}

    leave_used = {n: 0 for n in names}
    arrive_used = {n: 0 for n in names}
    arrows = []
    # arrows that leave a row: the one whose lane is further left leaves from a lower sub-lane
    for fi in sorted(range(len(FKS)), key=lambda i: lane_x[i]):
        src, scols, dst, dcols = FKS[fi]
        sx = sum((cells[(src, c)][0] + cells[(src, c)][1]) / 2 for c in scols) / len(scols)
        sy = cells[(src, scols[0])][2] + cell_h
        tx = sum((cells[(dst, c)][0] + cells[(dst, c)][1]) / 2 for c in dcols) / len(dcols)
        ty = row_top[dst] + name_h
        leave_used[src] += 1
        arrive_used[dst] += 1
        y_out = sy + 8 + (leave[src] - leave_used[src] + 1) * 9
        y_in = row_top[dst] - (arrive[dst] - arrive_used[dst] + 1) * 9 + 4
        lx = lane_x[fi]
        start = sy + (6 if len(scols) > 1 else 0)     # composite keys start / end at their bracket
        end = ty - (6 if len(dcols) > 1 else 0)
        path = (f"M{sx:.1f},{start} V{y_out} H{lx} V{y_in} H{tx:.1f} V{end - 7}")
        arrows.append(f"<path d='{path}' fill='none' stroke='{INK}' stroke-width='1.3' stroke-linejoin='round'/>"
                      f"<polygon points='{tx - 5:.1f},{end - 8} {tx + 5:.1f},{end - 8} {tx:.1f},{end}' fill='{INK}'/>")
        for t, cs, yy in [(src, scols, sy), (dst, dcols, None)]:
            if len(cs) > 1:      # composite key: bracket under / over both cells
                x1 = cells[(t, cs[0])][0] + 10
                x2 = cells[(t, cs[-1])][1] - 10
                if yy is not None:
                    arrows.append(f"<path d='M{x1:.1f},{yy} v6 H{x2:.1f} v-6' fill='none' stroke='{INK}' stroke-width='1.3'/>")
                else:
                    arrows.append(f"<path d='M{x1:.1f},{ty} v-6 H{x2:.1f} v6' fill='none' stroke='{INK}' stroke-width='1.3'/>")

    title = (f"<text x='40' y='46' font-size='24' font-weight='700' fill='{INK}'>StockSense: relational schema diagram</text>"
             f"<text x='40' y='70' font-size='13' fill='{MUTED}'>12 tables · primary keys underlined · "
             f"each arrow goes from a foreign key to the primary key it references</text>")
    return svg_doc(round(width), round(height), "\n".join([title] + arrows + shapes))


# =====================================================================
# 3. Normalization: dependency diagram + decomposition steps
# =====================================================================
def relation_box(x, y, name, cols, pk, note=None, w=None):
    """A relation drawn as a titled card listing its columns; PK underlined."""
    line_h = 19
    w = w or max(max(text_width(c, 12.5) for c in cols) + 30, text_width(name, 13.5) + 30, 150)
    h = 36 + line_h * len(cols) + (20 if note else 0)
    out = [f"<rect x='{x}' y='{y}' width='{w:.0f}' height='{h}' rx='6' fill='#ffffff' stroke='{INK}' stroke-width='1.2'/>",
           f"<rect x='{x}' y='{y}' width='{w:.0f}' height='28' rx='6' fill='{ENTITY_FILL}' stroke='{INK}' stroke-width='1.2'/>",
           f"<rect x='{x + 1}' y='{y + 20}' width='{w - 2:.0f}' height='8' fill='{ENTITY_FILL}'/>",
           f"<text x='{x + 12}' y='{y + 19}' font-size='13.5' font-weight='700' fill='{INK}'>{esc(name)}</text>"]
    for i, c in enumerate(cols):
        deco = " text-decoration='underline' font-weight='700'" if c in pk else ""
        out.append(f"<text x='{x + 12}' y='{y + 47 + i * line_h}' font-size='12.5' fill='{INK}'{deco}>{esc(c)}</text>")
    if note:
        out.append(f"<text x='{x + 12}' y='{y + h - 10}' font-size='11' fill='{MUTED}'>{esc(note)}</text>")
    return out, w, h


def normalization_diagram():
    W = 1900
    out = [f"<text x='40' y='46' font-size='24' font-weight='700' fill='{INK}'>StockSense: normalization</text>",
           f"<text x='40' y='70' font-size='13' fill='{MUTED}'>The owner's single sales register, normalized step by step "
           f"into the tables of 01_schema.sql (details: docs/normalization.md)</text>"]

    # ---------- part A: functional dependency diagram of the 1NF relation
    out.append(f"<text x='40' y='122' font-size='17' font-weight='700' fill='{INK}'>A. Functional dependencies in SALES_1NF</text>")
    out.append(f"<text x='40' y='144' font-size='12.5' fill='{MUTED}'>Key = (order_no, sku). Arrows above the row: full dependency. "
               f"Below: partial dependencies (break 2NF) and transitive dependencies (break 3NF).</text>")
    cols = ["order_no", "sku", "qty", "unit_price", "order_date", "shop_phone", "shop_name", "shop_city",
            "product_name", "category_name", "category_desc", "cost_price"]
    x0, ry, ch = 60, 250, 34
    xs = {}
    x = x0
    for c in cols:
        w = text_width(c, 13) + 30
        xs[c] = (x, x + w)
        key = c in ("order_no", "sku")
        out.append(f"<rect x='{x:.1f}' y='{ry}' width='{w:.1f}' height='{ch}' fill='{'#ffffff'}' stroke='{INK}' stroke-width='1.3'/>")
        deco = " text-decoration='underline' font-weight='700'" if key else ""
        out.append(f"<text x='{x + w / 2:.1f}' y='{ry + 22}' text-anchor='middle' font-size='13' fill='{INK}'{deco}>{c}</text>")
        x += w

    row_end = x

    def mid(c, shift=0):
        return (xs[c][0] + xs[c][1]) / 2 + shift

    def fd(dets, deps, level, color, label, below=True, shift=0):
        """Navathe-style FD: stems from determinants to a bar, arrows from the bar to dependents."""
        base = ry + ch if below else ry
        bar = base + level if below else base - level
        all_x = [mid(c, shift) for c in dets] + [mid(c, shift) for c in deps]
        g = [f"<line x1='{min(all_x):.1f}' y1='{bar}' x2='{max(all_x):.1f}' y2='{bar}' stroke='{color}' stroke-width='1.6'/>"]
        for c in dets:
            g.append(f"<line x1='{mid(c, shift):.1f}' y1='{base}' x2='{mid(c, shift):.1f}' y2='{bar}' stroke='{color}' stroke-width='1.6'/>")
        for c in deps:
            tip = base + 1 if below else base - 1
            back = 9 if below else -9
            g.append(f"<line x1='{mid(c, shift):.1f}' y1='{bar}' x2='{mid(c, shift):.1f}' y2='{tip + back}' stroke='{color}' stroke-width='1.6'/>")
            g.append(f"<polygon points='{mid(c, shift) - 5:.1f},{tip + back} {mid(c, shift) + 5:.1f},{tip + back} {mid(c, shift):.1f},{tip}' fill='{color}'/>")
        lx = row_end + 24          # labels in one column right of the row, clear of every arrow
        g.append(f"<line x1='{max(all_x):.1f}' y1='{bar}' x2='{lx - 6:.1f}' y2='{bar}' stroke='{color}' "
                 f"stroke-width='1' stroke-dasharray='3 3'/>")
        g.append(f"<text x='{lx:.1f}' y='{bar + 4}' font-size='12' font-weight='600' fill='{color}'>{esc(label)}</text>")
        return g

    FULL, PART, TRANS = "#2e7d32", "#b26a00", "#c62828"
    out += fd(["order_no", "sku"], ["qty", "unit_price"], 34, FULL, "FD5 full: (order_no, sku) → qty, unit_price", below=False)
    out += fd(["order_no"], ["order_date", "shop_phone"], 30, PART, "FD1 partial: order_no → order_date, shop_phone", shift=-14)
    out += fd(["sku"], ["product_name", "category_name", "cost_price"], 62, PART,
              "FD3 partial: sku → product_name, category_name, cost_price", shift=14)
    out += fd(["shop_phone"], ["shop_name", "shop_city"], 94, TRANS, "FD2 transitive: shop_phone → shop_name, shop_city", shift=12)
    out += fd(["category_name"], ["category_desc"], 126, TRANS, "FD4 transitive: category_name → category_desc", shift=10)

    # ---------- part B: decomposition steps
    top = 470
    out.append(f"<text x='40' y='{top}' font-size='17' font-weight='700' fill='{INK}'>B. Decomposition, one normal form at a time</text>")
    colx = [40, 470, 930, 1400]
    heads = [("UNF", "repeating groups in one cell"),
             ("1NF", "atomic values, key (order_no, sku)"),
             ("2NF", "no partial dependency"),
             ("3NF and BCNF", "no transitive dependency; every determinant is a key")]
    for (h, sub), cx in zip(heads, colx):
        out.append(f"<text x='{cx}' y='{top + 40}' font-size='16' font-weight='700' fill='{ACCENT}'>{h}</text>")
        out.append(f"<text x='{cx}' y='{top + 60}' font-size='12' fill='{MUTED}'>{esc(sub)}</text>")

    y0 = top + 80
    g, _, _ = relation_box(colx[0], y0, "SALES_REGISTER",
                           ["order_no", "order_date", "shop_name", "shop_city", "shop_phone",
                            "items { sku, product, category, qty, price } ...",
                            "supplier_details { name (city) } ..."],
                           ["order_no"], note="one row per order, lists inside cells", w=330)
    out += g

    g, _, h1 = relation_box(colx[1], y0, "SALES_1NF",
                            ["order_no", "sku", "order_date", "shop_phone", "shop_name", "shop_city",
                             "product_name", "category_name", "category_desc", "cost_price", "qty", "unit_price"],
                            ["order_no", "sku"], w=300)
    out += g
    g, _, _ = relation_box(colx[1], y0 + h1 + 20, "PRODUCT_SUPPLIER_1NF",
                           ["sku", "supplier_gstin", "supplier_name", "supplier_city", "supply_price", "lead_time_days"],
                           ["sku", "supplier_gstin"], w=300)
    out += g

    y = y0
    for name, cs, pk in [("ORDER_2NF", ["order_no", "order_date", "shop_phone", "shop_name", "shop_city"], ["order_no"]),
                         ("ORDER_ITEM_2NF", ["order_no", "sku", "qty", "unit_price"], ["order_no", "sku"]),
                         ("PRODUCT_2NF", ["sku", "product_name", "category_name", "category_desc", "cost_price"], ["sku"]),
                         ("SUPPLIER_2NF", ["supplier_gstin", "supplier_name", "supplier_city"], ["supplier_gstin"]),
                         ("PRODUCT_SUPPLIER_2NF", ["sku", "supplier_gstin", "supply_price", "lead_time_days"],
                          ["sku", "supplier_gstin"])]:
        g, _, h = relation_box(colx[2], y, name, cs, pk, w=300)
        out += g
        y += h + 14

    # 3NF: two columns of cards
    final = [("customer", ["customer_id", "shop_name", "city", "phone"], ["customer_id"], "from ORDER_2NF (FD2)"),
             ("sales_order", ["so_id", "customer_id", "order_date"], ["so_id"], "from ORDER_2NF"),
             ("so_item", ["so_id", "product_id", "quantity", "unit_price"], ["so_id", "product_id"], "= ORDER_ITEM_2NF"),
             ("category", ["category_id", "name", "description"], ["category_id"], "from PRODUCT_2NF (FD4)"),
             ("product", ["product_id", "sku", "name", "category_id", "cost_price"], ["product_id"], "from PRODUCT_2NF"),
             ("supplier", ["supplier_id", "gstin", "name", "city"], ["supplier_id"], "= SUPPLIER_2NF"),
             ("product_supplier", ["product_id", "supplier_id", "supply_price", "lead_time_days"],
              ["product_id", "supplier_id"], "= PRODUCT_SUPPLIER_2NF")]
    ya, yb = y0, y0
    for i, (name, cs, pk, note) in enumerate(final):
        if i < 4:
            g, _, h = relation_box(colx[3], ya, name, cs, pk, note=note, w=225)
            ya += h + 14
        else:
            g, _, h = relation_box(colx[3] + 240, yb, name, cs, pk, note=note, w=225)
            yb += h + 14
        out += g

    # arrows between columns
    for (xa, xb, label) in [(colx[0] + 335, colx[1] - 5, "1NF"), (colx[1] + 305, colx[2] - 5, "2NF"),
                            (colx[2] + 305, colx[3] - 5, "3NF")]:
        ay = y0 + 150
        out.append(f"<line x1='{xa}' y1='{ay}' x2='{xb - 9}' y2='{ay}' stroke='{ACCENT}' stroke-width='2'/>"
                   f"<polygon points='{xb - 10},{ay - 6} {xb},{ay} {xb - 10},{ay + 6}' fill='{ACCENT}'/>")

    # ---------- part C: anomalies fixed + BCNF note
    by = max(ya, yb, y) + 30
    out.append(f"<rect x='40' y='{by}' width='{W - 80}' height='120' rx='8' fill='#f6f7f9' stroke='#e1e4ea'/>")
    out.append(f"<text x='60' y='{by + 30}' font-size='15' font-weight='700' fill='{INK}'>What this fixes</text>")
    for i, line in enumerate([
        "Insertion: a new shop is a row in customer, so it no longer needs a fake order.   "
        "Update: a shop's phone is stored once, in customer.",
        "Deletion: cancelling a shop's only order keeps the shop.   "
        "BCNF: in every table the only determinants are keys (PK, or UNIQUE sku / gstin / phone / name).",
        "Then the operational tables are added: warehouse, stock, purchase_order, po_item and stock_movement, "
        "all in BCNF. Order totals are derived, so they live in the view v_order_totals.",
    ]):
        out.append(f"<text x='60' y='{by + 56 + i * 22}' font-size='13' fill='{INK}'>{esc(line)}</text>")

    H = by + 150
    return svg_doc(W, H, "\n".join(out))


def turned(svg):
    """The same drawing turned 90 degrees anticlockwise (top towards the binding), to fill a portrait A4 page."""
    w = int(re.search(r"width='(\d+)'", svg).group(1))
    h = int(re.search(r"height='(\d+)'", svg).group(1))
    inner = svg[svg.index(">") + 1:svg.rindex("</svg>")]
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{h}' height='{w}' viewBox='0 0 {h} {w}' {FONT}>\n"
            f"<g transform='translate(0 {w}) rotate(-90)'>{inner}</g>\n</svg>\n")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fname, make in [("er_diagram.svg", er_diagram), ("schema_diagram.svg", schema_diagram),
                        ("normalization.svg", normalization_diagram)]:
        svg = make()
        with open(os.path.join(OUT, fname), "w", encoding="utf-8") as f:
            f.write(svg)
        print("wrote docs/diagrams/" + fname)
        if fname != "schema_diagram.svg":
            portrait = fname.replace(".svg", "_portrait.svg")
            with open(os.path.join(OUT, portrait), "w", encoding="utf-8") as f:
                f.write(turned(svg))
            print("wrote docs/diagrams/" + portrait)
