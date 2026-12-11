"""
generate_seed.py - produces sql/02_seed.sql and its SQLite copy web/seed.txt

You do NOT need to run this; 02_seed.sql is already generated.
It exists so you can explain how the sample data was made.

How it works (a tiny day-by-day simulation of the business):
  1. Fixed master data: 10 categories, 63 products, 10 suppliers,
     4 warehouses, 45 customers.
  2. ~880 sales orders are spread over Dec-2024 .. Nov-2026 (24 months)
     with a seasonal pattern (winter peak, Diwali peak, school-reopening
     peak). The second year has about a third more orders than the first.
  3. Every day we (a) receive purchase orders that arrive that day,
     (b) ship that day's sales from stock, (c) on review days, raise a
     purchase order for anything running low.
  4. Every stock change is also written as a stock_movement row, so
     opening + IN - OUT always equals the final stock (audit-consistent).

Deliberate patterns ("conditions") for the analysis queries:
  * Ludhiana Woollen Mills (supplier 2) delivers late most of the time.
  * Surat Synthetic Yarns (3) got worse in 2026; Panipat Wool Traders (9)
    got better in 2026 (year-over-year supplier comparison).
  * Bengaluru Trims & Threads (10) is a new supplier: linked to products
    but no purchase order yet, and no e-mail on file (NULL).
  * Products 7, 15, 28 never sell. Product 61 is a new arrival (Oct-2026)
    with stock on the way but no sale yet.
  * Product 16 (neon socks) stops selling after Apr-2026; product 43
    (LED socks) was a one-winter fad (Nov-2025 .. Feb-2026).
  * Products 62 and 63 are discontinued (is_active = FALSE) but still
    hold some old stock.
  * Products 59, 60 (bamboo socks) were launched in Mar-2026.
  * Woollen/thermal socks and knitting wool spike in Nov-Jan; zari &
    embroidery in October; school socks in May-June; bamboo in summer.
  * Two price rises of 3% (1-Jul-2025 and 1-Jul-2026): so_item keeps the
    price at the time of sale.
  * The Mangaluru warehouse (4) opened on 1-Jun-2026 and stocks only the
    faster-moving products, so many products have no stock row there.
  * Shops are closed on Sunday (no Sunday orders), so Monday is busiest.
  * Some shops are from other states (IGST), some have no GSTIN (NULL),
    a few stopped ordering, a few joined in 2026, two never ordered.
  * A few fast movers are left below reorder level, with POs still pending;
    some pending POs are already past their expected date (overdue).

random.seed(42) makes the output identical every time.
"""
import random
import pathlib
from datetime import date, timedelta
from collections import defaultdict

random.seed(42)
START = date(2024, 12, 1)
END = date(2026, 11, 28)          # last day of data ("today" for the data set)
PRICE_HIKES = [date(2025, 7, 1), date(2026, 7, 1)]   # 3% each
WH4_OPEN = date(2026, 6, 1)

# ----------------------------------------------------------------- master data
categories = [
    (1, 'Cotton Socks', 'Everyday cotton socks for men and women'),
    (2, 'Woollen & Thermal Socks', 'Winter wear - woollen and thermal socks'),
    (3, 'Sports Socks', 'Cushioned, ankle and compression sports socks'),
    (4, 'Kids Socks', 'School and fancy socks for children'),
    (5, 'Sewing Thread', 'Cotton sewing thread for tailors'),
    (6, 'Embroidery Thread', 'Viscose, zari and silk embroidery threads'),
    (7, 'Polyester Thread', 'Spun polyester and overlock threads'),
    (8, 'Knitting Wool', 'Wool balls for hand knitting'),
    (9, 'Elastic & Tapes', 'Elastic, cord and niwar tape for tailors'),
    (10, 'Bamboo & Organic Socks', 'Eco-friendly bamboo and organic cotton socks'),
]

D, B, C = 'dozen pairs', 'box of 10 spools', 'box of 4 cones'
W, R = 'pack of 10 balls', 'box of 10 rolls'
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
    # ---- added in the bigger data set
    (32, 'CS-ANK-GRY', 'Cotton Ankle Socks Grey', 1, D, 240, 300, 40, 1.6),
    (33, 'CS-LON-WHT', 'Cotton Long Socks White', 1, D, 280, 360, 30, 1.2),
    (34, 'CS-LDY-PNK', 'Ladies Lace Socks Pink', 1, D, 290, 380, 20, 0.8),
    (35, 'CS-FRM-NVY', 'Cotton Formal Socks Navy', 1, D, 360, 460, 30, 1.3),
    (36, 'WS-THM-NVY', 'Thermal Socks Navy', 2, D, 540, 720, 30, 0.9),
    (37, 'WS-WOL-GRY', 'Woollen Socks Grey', 2, D, 600, 810, 20, 0.7),
    (38, 'SP-ANK-GRY', 'Sports Ankle Socks Grey', 3, D, 330, 430, 30, 1.2),
    (39, 'SP-NSH-WHT', 'No-Show Sports Socks White', 3, D, 280, 370, 30, 1.3),
    (40, 'SP-BAD-ASS', 'Badminton Socks Assorted', 3, D, 400, 520, 15, 0.5),
    (41, 'KD-SCH-GRY', 'School Socks Grey', 4, D, 200, 260, 40, 1.0),
    (42, 'KD-INF-ASS', 'Infant Socks Assorted', 4, D, 220, 300, 20, 0.8),
    (43, 'KD-LED-ASS', 'Kids LED Light-up Socks', 4, D, 450, 600, 10, 1.6),
    (44, 'ST-COT-RED', 'Cotton Sewing Thread Red 40s', 5, B, 180, 230, 30, 1.0),
    (45, 'ST-COT-NVY', 'Cotton Sewing Thread Navy 40s', 5, B, 180, 230, 30, 1.0),
    (46, 'ST-BTN-ASS', 'Button Hole Thread Assorted', 5, B, 220, 290, 20, 0.6),
    (47, 'ET-VIS-RED', 'Viscose Embroidery Thread Red', 6, B, 320, 430, 20, 0.8),
    (48, 'ET-MET-ASS', 'Metallic Embroidery Thread Assorted', 6, B, 450, 610, 15, 0.6),
    (49, 'ET-ZRI-SLV', 'Zari Thread Silver', 6, B, 520, 720, 15, 0.6),
    (50, 'PT-SPN-ASS', 'Spun Polyester Thread Assorted', 7, B, 160, 210, 30, 1.2),
    (51, 'PT-NYL-CLR', 'Nylon Transparent Thread', 7, B, 140, 190, 20, 0.7),
    (52, 'PT-OVL-WHT', 'Overlock Polyester Cones White', 7, C, 380, 480, 20, 0.8),
    (53, 'KW-ACR-ASS', 'Acrylic Knitting Wool Assorted', 8, W, 350, 460, 20, 1.0),
    (54, 'KW-MER-CRM', 'Merino Knitting Wool Cream', 8, W, 900, 1200, 10, 0.4),
    (55, 'KW-BAB-PST', 'Baby Soft Wool Pastel', 8, W, 420, 560, 15, 0.6),
    (56, 'EL-FLT-WHT', 'Flat Elastic 1 inch White', 9, R, 250, 320, 30, 1.2),
    (57, 'EL-RND-BLK', 'Round Cord Elastic Black', 9, R, 200, 260, 20, 0.8),
    (58, 'EL-NIW-BLK', 'Niwar Tape Black', 9, R, 300, 390, 15, 0.5),
    (59, 'BS-ANK-ASS', 'Bamboo Ankle Socks Assorted', 10, D, 380, 500, 20, 1.0),
    (60, 'BS-CRW-BLK', 'Bamboo Crew Socks Black', 10, D, 420, 560, 15, 0.7),
    (61, 'BS-ORG-WHT', 'Organic Cotton Socks White', 10, D, 400, 530, 15, 0.0),
    (62, 'CS-NYL-BLK', 'Nylon Socks Black (old line)', 1, D, 150, 200, 30, 1.4),
    (63, 'ST-SYN-ASS', 'Synthetic Sewing Thread Assorted (old line)', 5, B, 120, 160, 30, 1.0),
]
P = {p[0]: p for p in products}
NEVER_SOLD = {7, 15, 28}          # stocked at the start, never sold, never re-ordered
NEW_ARRIVAL = {61}                # ordered after launch, not sold yet
INACTIVE = {62, 63}               # discontinued -> is_active = FALSE
LAUNCH = {43: date(2025, 11, 1), 59: date(2026, 3, 1), 60: date(2026, 3, 1), 61: date(2026, 10, 15)}
STOP_SELLING = {16: date(2026, 4, 30), 43: date(2026, 2, 28),
                62: date(2025, 12, 31), 63: date(2026, 3, 31)}
LOW_AT_END = {1, 9, 22, 27, 13, 20}   # replenishment for these is "stuck" from Aug-2026

# id, name, gstin, city, state, phone, email, lead_time, late_prob (before 2026, from 2026), late_days(min,max)
suppliers = [
    (1, 'Tiruppur Knitwear Exports', '33AABCT4521K1Z8', 'Tiruppur', 'Tamil Nadu', '9842012345', 'sales@tiruppurknit.in', 5, (0.08, 0.08), (1, 2)),
    (2, 'Ludhiana Woollen Mills', '03AACFL7788M1ZQ', 'Ludhiana', 'Punjab', '9815098765', 'orders@ludhianawoollen.in', 10, (0.80, 0.80), (4, 14)),
    (3, 'Surat Synthetic Yarns', '24AADCS3390P1Z2', 'Surat', 'Gujarat', '9825011223', 'info@suratyarns.in', 8, (0.10, 0.45), (1, 5)),
    (4, 'Kolkata Thread House', '19AAGFK1204R1ZB', 'Kolkata', 'West Bengal', '9830044556', 'kth@threadhouse.in', 9, (0.12, 0.12), (1, 3)),
    (5, 'Erode Cotton Spinners', '33AAECE6612H1Z4', 'Erode', 'Tamil Nadu', '9843067788', 'sales@erodespinners.in', 6, (0.06, 0.06), (1, 2)),
    (6, 'Ahmedabad Sportswear Co.', '24AAHCA9087L1Z6', 'Ahmedabad', 'Gujarat', '9824055667', 'b2b@amdsports.in', 7, (0.10, 0.10), (1, 3)),
    (7, 'Bhiwandi Elastic Works', '27AABCB4411E1Z7', 'Bhiwandi', 'Maharashtra', '9820045678', 'sales@bhiwandielastic.in', 6, (0.15, 0.15), (1, 4)),
    (8, 'Coimbatore Bamboo Textiles', '33AADCC7720F1Z1', 'Coimbatore', 'Tamil Nadu', '9843078901', 'orders@cbebamboo.in', 5, (0.04, 0.04), (1, 1)),
    (9, 'Panipat Wool Traders', '06AAFFP5521G1ZK', 'Panipat', 'Haryana', '9896012345', 'info@panipatwool.in', 9, (0.45, 0.08), (3, 10)),
    (10, 'Bengaluru Trims & Threads', '29AAKFB8830H1Z2', 'Bengaluru', 'Karnataka', '9845098765', None, 3, (0.05, 0.05), (1, 1)),
]
S = {s[0]: s for s in suppliers}

def late_prob(sid, day):
    before, after = S[sid][8]
    return before if day < date(2026, 1, 1) else after

# product -> [(supplier, price_factor)] ; first one is the primary (preferred) supplier
def links_for(pid):
    cat = P[pid][3]
    if pid in (22, 44):
        return [(5, 1.00), (4, 1.05), (10, 1.09)] if pid == 22 else [(5, 1.00), (10, 1.09)]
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
    if cat == 7:
        return [(3, 1.00), (4, 1.05)] if pid == 29 else [(3, 1.00)]
    if cat == 8:
        return [(9, 1.00), (2, 1.07)] if pid == 53 else [(9, 1.00)]
    if cat == 9:
        return [(7, 1.00), (10, 1.08)] if pid == 56 else [(7, 1.00)]
    return [(8, 1.00), (1, 1.06)] if pid == 59 else [(8, 1.00)]

product_supplier = []
for pid in P:
    for sid, f in links_for(pid):
        product_supplier.append((pid, sid, round(P[pid][5] * f, 2), S[sid][7]))
PRIMARY = {pid: links_for(pid)[0][0] for pid in P}

warehouses = [
    (1, 'Bengaluru Central WH', 'Bengaluru', 20000),
    (2, 'Hubballi North WH', 'Hubballi', 8000),
    (3, 'Mysuru South WH', 'Mysuru', 6000),
    (4, 'Mangaluru Coastal WH', 'Mangaluru', 5000),
]
WH_SHARE = {1: 0.60, 2: 0.25, 3: 0.15, 4: 0.12}
WAREHOUSES = (1, 2, 3, 4)

# id, shop, owner, gstin, city, state, phone, credit, warehouse, weight, type, last_active, first_active
customers = [
    (1, 'Sri Lakshmi Textiles', 'Ramesh Shetty', '29AAKFS1234C1Z5', 'Bengaluru', 'Karnataka', '9845011111', 300000, 1, 3.0, 'general', None, None),
    (2, 'Ganesh Hosiery', 'Ganesh Rao', '29ABCPG5678D1Z9', 'Bengaluru', 'Karnataka', '9845022222', 250000, 1, 2.5, 'general', None, None),
    (3, 'Malleswaram Fashion Point', 'Kavitha N', '29AAMFM2345E1Z1', 'Bengaluru', 'Karnataka', '9845033333', 150000, 1, 1.2, 'general', None, None),
    (4, 'Jayanagar Family Store', 'Suresh Kumar', None, 'Bengaluru', 'Karnataka', '9845044444', 80000, 1, 0.9, 'kids', None, None),
    (5, 'Whitefield Garments Hub', 'Anil Reddy', '29AAWFG3456F1Z3', 'Bengaluru', 'Karnataka', '9845055555', 120000, 1, 1.0, 'sports', None, None),
    (6, 'Hosur Road Tailoring Supplies', 'Farooq Ahmed', '29ABHPF7890G1Z7', 'Bengaluru', 'Karnataka', '9845066666', 100000, 1, 1.4, 'thread', None, None),
    (7, 'Tumakuru Cloth Emporium', 'Manjunath G', '29AATFT4567H1Z2', 'Tumakuru', 'Karnataka', '9886077777', 90000, 1, 0.8, 'general', None, None),
    (8, 'Kolar Fancy Store', 'Lakshmamma', None, 'Kolar', 'Karnataka', '9886088888', 40000, 1, 0.7, 'general', date(2026, 7, 20), None),
    (9, 'Hosur Textile Mart', 'Senthil Kumar', '33AAHFH5678J1Z6', 'Hosur', 'Tamil Nadu', '9443099999', 120000, 1, 1.0, 'general', None, None),
    (10, 'Hubballi Vastra Bhandar', 'Prakash Patil', '29AAHFV6789K1Z4', 'Hubballi', 'Karnataka', '9448010101', 250000, 2, 2.2, 'general', None, None),
    (11, 'Dharwad Sports Corner', 'Vinay Kulkarni', '29ABDPS8901L1Z8', 'Dharwad', 'Karnataka', '9448020202', 90000, 2, 0.9, 'sports', None, None),
    (12, 'Belagavi Hosiery House', 'Mahesh Desai', '29AABFB9012M1Z0', 'Belagavi', 'Karnataka', '9448030303', 130000, 2, 1.1, 'woollen', None, None),
    (13, 'Davanagere Silk & Thread', 'Basavaraj H', '29AADFD1123N1Z5', 'Davanagere', 'Karnataka', '9448040404', 110000, 2, 1.0, 'thread', None, None),
    (14, 'Gadag Tailor Needs', 'Iqbal Mulla', None, 'Gadag', 'Karnataka', '9448050505', 30000, 2, 0.6, 'thread', date(2026, 8, 25), None),
    (15, 'Panaji Kids Wear', 'Maria Fernandes', '30AAPFK2234P1Z9', 'Panaji', 'Goa', '9822060606', 70000, 2, 0.7, 'kids', None, None),
    (16, 'Mysuru Silk Thread Centre', 'Nagaraj Urs', '29AAMFS3345Q1Z3', 'Mysuru', 'Karnataka', '9448070707', 200000, 3, 1.8, 'thread', None, None),
    (17, 'Mandya Garments', 'Shivakumar M', None, 'Mandya', 'Karnataka', '9448080808', 50000, 3, 0.7, 'general', None, None),
    (18, 'Hassan Hosiery', 'Deepa Gowda', '29AAHFH4456R1Z7', 'Hassan', 'Karnataka', '9448090909', 60000, 3, 0.8, 'general', None, None),
    (19, 'Mangaluru Tailors Point', 'Ronald DSouza', '29AAMFT5567S1Z1', 'Mangaluru', 'Karnataka', '9448101010', 90000, 3, 0.9, 'thread', None, None),
    (20, 'Madikeri Woollens', 'Poovamma K', '29AAMFW6678T1Z5', 'Madikeri', 'Karnataka', '9448111111', 70000, 3, 0.8, 'woollen', None, None),
    # ---- added in the bigger data set
    (21, 'Udupi Textile Centre', 'Prashanth Shenoy', '29AAUFT7781A1Z3', 'Udupi', 'Karnataka', '9448121212', 90000, 4, 1.4, 'general', None, WH4_OPEN),
    (22, 'Karwar Hosiery Mart', 'Sandeep Naik', None, 'Karwar', 'Karnataka', '9448131313', 40000, 4, 0.9, 'general', None, WH4_OPEN),
    (23, 'Kasaragod Tailoring Hub', 'Abdul Rasheed', '32AAKFT8892B1Z6', 'Kasaragod', 'Kerala', '9447141414', 80000, 4, 1.1, 'thread', None, WH4_OPEN),
    (24, 'Kundapura Kids Corner', 'Shreya Pai', None, 'Kundapura', 'Karnataka', '9448151515', 35000, 4, 0.8, 'kids', None, date(2026, 7, 1)),
    (25, 'Shivamogga Cloth House', 'Raghavendra Bhat', '29AASFC9903C1Z9', 'Shivamogga', 'Karnataka', '9448161616', 120000, 3, 1.1, 'general', None, None),
    (26, 'Chitradurga Fashions', 'Mohan Lal Jain', '29AACFF1014D1Z2', 'Chitradurga', 'Karnataka', '9448171717', 80000, 2, 0.8, 'general', None, None),
    (27, 'Ballari Sports House', 'Imran Khan', '29AABFS2125E1Z5', 'Ballari', 'Karnataka', '9448181818', 70000, 2, 0.8, 'sports', None, None),
    (28, 'Vijayapura Thread Mart', 'Siddappa Biradar', None, 'Vijayapura', 'Karnataka', '9448191919', 45000, 2, 0.7, 'thread', None, None),
    (29, 'Kalaburagi Garments', 'Syed Hussain', '29AAKFG3236F1Z8', 'Kalaburagi', 'Karnataka', '9448202020', 100000, 2, 1.0, 'general', None, None),
    (30, 'Raichur Hosiery', 'Venkatesh Reddy', '29AARFH4347G1Z1', 'Raichur', 'Karnataka', '9448212121', 60000, 2, 0.7, 'general', date(2025, 9, 30), None),
    (31, 'Margao Kids & Woollens', 'Anthony Dias', '30AAMFW5458H1Z4', 'Margao', 'Goa', '9822222222', 75000, 2, 0.8, 'kids', None, None),
    (32, 'Kolhapur Hosiery Traders', 'Sachin Jadhav', '27AAKFH6569J1Z7', 'Kolhapur', 'Maharashtra', '9822232323', 150000, 2, 1.3, 'general', None, None),
    (33, 'Anantapur Textiles', 'Narasimha Rao', '37AAAFT7670K1Z0', 'Anantapur', 'Andhra Pradesh', '9440242424', 90000, 1, 0.9, 'general', None, None),
    (34, 'Krishnagiri Tailors Supply', 'Murugan S', '33AAKFT8781L1Z3', 'Krishnagiri', 'Tamil Nadu', '9443252525', 70000, 1, 0.8, 'thread', None, None),
    (35, 'Electronic City Sports Hub', 'Rahul Menon', '29AAESH9892M1Z6', 'Bengaluru', 'Karnataka', '9845262626', 110000, 1, 1.0, 'sports', None, date(2025, 6, 1)),
    (36, 'Yelahanka Uniform Centre', 'Sunitha Rao', '29AAYFU1903N1Z9', 'Bengaluru', 'Karnataka', '9845272727', 140000, 1, 1.3, 'kids', None, None),
    (37, 'Chikkaballapur Stores', 'Narayanaswamy', None, 'Chikkaballapur', 'Karnataka', '9886282828', 30000, 1, 0.6, 'general', None, None),
    (38, 'Ramanagara Silk Threads', 'Zaheer Pasha', '29AARFS2014P1Z2', 'Ramanagara', 'Karnataka', '9886292929', 95000, 1, 1.0, 'thread', None, None),
    (39, 'Ooty Winter Wear', 'Joseph Mathew', '33AAOFW3125Q1Z5', 'Ooty', 'Tamil Nadu', '9443303030', 100000, 3, 1.0, 'woollen', None, None),
    (40, 'Chikkamagaluru Estates Store', 'Ravi Gowda', '29AACFE4236R1Z8', 'Chikkamagaluru', 'Karnataka', '9448313131', 60000, 3, 0.8, 'woollen', None, None),
    (41, 'Hunsur Fancy Centre', 'Fathima Banu', None, 'Hunsur', 'Karnataka', '9448323232', 25000, 3, 0.5, 'general', None, date(2026, 2, 1)),
    (42, 'Kochi Knit & Craft', 'Priya Varghese', '32AAKFK5347S1Z1', 'Kochi', 'Kerala', '9447333333', 120000, 3, 1.0, 'knit', None, None),
    (43, 'Jayanagar Knitting Circle', 'Lalitha Iyer', '29AAJFK6458T1Z4', 'Bengaluru', 'Karnataka', '9845343434', 50000, 1, 0.7, 'knit', None, date(2025, 10, 1)),
    (44, 'Belur Road Traders', 'Harish Kumar', '29AABFT7569U1Z7', 'Hassan', 'Karnataka', '9448353535', 60000, 3, 0.0, 'general', None, date(2026, 11, 10)),
    (45, 'Sakleshpur Hosiery', 'Kiran Shetty', None, 'Sakleshpur', 'Karnataka', '9448363636', 40000, 3, 0.0, 'general', None, date(2026, 11, 18)),
]

# shop type -> category preference multipliers
TYPE_PREF = {
    'general': {1: 1.5, 2: 1.0, 3: 0.8, 4: 1.0, 5: 0.5, 6: 0.4, 7: 0.4, 8: 0.3, 9: 0.8, 10: 0.6},
    'kids':    {1: 0.8, 2: 0.6, 3: 0.4, 4: 3.0, 5: 0.2, 6: 0.1, 7: 0.1, 8: 0.2, 9: 0.3, 10: 0.5},
    'sports':  {1: 0.8, 2: 0.4, 3: 3.0, 4: 0.5, 5: 0.1, 6: 0.1, 7: 0.1, 8: 0.05, 9: 0.2, 10: 0.8},
    'thread':  {1: 0.1, 2: 0.1, 3: 0.05, 4: 0.05, 5: 3.0, 6: 2.0, 7: 2.0, 8: 0.8, 9: 2.0, 10: 0.05},
    'woollen': {1: 0.8, 2: 3.0, 3: 0.3, 4: 0.6, 5: 0.2, 6: 0.1, 7: 0.1, 8: 2.0, 9: 0.3, 10: 0.3},
    'knit':    {1: 0.1, 2: 0.5, 3: 0.05, 4: 0.2, 5: 0.6, 6: 1.5, 7: 0.3, 8: 4.0, 9: 0.8, 10: 0.1},
}
# month -> number of sales orders (seasonal shape); year 2 has ~33% more orders
YEAR2 = {12: 60, 1: 56, 2: 36, 3: 34, 4: 32, 5: 30, 6: 36, 7: 34, 8: 38, 9: 40, 10: 56, 11: 48}
ORDERS_PER_MONTH = {}
for m, n in YEAR2.items():
    ORDERS_PER_MONTH[(2024 if m == 12 else 2025, m)] = round(n * 0.75)
for m, n in YEAR2.items():
    ORDERS_PER_MONTH[(2025 if m == 12 else 2026, m)] = n
ORDERS_PER_MONTH = dict(sorted(ORDERS_PER_MONTH.items()))

def season(cat, m):
    """Demand multiplier for a category in month m."""
    if cat == 2:   # woollen: big winter peak, almost nothing in summer
        return {12: 5.0, 1: 4.5, 2: 1.5, 11: 3.0, 10: 0.8}.get(m, 0.15)
    if cat == 8:   # knitting wool: knitted before and during winter
        return {10: 2.0, 11: 2.8, 12: 2.5, 1: 1.8}.get(m, 0.4)
    if cat == 4 and m in (5, 6):   # school reopening
        return 2.5
    if cat == 6 and m in (9, 10):  # festive embroidery (Navratri/Diwali)
        return 2.8 if m == 10 else 1.6
    if cat == 10 and m in (3, 4, 5, 6):   # bamboo socks sell in summer
        return 1.6
    return 1.0

def sells_on(pid, d):
    if pid in LAUNCH and d < LAUNCH[pid]:
        return False
    if pid in STOP_SELLING and d > STOP_SELLING[pid]:
        return False
    return True

# products often bought together -> drives the self-join "bought together" query
COMPANIONS = {4: (5, 0.6), 22: (23, 0.65), 18: (19, 0.7), 1: (2, 0.5), 8: (9, 0.55),
              29: (30, 0.5), 56: (57, 0.5), 53: (55, 0.4)}

def threshold(pid, wh):
    return max(3, round(P[pid][7] * WH_SHARE[wh]))

# the coastal warehouse stocks only the faster-moving products
WH4_RANGE = {pid for pid in P if P[pid][8] >= 1.0 and pid not in INACTIVE
             and pid not in STOP_SELLING and P[pid][3] != 2}

# ----------------------------------------------------------------- sales orders
def rand_date_in(y, m):
    first = date(y, m, 1)
    last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
    last = min(last, END)
    d = first + timedelta(days=random.randint(0, (last - first).days))
    if d.weekday() == 6:              # shops closed on Sunday -> moves to Monday
        d += timedelta(days=1)
        if d > END:
            d -= timedelta(days=2)
    return d

orders = []   # (date, customer_id, warehouse_id, [(pid, qty)])
for (y, m), n in ORDERS_PER_MONTH.items():
    for _ in range(n):
        d = rand_date_in(y, m)
        active = [c for c in customers
                  if (c[12] is None or d >= c[12]) and (c[11] is None or d <= c[11]) and c[9] > 0]
        cust = random.choices(active, weights=[c[9] for c in active])[0]
        weights = []
        for p in products:
            w = p[8] * TYPE_PREF[cust[10]][p[3]] * season(p[3], m)
            if not sells_on(p[0], d) or (cust[8] == 4 and p[0] not in WH4_RANGE):
                w = 0
            weights.append(w)
        n_lines = random.choice([2, 2, 3, 3, 3, 4, 4, 5])
        chosen = {}
        while len(chosen) < n_lines:
            p = random.choices(products, weights=weights)[0]
            chosen[p[0]] = None
            if p[0] in COMPANIONS and random.random() < COMPANIONS[p[0]][1]:
                comp = COMPANIONS[p[0]][0]
                if sells_on(comp, d):
                    chosen[comp] = None
        big = cust[9] >= 1.8
        bulk = big and m == 10 and random.random() < 0.25     # Diwali stocking-up
        lines = []
        for pid in chosen:
            qty = random.randint(4, 14) if big else random.randint(2, 9)
            lines.append((pid, qty * 3 if bulk else qty))
        orders.append((d, cust[0], cust[8], lines))
orders.sort(key=lambda o: o[0])

def price_on(pid, d):
    price = P[pid][6]
    for hike in PRICE_HIKES:
        if d < hike:
            price /= 1.03
    return round(price)

# ----------------------------------------------------------------- simulation
stock = defaultdict(int)          # (pid, wh) -> qty
movements = []                    # (datetime_str, pid, wh, type, qty, ref_type, ref_id)
pos = []                          # dicts
on_order = defaultdict(int)       # (pid, wh) -> qty ordered but not received

def opening(day, wh, pids):
    for pid in pids:
        if pid in NEVER_SOLD:
            q = {1: 70, 2: 35, 3: 20}[wh]
        else:
            q = round(threshold(pid, wh) * 3.2)
        if q > 0:
            stock[(pid, wh)] = q
            movements.append((f'{day} 09:00:00', pid, wh, 'IN', q, 'OPENING', None))

# opening stock on 1-Dec-2024 (products already on sale) and when the coastal WH opens
for wh in (1, 2, 3):
    opening(START, wh, [pid for pid in P if pid not in LAUNCH])

so_rows, soi_rows = [], []
day = START
so_id = 0
order_idx = 0
review_days = {1: 14, 2: 28, 3: 28, 4: 14}
while day <= END:
    if day == WH4_OPEN:
        opening(day, 4, sorted(WH4_RANGE))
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
            soi_rows.append((so_id, pid, q, price_on(pid, d)))
            stock[(pid, wh)] -= q
            movements.append((f'{d} {10 + t % 8:02d}:{(t * 7) % 60:02d}:00', pid, wh, 'OUT', q, 'SO', so_id))
    # (c) periodic stock review -> raise purchase orders
    for wh, every in review_days.items():
        if wh == 4 and day < WH4_OPEN:
            continue
        if (day - START).days % every != 0:
            continue
        need = defaultdict(list)   # supplier -> items
        for pid in P:
            if pid in NEVER_SOLD:
                continue
            if wh == 4 and pid not in WH4_RANGE:
                continue
            if pid in LAUNCH and day < LAUNCH[pid]:
                continue
            if pid in STOP_SELLING and day > STOP_SELLING[pid] - timedelta(days=60):
                continue           # winding down: no more re-orders
            if pid in LOW_AT_END and day >= date(2026, 8, 1):
                continue           # these get stuck so they end up low
            th = threshold(pid, wh)
            if P[pid][3] in (2, 8) and day.month in (10, 11, 12, 1):
                th *= 3            # winter items: order ahead of winter
            if stock[(pid, wh)] + on_order[(pid, wh)] <= th:
                q = th * 3 - stock[(pid, wh)] - on_order[(pid, wh)]
                need[PRIMARY[pid]].append((pid, q, P[pid][5]))
        for sid, items in need.items():
            sup = S[sid]
            expected = day + timedelta(days=sup[7])
            late = random.random() < late_prob(sid, day)
            arrive = expected + timedelta(days=random.randint(*sup[9])) if late else \
                expected - timedelta(days=random.choice([0, 0, 0, 1]))
            po = {'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': day,
                  'expected': expected, 'arrive': arrive, 'status': 'PENDING',
                  'received_date': None, 'items': items}
            pos.append(po)
            for pid, q, _ in items:
                on_order[(pid, wh)] += q
    day += timedelta(days=1)

# extra pending POs for the "stuck" low-stock items (ordered in Nov, not arrived yet)
# - the first ones are already past their expected date (overdue)
extra = [(1, 1, date(2026, 11, 10)), (13, 1, date(2026, 11, 14)), (22, 1, date(2026, 11, 20)),
         (27, 3, date(2026, 11, 22)), (20, 1, date(2026, 11, 24)), (9, 2, date(2026, 11, 2)),
         (10, 1, date(2026, 11, 5))]
for pid, wh, od in extra:
    sid = PRIMARY[pid]
    pos.append({'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': od,
                'expected': od + timedelta(days=S[sid][7]), 'arrive': None, 'status': 'PENDING',
                'received_date': None, 'items': [(pid, threshold(pid, wh) * 4, P[pid][5])]})

# purchase orders that were cancelled (never arrive, no stock change)
for sid, wh, od in [(3, 2, date(2025, 3, 10)), (6, 1, date(2025, 8, 18)), (9, 1, date(2025, 11, 5)),
                    (3, 2, date(2026, 3, 9)), (2, 3, date(2026, 2, 16)), (6, 1, date(2026, 8, 17))]:
    pos.append({'id': len(pos) + 1, 'sid': sid, 'wh': wh, 'order_date': od,
                'expected': od + timedelta(days=S[sid][7]), 'arrive': None, 'status': 'CANCELLED',
                'received_date': None,
                'items': [(pid, 20, P[pid][5]) for pid, s2, _, _ in product_supplier
                          if s2 == sid and pid not in INACTIVE][:2]})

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
    if isinstance(v, bool):
        return 'TRUE' if v else 'FALSE'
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
stock_keys = sorted(last_upd)     # a stock row exists only where stock ever moved

body = []
body.append('-- Categories\n' + insert('category', ['category_id', 'name', 'description'], categories))
body.append('-- Products (cost_price / selling_price in Rs.; is_active FALSE = discontinued)\n' + insert(
    'product', ['product_id', 'sku', 'name', 'category_id', 'unit', 'cost_price', 'selling_price',
                'reorder_level', 'is_active'],
    [p[:8] + (p[0] not in INACTIVE,) for p in products]))
body.append('-- Suppliers (valid-format GSTINs; NULL email = not on file)\n' + insert(
    'supplier', ['supplier_id', 'name', 'gstin', 'city', 'state', 'phone', 'email'], [s[:7] for s in suppliers]))
body.append('-- Which supplier supplies which product (M:N junction)\n' + insert(
    'product_supplier', ['product_id', 'supplier_id', 'supply_price', 'lead_time_days'], product_supplier))
body.append('-- Warehouses (Mangaluru opened on 1-Jun-2026)\n' + insert(
    'warehouse', ['warehouse_id', 'name', 'city', 'capacity'], warehouses))
body.append('-- Customers (retail shops; NULL gstin = unregistered small shop)\n' + insert(
    'customer', ['customer_id', 'shop_name', 'owner_name', 'gstin', 'city', 'state', 'phone', 'credit_limit'],
    [c[:8] for c in customers]))
body.append('-- Current stock (= opening + all IN - all OUT in stock_movement)\n' + insert(
    'stock', ['product_id', 'warehouse_id', 'quantity', 'last_updated'],
    [(pid, wh, stock[(pid, wh)], last_upd[(pid, wh)]) for pid, wh in stock_keys]))
body.append('-- Purchase orders\n' + insert(
    'purchase_order', ['po_id', 'supplier_id', 'warehouse_id', 'order_date', 'expected_date', 'received_date', 'status'],
    [(p['id'], p['sid'], p['wh'], p['order_date'], p['expected'], p['received_date'], p['status']) for p in pos]))
body.append('-- Purchase order lines\n' + insert(
    'po_item', ['po_id', 'product_id', 'quantity', 'unit_cost'],
    [(p['id'], pid, qty, cost) for p in pos for pid, qty, cost in p['items']]))
body.append('-- Sales orders\n' + insert('sales_order', ['so_id', 'customer_id', 'warehouse_id', 'order_date', 'status'], so_rows))
body.append('-- Sales order lines (prices rose 3% on 1-Jul-2025 and again on 1-Jul-2026)\n' + insert(
    'so_item', ['so_id', 'product_id', 'quantity', 'unit_price'], soi_rows))
body.append('-- Stock movement audit log\n' + insert(
    'stock_movement', ['product_id', 'warehouse_id', 'movement_type', 'quantity', 'ref_type', 'ref_id', 'moved_at'],
    [(m[1], m[2], m[3], m[4], m[5], m[6], m[0]) for m in movements], chunk=100))

def header(note):
    return f'''-- =====================================================================
--  StockSense - File 2 of 6 : 02_seed.sql  (DML - sample data)
--  {note}GENERATED by tools/generate_seed.py (random.seed(42)) - do not hand-edit.
--  Period covered: 01-Dec-2024 to 28-Nov-2026 (24 months).
--  Loaded BEFORE triggers are created, so history is not double-counted.
-- =====================================================================
'''

root = pathlib.Path(__file__).resolve().parent.parent
mysql_sql = header('') + 'USE stocksense;\nSET FOREIGN_KEY_CHECKS = 1;\n\n' + '\n'.join(body)
# SQLite has no USE / boolean keywords before 3.23 - sql.js is newer, but 1/0 is safest
lite_body = '\n'.join(body).replace(', TRUE)', ', 1)').replace(', FALSE)', ', 0)')
(root / 'sql' / '02_seed.sql').write_text(mysql_sql, encoding='utf-8', newline='\n')
(root / 'web' / 'seed.txt').write_text(header('(SQLite copy) ') + '\n' + lite_body, encoding='utf-8', newline='\n')

# --- quick summary for the developer
low = [pid for pid in P if pid not in INACTIVE
       and sum(stock[(pid, w)] for w in WAREHOUSES) <= P[pid][7]]
print(f'products: {len(products)}, customers: {len(customers)}, stock rows: {len(stock_keys)}')
print(f'sales orders: {len(so_rows)}, lines: {len(soi_rows)}, POs: {len(pos)} '
      f'(pending {sum(p["status"] == "PENDING" for p in pos)}, '
      f'cancelled {sum(p["status"] == "CANCELLED" for p in pos)}), movements: {len(movements)}')
print('low stock products:', low)
print('min stock:', min(stock.values()))
