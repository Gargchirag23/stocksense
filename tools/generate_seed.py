"""
generate_seed.py - produces sql/02_seed.sql

You do NOT need to run this; 02_seed.sql is already generated.
It exists so you can explain how the sample data was made.

How it works (a tiny day-by-day simulation of the business):
  1. Fixed master data: categories, products, suppliers, warehouses, customers.
  2. ~250 sales orders are spread over Dec-2025 .. Nov-2026 with a
     seasonal pattern (winter peak, Diwali peak, school-reopening peak).
  3. Every day we (a) receive purchase orders that arrive that day,
     (b) ship that day's sales from stock, (c) on review days, raise a
     purchase order for anything running low.
  4. Every stock change is also written as a stock_movement row, so
     opening + IN - OUT always equals the final stock (audit-consistent).

Deliberate patterns for the analysis:
  * Ludhiana Woollen Mills (supplier 2) delivers late most of the time.
  * Products 7, 15, 28 never sell; product 16 (a fad item) stops selling after March.
  * Woollen/thermal socks spike in Nov-Jan; zari & embroidery in October.
  * A few fast movers are left below reorder level, with POs still pending.

random.seed(42) makes the output identical every time.
"""
import random
from datetime import date, timedelta
from collections import defaultdict

random.seed(42)
START = date(2025, 12, 1)
END = date(2026, 11, 28)          # last day of data ("today" for the data set)
PRICE_HIKE = date(2026, 7, 1)     # 3% price increase - shows why so_item stores unit_price

# ----------------------------------------------------------------- master data
categories = [
    (1, 'Cotton Socks', 'Everyday cotton socks for men and women'),
    (2, 'Woollen & Thermal Socks', 'Winter wear - woollen and thermal socks'),
    (3, 'Sports Socks', 'Cushioned, ankle and compression sports socks'),
    (4, 'Kids Socks', 'School and fancy socks for children'),
    (5, 'Sewing Thread', 'Cotton sewing thread for tailors'),
    (6, 'Embroidery Thread', 'Viscose, zari and silk embroidery threads'),
    (7, 'Polyester Thread', 'Spun polyester and overlock threads'),
]

D, B, C = 'dozen pairs', 'box of 10 spools', 'box of 4 cones'
# id, sku, name, category, unit, cost, sell, reorder_level, base_demand_weight
products = [
    (1, 'CS-ANK-WHT', 'Cotton Ankle Socks White', 1, D, 240, 300, 60, 3.0),
    (2, 'CS-ANK-BLK', 'Cotton Ankle Socks Black', 1, D, 240, 300, 60, 2.8),
    (3, 'CS-CRW-NVY', 'Cotton Crew Socks Navy', 1, D, 300, 380, 40, 1.8),
    (4, 'CS-FRM-BLK', 'Cotton Formal Socks Black', 1, D, 360, 460, 40, 2.0),
    (5, 'CS-FRM-GRY', 'Cotton Formal Socks Grey', 1, D, 360, 460, 30, 1.2),
    (6, 'CS-LDY-ASS', 'Ladies Cotton Socks Assorted', 1, D, 270, 340, 30, 1.4),
    (7, 'CS-TOE-RNB', 'Rainbow Toe Socks', 1, D, 420, 560, 10, 0.0),
    (8, 'WS-THM-BLK', 'Thermal Socks Black', 2, D, 540, 720, 40, 1.2),
    (9, 'WS-THM-GRY', 'Thermal Socks Grey', 2, D, 540, 720, 30, 1.0),
    (10, 'WS-WOL-MRN', 'Woollen Socks Maroon', 2, D, 600, 810, 30, 0.9),
    (11, 'WS-KNE-BRN', 'Woollen Knee-High Socks Brown', 2, D, 780, 1050, 20, 0.5),
    (12, 'WS-BAB-ASS', 'Baby Woollen Booties Assorted', 2, D, 480, 650, 20, 0.6),
    (13, 'SP-ANK-WHT', 'Sports Ankle Socks White', 3, D, 330, 430, 40, 1.6),
    (14, 'SP-CRW-BLK', 'Cushioned Sports Crew Socks Black', 3, D, 450, 590, 30, 1.1),
    (15, 'SP-CMP-BLU', 'Compression Running Socks Blue', 3, D, 900, 1150, 10, 0.0),
    (16, 'SP-ANK-NEO', 'Neon Ankle Socks', 3, D, 300, 400, 20, 1.0),
    (17, 'SP-FTB-WHT', 'Football Stockings White', 3, D, 480, 620, 20, 0.6),
    (18, 'KD-SCH-WHT', 'School Socks White', 4, D, 200, 260, 50, 1.5),
    (19, 'KD-SCH-NVY', 'School Socks Navy', 4, D, 200, 260, 50, 1.4),
    (20, 'KD-CRT-ASS', 'Kids Cartoon Socks Assorted', 4, D, 260, 350, 30, 1.0),
    (21, 'KD-GRP-PNK', 'Kids Anti-Skid Grip Socks', 4, D, 320, 430, 20, 0.6),
    (22, 'ST-COT-WHT', 'Cotton Sewing Thread White 40s', 5, B, 180, 230, 50, 2.4),
    (23, 'ST-COT-BLK', 'Cotton Sewing Thread Black 40s', 5, B, 180, 230, 50, 2.2),
    (24, 'ST-COT-ASS', 'Cotton Sewing Thread Assorted', 5, B, 200, 260, 40, 1.6),
    (25, 'ST-JNS-GLD', 'Jeans Thread Golden', 5, B, 260, 340, 20, 0.8),
    (26, 'ET-VIS-ASS', 'Viscose Embroidery Thread Assorted', 6, B, 320, 430, 30, 1.2),
    (27, 'ET-ZRI-GLD', 'Zari Thread Gold', 6, B, 520, 720, 20, 0.8),
    (28, 'ET-SLK-SLV', 'Silk Embroidery Thread Silver', 6, B, 650, 880, 10, 0.0),
    (29, 'PT-SPN-WHT', 'Spun Polyester Thread White', 7, B, 150, 195, 40, 1.8),
    (30, 'PT-SPN-BLK', 'Spun Polyester Thread Black', 7, B, 150, 195, 40, 1.6),
    (31, 'PT-OVL-ASS', 'Overlock Polyester Cones Assorted', 7, C, 380, 480, 20, 0.9),
]
P = {p[0]: p for p in products}
NEVER_SOLD = {7, 15, 28}
STOPS_AFTER_APRIL = {16}
LOW_AT_END = {1, 9, 22, 27, 13, 20}   # replenishment for these is "stuck" from late Oct

# id, name, gstin, city, state, phone, email, lead_time, late_prob, late_days(min,max)
suppliers = [
    (1, 'Tiruppur Knitwear Exports', '33AABCT4521K1Z8', 'Tiruppur', 'Tamil Nadu', '9842012345', 'sales@tiruppurknit.in', 5, 0.08, (1, 2)),
    (2, 'Ludhiana Woollen Mills', '03AACFL7788M1ZQ', 'Ludhiana', 'Punjab', '9815098765', 'orders@ludhianawoollen.in', 10, 0.80, (4, 14)),
    (3, 'Surat Synthetic Yarns', '24AADCS3390P1Z2', 'Surat', 'Gujarat', '9825011223', 'info@suratyarns.in', 8, 0.10, (1, 3)),
    (4, 'Kolkata Thread House', '19AAGFK1204R1ZB', 'Kolkata', 'West Bengal', '9830044556', 'kth@threadhouse.in', 9, 0.12, (1, 3)),
    (5, 'Erode Cotton Spinners', '33AAECE6612H1Z4', 'Erode', 'Tamil Nadu', '9843067788', 'sales@erodespinners.in', 6, 0.06, (1, 2)),
    (6, 'Ahmedabad Sportswear Co.', '24AAHCA9087L1Z6', 'Ahmedabad', 'Gujarat', '9824055667', 'b2b@amdsports.in', 7, 0.10, (1, 3)),
]
S = {s[0]: s for s in suppliers}

# product -> [(supplier, price_factor)] ; first one is the primary (preferred) supplier
def links_for(pid):
    cat = P[pid][3]
    if cat == 1:
        return [(1, 1.00), (5, 1.04)] if pid <= 3 else [(1, 1.00)]
    if cat == 2:
        return [(2, 1.00), (1, 1.06)] if pid in (8, 9) else [(2, 1.00)]
    if cat == 3:
        return [(6, 1.00), (1, 1.05)] if pid == 13 else [(6, 1.00)]
    if cat == 4:
        return [(1, 1.00), (5, 1.03)] if pid in (18, 19) else [(1, 1.00)]
    if cat == 5:
        return [(5, 1.00), (4, 1.05)] if pid <= 24 else [(5, 1.00)]
    if cat == 6:
        return [(4, 1.00), (3, 1.04)] if pid == 26 else [(4, 1.00)]
    return [(3, 1.00), (4, 1.05)] if pid == 29 else [(3, 1.00)]

product_supplier = []
for pid in P:
    for sid, f in links_for(pid):
        product_supplier.append((pid, sid, round(P[pid][5] * f, 2), S[sid][7]))
PRIMARY = {pid: links_for(pid)[0][0] for pid in P}

warehouses = [
    (1, 'Bengaluru Central WH', 'Bengaluru', 20000),
    (2, 'Hubballi North WH', 'Hubballi', 8000),
    (3, 'Mysuru South WH', 'Mysuru', 6000),
]
WH_SHARE = {1: 0.60, 2: 0.25, 3: 0.15}

# id, shop, owner, gstin, city, state, phone, credit, warehouse, weight, type, last_active
customers = [
    (1, 'Sri Lakshmi Textiles', 'Ramesh Shetty', '29AAKFS1234C1Z5', 'Bengaluru', 'Karnataka', '9845011111', 300000, 1, 3.0, 'general', None),
    (2, 'Ganesh Hosiery', 'Ganesh Rao', '29ABCPG5678D1Z9', 'Bengaluru', 'Karnataka', '9845022222', 250000, 1, 2.5, 'general', None),
    (3, 'Malleswaram Fashion Point', 'Kavitha N', '29AAMFM2345E1Z1', 'Bengaluru', 'Karnataka', '9845033333', 150000, 1, 1.2, 'general', None),
    (4, 'Jayanagar Family Store', 'Suresh Kumar', None, 'Bengaluru', 'Karnataka', '9845044444', 80000, 1, 0.9, 'kids', None),
    (5, 'Whitefield Garments Hub', 'Anil Reddy', '29AAWFG3456F1Z3', 'Bengaluru', 'Karnataka', '9845055555', 120000, 1, 1.0, 'sports', None),
    (6, 'Hosur Road Tailoring Supplies', 'Farooq Ahmed', '29ABHPF7890G1Z7', 'Bengaluru', 'Karnataka', '9845066666', 100000, 1, 1.4, 'thread', None),
    (7, 'Tumakuru Cloth Emporium', 'Manjunath G', '29AATFT4567H1Z2', 'Tumakuru', 'Karnataka', '9886077777', 90000, 1, 0.8, 'general', None),
    (8, 'Kolar Fancy Store', 'Lakshmamma', None, 'Kolar', 'Karnataka', '9886088888', 40000, 1, 0.7, 'general', date(2026, 7, 20)),
    (9, 'Hosur Textile Mart', 'Senthil Kumar', '33AAHFH5678J1Z6', 'Hosur', 'Tamil Nadu', '9443099999', 120000, 1, 1.0, 'general', None),
    (10, 'Hubballi Vastra Bhandar', 'Prakash Patil', '29AAHFV6789K1Z4', 'Hubballi', 'Karnataka', '9448010101', 250000, 2, 2.2, 'general', None),
    (11, 'Dharwad Sports Corner', 'Vinay Kulkarni', '29ABDPS8901L1Z8', 'Dharwad', 'Karnataka', '9448020202', 90000, 2, 0.9, 'sports', None),
    (12, 'Belagavi Hosiery House', 'Mahesh Desai', '29AABFB9012M1Z0', 'Belagavi', 'Karnataka', '9448030303', 130000, 2, 1.1, 'woollen', None),
    (13, 'Davanagere Silk & Thread', 'Basavaraj H', '29AADFD1123N1Z5', 'Davanagere', 'Karnataka', '9448040404', 110000, 2, 1.0, 'thread', None),
    (14, 'Gadag Tailor Needs', 'Iqbal Mulla', None, 'Gadag', 'Karnataka', '9448050505', 30000, 2, 0.6, 'thread', date(2026, 8, 25)),
    (15, 'Panaji Kids Wear', 'Maria Fernandes', '30AAPFK2234P1Z9', 'Panaji', 'Goa', '9822060606', 70000, 2, 0.7, 'kids', None),
    (16, 'Mysuru Silk Thread Centre', 'Nagaraj Urs', '29AAMFS3345Q1Z3', 'Mysuru', 'Karnataka', '9448070707', 200000, 3, 1.8, 'thread', None),
    (17, 'Mandya Garments', 'Shivakumar M', None, 'Mandya', 'Karnataka', '9448080808', 50000, 3, 0.7, 'general', None),
    (18, 'Hassan Hosiery', 'Deepa Gowda', '29AAHFH4456R1Z7', 'Hassan', 'Karnataka', '9448090909', 60000, 3, 0.8, 'general', None),
    (19, 'Mangaluru Tailors Point', 'Ronald DSouza', '29AAMFT5567S1Z1', 'Mangaluru', 'Karnataka', '9448101010', 90000, 3, 0.9, 'thread', None),
    (20, 'Madikeri Woollens', 'Poovamma K', '29AAMFW6678T1Z5', 'Madikeri', 'Karnataka', '9448111111', 70000, 3, 0.8, 'woollen', None),
]

# shop type -> category preference multipliers
TYPE_PREF = {
    'general': {1: 1.5, 2: 1.0, 3: 0.8, 4: 1.0, 5: 0.5, 6: 0.4, 7: 0.4},
    'kids':    {1: 0.8, 2: 0.6, 3: 0.4, 4: 3.0, 5: 0.2, 6: 0.1, 7: 0.1},
    'sports':  {1: 0.8, 2: 0.4, 3: 3.0, 4: 0.5, 5: 0.1, 6: 0.1, 7: 0.1},
    'thread':  {1: 0.1, 2: 0.1, 3: 0.05, 4: 0.05, 5: 3.0, 6: 2.0, 7: 2.0},
    'woollen': {1: 0.8, 2: 3.0, 3: 0.3, 4: 0.6, 5: 0.2, 6: 0.1, 7: 0.1},
}
# month -> number of sales orders (seasonal shape, total 250)
ORDERS_PER_MONTH = {(2025, 12): 30, (2026, 1): 28, (2026, 2): 18, (2026, 3): 17, (2026, 4): 16,
                    (2026, 5): 15, (2026, 6): 18, (2026, 7): 17, (2026, 8): 19, (2026, 9): 20,
                    (2026, 10): 28, (2026, 11): 24}

def season(cat, m):
    """Demand multiplier for a category in month m."""
    if cat == 2:   # woollen: big winter peak, almost nothing in summer
        return {12: 5.0, 1: 4.5, 2: 1.5, 11: 3.0, 10: 0.8}.get(m, 0.15)
    if cat == 4 and m in (5, 6):   # school reopening
        return 2.5
    if cat == 6 and m in (9, 10):  # festive embroidery (Navratri/Diwali)
        return 2.8 if m == 10 else 1.6
    return 1.0

# products often bought together -> drives the self-join "bought together" query
COMPANIONS = {4: (5, 0.6), 22: (23, 0.65), 18: (19, 0.7), 1: (2, 0.5), 8: (9, 0.55), 29: (30, 0.5)}

# ----------------------------------------------------------------- sales orders
def rand_date_in(y, m):
    first = date(y, m, 1)
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
    last = min(last, END)
    return first + timedelta(days=random.randint(0, (last - first).days))

orders = []   # (date, customer_id, warehouse_id, [(pid, qty)])
for (y, m), n in ORDERS_PER_MONTH.items():
    for _ in range(n):
        d = rand_date_in(y, m)
        active = [c for c in customers if c[11] is None or d <= c[11]]
        cust = random.choices(active, weights=[c[9] for c in active])[0]
        weights = []
        for p in products:
            w = p[8] * TYPE_PREF[cust[10]][p[3]] * season(p[3], m)
            if p[0] in STOPS_AFTER_APRIL and d > date(2026, 4, 30):
                w = 0
            weights.append(w)
        n_lines = random.choice([2, 2, 3, 3, 3, 4, 4, 5])
        chosen = {}
        while len(chosen) < n_lines:
            p = random.choices(products, weights=weights)[0]
            chosen[p[0]] = None
            if p[0] in COMPANIONS and random.random() < COMPANIONS[p[0]][1]:
                chosen[COMPANIONS[p[0]][0]] = None
        big = cust[9] >= 1.8
        lines = [(pid, random.randint(4, 14) if big else random.randint(2, 9)) for pid in chosen]
        orders.append((d, cust[0], cust[8], lines))
orders.sort(key=lambda o: o[0])

# ----------------------------------------------------------------- simulation
stock = defaultdict(int)          # (pid, wh) -> qty
movements = []                    # (datetime_str, pid, wh, type, qty, ref_type, ref_id)
pos = []                          # dicts
on_order = defaultdict(int)       # (pid, wh) -> qty ordered but not received

def threshold(pid, wh):
    return max(3, round(P[pid][7] * WH_SHARE[wh]))

# opening stock on 1-Dec-2025
for pid in P:
    for wh in (1, 2, 3):
        if pid in NEVER_SOLD:
            q = {1: 70, 2: 35, 3: 20}[wh]
        elif pid in STOPS_AFTER_APRIL:
            q = {1: 90, 2: 40, 3: 25}[wh]
        else:
            q = round(threshold(pid, wh) * 3.2)
        stock[(pid, wh)] = q
        movements.append((f'{START} 09:00:00', pid, wh, 'IN', q, 'OPENING', None))

so_rows, soi_rows = [], []
day = START
so_id = 0
order_idx = 0
review_days = {1: 14, 2: 28, 3: 28}
while day <= END:
    # (a) receive POs arriving today
    for po in pos:
        if po['status'] == 'PENDING' and po['arrive'] == day:
            po['status'] = 'RECEIVED'
            po['received_date'] = day
            for pid, q, _ in po['items']:
                stock[(pid, po['wh'])] += q
                on_order[(pid, po['wh'])] -= q
                movements.append((f'{day} 11:00:00', pid, po['wh'], 'IN', q, 'PO', po['id']))
    # (b) ship today's sales
    t = 0
    while order_idx < len(orders) and orders[order_idx][0] == day:
        d, cid, wh, lines = orders[order_idx]
        order_idx += 1
        shipped = []
        for pid, q in lines:
            q = min(q, stock[(pid, wh)])          # never sell more than we have
            if q > 0:
                shipped.append((pid, q))
        if not shipped:
            continue
        so_id += 1
        t += 1
        status = 'DELIVERED' if d < END - timedelta(days=5) else 'CONFIRMED'
        so_rows.append((so_id, cid, wh, d, status))
        for pid, q in shipped:
            price = P[pid][6] if d >= PRICE_HIKE else round(P[pid][6] / 1.03)
            soi_rows.append((so_id, pid, q, price))
            stock[(pid, wh)] -= q
            movements.append((f'{d} {10 + t % 8:02d}:{(t * 7) % 60:02d}:00', pid, wh, 'OUT', q, 'SO', so_id))
    # (c) periodic stock review -> raise purchase orders
    for wh, every in review_days.items():
        if (day - START).days % every != 0:
            continue
        need = defaultdict(list)   # supplier -> items
        for pid in P:
            if pid in NEVER_SOLD or pid in STOPS_AFTER_APRIL:
                continue
            if pid in LOW_AT_END and day >= date(2026, 8, 1):
                continue           # these get stuck so they end up low
            # woollen items: order ahead of winter
            th = threshold(pid, wh)
            if P[pid][3] == 2 and day.month in (10, 11, 12, 1):
                th *= 3
            if stock[(pid, wh)] + on_order[(pid, wh)] <= th:
                q = th * 3 - stock[(pid, wh)] - on_order[(pid, wh)]
                need[PRIMARY[pid]].append((pid, q, P[pid][5]))
        for sid, items in need.items():
            sup = S[sid]
            expected = day + timedelta(days=sup[7])
            late = random.random() < sup[8]
            arrive = expected + timedelta(days=random.randint(*sup[9])) if late else \
                expected - timedelta(days=random.choice([0, 0, 0, 1]))
            po = {'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': day,
                  'expected': expected, 'arrive': arrive, 'status': 'PENDING',
                  'received_date': None, 'items': items}
            pos.append(po)
            for pid, q, _ in items:
                on_order[(pid, wh)] += q
    day += timedelta(days=1)

# extra pending POs for the "stuck" low-stock items (ordered late Nov, not arrived yet)
for i, (pid, wh) in enumerate([(1, 1), (13, 1), (22, 1), (27, 3), (20, 1)]):
    sid = PRIMARY[pid]
    od = date(2026, 11, 20) + timedelta(days=i * 2)
    pos.append({'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': od,
                'expected': od + timedelta(days=S[sid][7]), 'arrive': None, 'status': 'PENDING',
                'received_date': None, 'items': [(pid, threshold(pid, wh) * 4, P[pid][5])]})

# two purchase orders that were cancelled (never arrive, no stock change)
for sid, wh, od in [(3, 2, date(2026, 3, 9)), (6, 1, date(2026, 8, 17))]:
    pos.append({'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': od,
                'expected': od + timedelta(days=S[sid][7]), 'arrive': None, 'status': 'CANCELLED',
                'received_date': None,
                'items': [(pid, 20, P[pid][5]) for pid, s2, _, _ in product_supplier if s2 == sid][:2]})

# renumber POs by order date so po_id grows with time
pos.sort(key=lambda p: (p['order_date'], p['id']))
old_to_new = {}
for new_id, po in enumerate(pos, start=1):
    old_to_new[po['id']] = new_id
    po['id'] = new_id
movements = [(m[0], m[1], m[2], m[3], m[4], m[5], old_to_new[m[6]] if m[5] == 'PO' else m[6])
             for m in movements]
movements.sort(key=lambda m: m[0])

# ----------------------------------------------------------------- write SQL
def q(v):
    if v is None:
        return 'NULL'
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"

def insert(table, cols, rows, chunk=50):
    out = []
    for i in range(0, len(rows), chunk):
        part = rows[i:i + chunk]
        vals = ',\n'.join('  (' + ', '.join(q(v) for v in r) + ')' for r in part)
        out.append(f'INSERT INTO {table} ({", ".join(cols)}) VALUES\n{vals};\n')
    return '\n'.join(out)

last_upd = {}
for m in movements:
    last_upd[(m[1], m[2])] = m[0]

sql = []
sql.append('''-- =====================================================================
--  StockSense - File 2 of 6 : 02_seed.sql  (DML - sample data)
--  GENERATED by tools/generate_seed.py (random.seed(42)) - do not hand-edit.
--  Period covered: 01-Dec-2025 to 28-Nov-2026 (12 months).
--  Loaded BEFORE triggers are created, so history is not double-counted.
-- =====================================================================
USE stocksense;
SET FOREIGN_KEY_CHECKS = 1;
''')
sql.append('-- Categories\n' + insert('category', ['category_id', 'name', 'description'], categories))
sql.append('-- Products (cost_price / selling_price in Rs.)\n' + insert(
    'product', ['product_id', 'sku', 'name', 'category_id', 'unit', 'cost_price', 'selling_price', 'reorder_level'],
    [p[:8] for p in products]))
sql.append('-- Suppliers (valid-format GSTINs)\n' + insert(
    'supplier', ['supplier_id', 'name', 'gstin', 'city', 'state', 'phone', 'email'], [s[:7] for s in suppliers]))
sql.append('-- Which supplier supplies which product (M:N junction)\n' + insert(
    'product_supplier', ['product_id', 'supplier_id', 'supply_price', 'lead_time_days'], product_supplier))
sql.append('-- Warehouses\n' + insert('warehouse', ['warehouse_id', 'name', 'city', 'capacity'], warehouses))
sql.append('-- Customers (retail shops; NULL gstin = unregistered small shop)\n' + insert(
    'customer', ['customer_id', 'shop_name', 'owner_name', 'gstin', 'city', 'state', 'phone', 'credit_limit'],
    [c[:8] for c in customers]))
sql.append('-- Current stock (= opening + all IN - all OUT in stock_movement)\n' + insert(
    'stock', ['product_id', 'warehouse_id', 'quantity', 'last_updated'],
    [(pid, wh, stock[(pid, wh)], last_upd[(pid, wh)]) for pid in P for wh in (1, 2, 3)]))
sql.append('-- Purchase orders\n' + insert(
    'purchase_order', ['po_id', 'supplier_id', 'warehouse_id', 'order_date', 'expected_date', 'received_date', 'status'],
    [(p['id'], p['sid'], p['wh'], p['order_date'], p['expected'], p['received_date'], p['status']) for p in pos]))
sql.append('-- Purchase order lines\n' + insert(
    'po_item', ['po_id', 'product_id', 'quantity', 'unit_cost'],
    [(p['id'], pid, qty, cost) for p in pos for pid, qty, cost in p['items']]))
sql.append('-- Sales orders\n' + insert('sales_order', ['so_id', 'customer_id', 'warehouse_id', 'order_date', 'status'], so_rows))
sql.append('-- Sales order lines (unit_price before 1-Jul-2026 is ~3% lower: price hike)\n' + insert(
    'so_item', ['so_id', 'product_id', 'quantity', 'unit_price'], soi_rows))
sql.append('-- Stock movement audit log\n' + insert(
    'stock_movement', ['product_id', 'warehouse_id', 'movement_type', 'quantity', 'ref_type', 'ref_id', 'moved_at'],
    [(m[1], m[2], m[3], m[4], m[5], m[6], m[0]) for m in movements], chunk=100))

import pathlib
out = pathlib.Path(__file__).resolve().parent.parent / 'sql' / '02_seed.sql'
out.write_text('\n'.join(sql), encoding='utf-8')

# --- quick summary for the developer
low = [pid for pid in P if sum(stock[(pid, w)] for w in (1, 2, 3)) <= P[pid][7]]
print(f'sales orders: {len(so_rows)}, lines: {len(soi_rows)}, POs: {len(pos)} '
      f'(pending {sum(p["status"] == "PENDING" for p in pos)}), movements: {len(movements)}')
print('low stock products:', low)
print('min stock:', min(stock.values()))
