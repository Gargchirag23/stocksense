"""Builds the micro project report: docs/report/StockSense_Micro_Project_Report.docx

It starts from the college's sample report (docs/report/report_template.docx), keeps its
cover page, certificate and layout, fills in the team details, and writes every chapter:
problem statement, design (ER, schema, normalization), implementation (DDL, DML, queries,
views, triggers, procedures, frontend/backend), output screenshots, conclusion, references.

    python tools/make_report.py            # query outputs from the seed data (SQLite copy, same rows as MySQL)
    python tools/make_report.py --mysql    # query outputs from your MySQL database (needs .env)

Team names, USNs and the guide come from docs/report/report_details.json.
docs/report/content_pages.json holds the page numbers for the CONTENT page; the
render step (tools/report_pages.ps1) refreshes it, then run this script once more.
"""
import json
import os
import re
import sqlite3
import struct
import sys
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REPORT = os.path.join(ROOT, "docs", "report")
TEMPLATE = os.path.join(REPORT, "report_template.docx")
OUTPUT = os.path.join(REPORT, "StockSense_Micro_Project_Report.docx")
DETAILS = os.path.join(REPORT, "report_details.json")
PAGES = os.path.join(REPORT, "content_pages.json")
USE_MYSQL = "--mysql" in sys.argv

TNR = "Times New Roman"
TEXT_W = 9360            # text width in twips (A4 minus the template's margins)
EMU_PER_INCH = 914400


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# =====================================================================
# WordprocessingML building blocks (formatting copied from the sample)
# =====================================================================
def run(text, b=False, i=False, sz=24, color=None, u=False, font=TNR, br_before=False):
    rpr = f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:eastAsia="{font}" w:cs="{font}"/>'
    rpr += "<w:b/>" if b else '<w:b w:val="0"/>'
    rpr += "<w:i/>" if i else '<w:i w:val="0"/>'
    if color:
        rpr += f'<w:color w:val="{color}"/>'
    rpr += f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
    rpr += '<w:u w:val="single"/>' if u else '<w:u w:val="none"/>'
    br = "<w:br/>" if br_before else ""
    return f'<w:r><w:rPr>{rpr}</w:rPr>{br}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'


def rich(text, sz=24, color=None, i=False):
    """Text with **bold** and `code` markup -> runs."""
    out = []
    for part in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not part:
            continue
        if part.startswith("**"):
            out.append(run(part[2:-2], b=True, sz=sz, color=color, i=i))
        elif part.startswith("`"):
            out.append(run(part[1:-1], sz=sz - 3, font="Consolas", color=color))
        else:
            out.append(run(part, sz=sz, color=color, i=i))
    return "".join(out)


def para(runs, jc="both", before=0, after=120, line=360, left=None, hanging=None, keep_next=False,
         page_break=False, outline=None, shade=None, tabs=None, keep_lines=False, border=False):
    ppr = ""
    if keep_next:
        ppr += "<w:keepNext/>"
    if keep_lines:
        ppr += "<w:keepLines/>"
    if page_break:
        ppr += "<w:pageBreakBefore/>"
    if border:
        ppr += ('<w:pBdr><w:top w:val="single" w:sz="4" w:space="4" w:color="BFBFBF"/>'
                '<w:left w:val="single" w:sz="4" w:space="4" w:color="BFBFBF"/>'
                '<w:bottom w:val="single" w:sz="4" w:space="4" w:color="BFBFBF"/>'
                '<w:right w:val="single" w:sz="4" w:space="4" w:color="BFBFBF"/></w:pBdr>')
    if shade:
        ppr += f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>'
    if tabs:
        ppr += "<w:tabs>" + "".join(f'<w:tab w:val="{v}" w:pos="{p}"/>' for v, p in tabs) + "</w:tabs>"
    ppr += f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
    if left is not None or hanging is not None:
        ppr += f'<w:ind w:left="{left or 0}"' + (f' w:hanging="{hanging}"' if hanging else "") + "/>"
    ppr += f'<w:jc w:val="{jc}"/>'
    if outline is not None:
        ppr += f'<w:outlineLvl w:val="{outline}"/>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs}</w:p>"


def chapter(title, first=False):
    """Centered, bold, underlined chapter title on a new page (as in the sample)."""
    r = run(title, b=True, sz=32, u=True, color="000000")
    return para(r, jc="center", after=240, line=480, page_break=not first, outline=0, keep_next=True)


def section(title):
    return para(run(title, b=True, sz=28), jc="left", before=240, after=120, keep_next=True, outline=1)


def subsection(title):
    return para(run(title, b=True, sz=24), jc="left", before=200, after=80, keep_next=True, outline=2)


def body(text, after=120, keep_next=False):
    return para(rich(text), after=after, keep_next=keep_next)


def bullet(text):
    return para(run("•", sz=24) + '<w:r><w:tab/></w:r>' + rich(text), left=432, hanging=360, after=60,
                tabs=[("left", 432)])


def label(name, text="", keep_next=True):
    """'Query 1: ...' style line: bold label, normal text."""
    return para(run(name + " ", b=True) + rich(text), jc="both", left=0, after=80, keep_next=keep_next)


def code(text):
    """SQL / Python listing: one shaded paragraph per line, Consolas 8 pt."""
    lines = text.rstrip("\n").split("\n")
    out = []
    for k, line_ in enumerate(lines):
        last = k == len(lines) - 1
        out.append(para(run(line_ if line_ else " ", sz=16, font="Consolas"), jc="left",
                        after=120 if last else 0, line=240, shade="F2F2F2", keep_next=not last))
    return "".join(out)


def caption(text):
    return para(run(text, b=True, sz=22), jc="center", before=60, after=240)


def note(text):
    return para(rich(text, sz=20, color="595959", i=True), jc="left", after=160)


def table(header, rows, widths=None, sz=18, font=TNR, align=None):
    """A bordered table with a grey header row. widths in twips (sum <= TEXT_W)."""
    n = len(header)
    if widths is None:
        if n >= 8:
            sz = min(sz, 15)
        # each column gets at least its header's width; the rest is shared by content length
        char_tw = sz * 6.2            # rough width of one character in twips at this size
        base = [len(str(h)) * char_tw * 1.08 + 160 for h in header]
        want = [min(max([len(fmt(r[c])) for r in rows] + [0]), 32) * char_tw + 160 for c in range(n)]
        extra = [max(w - b, 0) for w, b in zip(want, base)]
        spare = TEXT_W - sum(base)
        if spare > 0 and sum(extra):
            base = [b + e * min(1, spare / sum(extra)) for b, e in zip(base, extra)]
        scale = TEXT_W / sum(base) if sum(base) > TEXT_W else 1
        widths = [int(b * scale) for b in base]
    align = align or ["left"] * n
    border = ('<w:tblBorders>' + "".join(
        f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
        for s in ("top", "left", "bottom", "right", "insideH", "insideV")) + '</w:tblBorders>')
    xml = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/><w:jc w:val="center"/>{border}'
           f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="70" w:type="dxa"/>'
           f'<w:right w:w="70" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
           + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + "</w:tblGrid>"]

    def cell(text, w, head=False, jc="left"):
        shade = '<w:shd w:val="clear" w:color="auto" w:fill="D9D9D9"/>' if head else ""
        p = (f'<w:p><w:pPr><w:spacing w:before="20" w:after="20" w:line="240" w:lineRule="auto"/>'
             f'<w:jc w:val="{jc}"/></w:pPr>{run(text, b=head, sz=sz, font=font)}</w:p>')
        return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{shade}</w:tcPr>{p}</w:tc>'

    xml.append('<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>'
               + "".join(cell(h, w, True) for h, w in zip(header, widths)) + "</w:tr>")
    for r in rows:
        xml.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>'
                   + "".join(cell(fmt(v), w, False, a) for v, w, a in zip(r, widths, align)) + "</w:tr>")
    xml.append("</w:tbl>")
    # an empty paragraph after a table keeps the next block from touching it
    return "".join(xml) + para("", after=60, line=240)


def fmt(v):
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else f"{v:.2f}"
    return str(v)


class Images:
    """Adds PNGs to the package and returns inline drawing XML."""
    def __init__(self):
        self.files = []     # (zip path, bytes)
        self.rels = []      # (rid, target)
        self.n = 0

    def add(self, path, width_in, page_break=False):
        with open(path, "rb") as f:
            data = f.read()
        w_px, h_px = struct.unpack(">II", data[16:24])
        self.n += 1
        rid = f"rIdRpt{self.n}"
        name = f"rpt_{self.n}.png"
        self.files.append(("word/media/" + name, data))
        self.rels.append((rid, "media/" + name))
        cx = int(width_in * EMU_PER_INCH)
        cy = int(cx * h_px / w_px)
        pid = 1000 + self.n
        drawing = (
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{pid}" name="Picture {pid}"/>'
            f'<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:nvPicPr><pic:cNvPr id="{pid}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:ln w="6350"><a:solidFill><a:srgbClr val="BFBFBF"/></a:solidFill></a:ln></pic:spPr>'
            f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
        return para(drawing, jc="center", before=120, after=0, line=240, keep_next=True, page_break=page_break)


# =====================================================================
# Data: the same rows from MySQL (--mysql) or from the SQLite copy used online
# =====================================================================
class Data:
    def __init__(self):
        if USE_MYSQL:
            sys.path.insert(0, ROOT)
            import db   # the project's own connection code: reads the password from .env
            self.conn = db.get_connection()
            self.kind = "MySQL"
        else:
            self.conn = sqlite3.connect(":memory:")
            for f in ("schema", "seed", "logic"):
                self.conn.executescript(read(f"web/{f}.txt"))
            self.conn.create_function("fn_profit_margin", 1, self._margin)
            self.kind = "SQLite"

    def _margin(self, pid):
        r = self.conn.execute("SELECT ROUND((selling_price - cost_price) * 100.0 / selling_price, 2) "
                              "FROM product WHERE product_id = ?", (pid,)).fetchone()
        return r[0] if r else None

    def rows(self, sql, params=()):
        if USE_MYSQL:
            cur = self.conn.cursor(buffered=True)
            cur.execute(sql.replace("?", "%s"), params)
            out = cur.fetchall()
            cols = [d[0] for d in cur.description] if cur.description else []
            cur.close()
            return cols, [tuple(float(v) if type(v).__name__ == "Decimal" else v for v in r) for r in out]
        cur = self.conn.execute(sql, params)
        return [d[0] for d in cur.description] if cur.description else [], cur.fetchall()

    def execute(self, sql, params=()):
        """Runs a statement; returns the error text instead of raising (for the trigger demo)."""
        try:
            if USE_MYSQL:
                cur = self.conn.cursor()
                cur.execute(sql.replace("?", "%s"), params)
                cur.close()
            else:
                self.conn.execute(sql, params)
            return None
        except Exception as e:      # noqa: BLE001 - the message itself is what we show
            return str(e)

    def begin(self):
        if USE_MYSQL:
            self.conn.commit()          # end the read-only transaction the SELECTs opened
            self.conn.start_transaction()
        else:
            self.conn.execute("BEGIN")

    def rollback(self):
        self.conn.rollback()


def split_queries(text):
    """'-- Qnn. Title / -- Question: / -- Concept :' blocks -> dicts."""
    out = []
    parts = re.split(r"^-- (Q\d+)\.\s+(.*)$", text, flags=re.M)
    for k in range(1, len(parts), 3):
        qid, title, blk = parts[k], parts[k + 1].strip(), parts[k + 2]
        question = re.search(r"^-- Question:\s*(.*)$", blk, re.M)
        concept = re.search(r"^-- Concept\s*:\s*(.*)$", blk, re.M)
        sql_lines = []
        for line_ in blk.splitlines():
            if line_.startswith("-- ="):
                break
            if line_.startswith("-- Question") or line_.startswith("-- Concept"):
                continue
            sql_lines.append(line_)
        sql = "\n".join(sql_lines).strip()
        sql = sql[:sql.index(";") + 1] if ";" in sql else sql
        out.append({"id": qid, "title": title, "question": question.group(1).strip() if question else "",
                    "concept": concept.group(1).strip() if concept else "", "sql": sql})
    return out


def strip_banner(sql_text):
    """Drop the file's header comment block and USE/DELIMITER noise, keep the statements."""
    lines = sql_text.splitlines()
    keep, started = [], False
    for line_ in lines:
        if not started and (line_.startswith("--") or not line_.strip() or line_.startswith("USE ")):
            continue
        started = True
        keep.append(line_)
    return "\n".join(keep).strip()


def blocks(sql_text, starter):
    """Every statement starting with `starter` (e.g. 'CREATE TABLE'), up to its terminator."""
    out = []
    for m in re.finditer(rf"^{starter}.*?^\)\s*;|^{starter}.*?;\s*$", sql_text, re.M | re.S):
        out.append(m.group(0).strip())
    return out


# =====================================================================
# DESC table_name, as MySQL shows it, worked out from 01_schema.sql
# =====================================================================
TYPE_MAP = {"BOOLEAN": "tinyint(1)", "INT": "int", "DATE": "date", "DATETIME": "datetime"}


def describe_from_schema(schema):
    tables = {}
    indexed = set(re.findall(r"CREATE INDEX \w+\s+ON (\w+)\((\w+)", schema))
    for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", schema, re.S):
        name, inner = m.group(1), m.group(2)
        cols, pk, fk = [], set(), set()
        for line_ in inner.splitlines():
            line_ = line_.split("--")[0].strip().rstrip(",")
            if not line_:
                continue
            pkm = re.match(r"PRIMARY KEY \(([^)]+)\)", line_)
            if pkm:
                pk |= {c.strip() for c in pkm.group(1).split(",")}
                continue
            fkm = re.search(r"FOREIGN KEY \(([^)]+)\)", line_)
            if fkm:
                fk |= {c.strip() for c in fkm.group(1).split(",")}
                continue
            if line_.startswith(("CONSTRAINT", "CHECK", "REFERENCES", "ON ")):
                continue
            cm = re.match(r"(\w+)\s+([A-Z]+(?:\(\d+(?:,\d+)?\))?)\s*(.*)", line_)
            if not cm or not cm.group(2).isupper():
                continue
            col, typ, rest = cm.groups()
            base = typ.split("(")[0]
            mysql_type = TYPE_MAP.get(base, typ.lower())
            is_pk = "PRIMARY KEY" in rest
            if is_pk:
                pk.add(col)
            default = re.search(r"DEFAULT\s+('[^']*'|[\w.]+)", rest)
            dval = default.group(1).strip("'") if default else None
            if dval == "TRUE":
                dval = "1"
            extra = ""
            if "AUTO_INCREMENT" in rest:
                extra = "auto_increment"
            elif "ON UPDATE CURRENT_TIMESTAMP" in rest:
                extra = "DEFAULT_GENERATED on update CURRENT_TIMESTAMP"
            elif dval == "CURRENT_TIMESTAMP":
                extra = "DEFAULT_GENERATED"
            not_null = "NOT NULL" in rest or is_pk
            cols.append([col, mysql_type, "NO" if not_null else "YES", "UNI" if "UNIQUE" in rest else "",
                         dval, extra])
        for c in cols:
            if c[0] in pk:
                c[2], c[3] = "NO", "PRI"
            elif not c[3] and (c[0] in fk or (name, c[0]) in indexed):
                c[3] = "MUL"
        tables[name] = cols
    return tables


# =====================================================================
# Written content
# =====================================================================
INSIGHTS = {
    "Q01": "63 products in 10 categories. Margins range from 20% to 27.8%, so no item is sold near cost "
           "(the CHECK constraint selling_price >= cost_price guarantees that).",
    "Q02": "The latest orders came from Bengaluru, Kasaragod (Kerala) and Anantapur (Andhra Pradesh) shops, shipped from "
           "the Bengaluru and the new Mangaluru warehouse; one order often has several products, which is why sales are "
           "stored as order lines (so_item).",
    "Q03": "Four products have never been sold: three old slow items (Rainbow Toe Socks, Compression Running Socks Blue, "
           "Silk Embroidery Thread Silver) and Organic Cotton Socks White, a new arrival from October 2026.",
    "Q04": "Ludhiana Woollen Mills has 3 deliveries pending; the LEFT JOIN still lists five suppliers with 0 "
           "(including Bengaluru Trims & Threads, which has never received an order), which an INNER JOIN would hide.",
    "Q05": "White and Black Cotton Ankle Socks are bought together in 75 orders, and White and Black sewing thread in 68, "
           "so they can be sold as combo packs.",
    "Q06": "17 products have two or three suppliers, for example Thermal Socks Black from Ludhiana (cheaper) and "
           "Tiruppur (more reliable), so the business can switch supplier when one is late.",
    "Q07": "34 of the 45 shops buy woollen or thermal socks; these are the shops to contact before the winter season.",
    "Q08": "Ten shops have not ordered in the last 60 days, including two newly registered shops that have never "
           "ordered (Belur Road Traders and Sakleshpur Hosiery) - NOT IN also returns customers with no orders at all.",
    "Q09": "25 products are priced above their own category's average, for example Rainbow Toe Socks at "
           "₹560 against a ₹375 Cotton Socks average.",
    "Q10": "Eight of the ten suppliers were late at least once; Coimbatore Bamboo Textiles was always on time and "
           "Bengaluru Trims & Threads has no deliveries yet, so EXISTS is false for both.",
    "Q11": "Nine shops beat the overall average order value of ₹7,699; Sri Lakshmi Textiles leads with ₹12,799 per order.",
    "Q12": "Cotton Socks bring the most revenue (30.1% share) but have the lowest margin (18.8%); Embroidery Thread "
           "is smaller but the most profitable (24.8%).",
    "Q13": "Cotton Ankle Socks Black is the top earner (₹3.65 lakh); three winter items (Thermal Grey, Black and Navy) "
           "are in the top 7 even though they sell only in winter.",
    "Q14": "Five shops crossed ₹2 lakh in purchases; Sri Lakshmi Textiles leads with ₹9.60 lakh.",
    "Q15": "Bengaluru Central holds the most stock (2,730 units, ₹10.27 lakh). Mangaluru, opened in June 2026, keeps only "
           "29 of the 63 products (product_lines = 29).",
    "Q16": "Ludhiana Woollen Mills is on time only 13.6% of the time (worst delay 14 days), and it supplies the winter stock.",
    "Q17": "Six items worth ₹2.77 lakh at cost have not sold in 180 days: never-sold items, the neon socks that stopped "
           "selling in April and the LED socks fad that ended in February.",
    "Q18": "RANK() picks the best seller in every category, e.g. Cotton Ankle Socks Black in Cotton Socks and "
           "Bamboo Ankle Socks in the new Bamboo category.",
    "Q19": "Revenue builds to ₹67.37 lakh over 24 months: ₹29.44 lakh in year 1 and ₹37.93 lakh in year 2 (28.8% growth).",
    "Q20": "Revenue falls about 42% every February as winter ends, and jumps in October for the festive season (+109% in 2025, +36% in 2026).",
    "Q21": "19 active socks and wool products sell between ₹300 and ₹500 - the mid-price range most shops buy. "
           "The brackets around the OR are essential; without them every Knitting Wool item would be returned.",
    "Q22": "Five ankle socks are not white; the pattern '__-ANK-%' matches the SKU code, so it also finds the bamboo and "
           "sports ankle socks whose names differ.",
    "Q23": "Ten shops have no GSTIN and get small credit limits (₹25,000 to ₹80,000); 'gstin = NULL' would return nothing.",
    "Q24": "Eight orders came from shops in five other states in October 2026 - these are billed with IGST.",
    "Q25": "Six purchase orders are past their expected date; three are from Ludhiana Woollen Mills, up to 16 days late, "
           "just as winter demand peaks.",
    "Q26": "Two discontinued lines still hold 120 units worth ₹16,020; they should be cleared at a discount.",
    "Q27": "42 products are healthy, 5 are low and 1 is out of stock, but 13 overstocked products hold ₹10.05 lakh - more "
           "than half of all stock value.",
    "Q28": "Karnataka shops pay CGST + SGST; shops in Kerala, Andhra Pradesh and Goa pay IGST. The 5% tax is computed, "
           "not stored, like the order total.",
    "Q29": "Elastic & Tapes doubled (109% growth) and Embroidery Thread grew 61%; Bamboo socks have no year-1 sales, "
           "so NULLIF gives NULL instead of a divide-by-zero error.",
    "Q30": "3 Gold shops (over ₹3 lakh), 26 Silver, 14 Bronze and 2 shops with no orders yet: the LEFT JOIN keeps them, and their "
           "NULL total falls through every WHEN to ELSE.",
    "Q31": "22 alerts in one list: 6 low-stock items, 6 overdue purchase orders and 10 shops to call - three different "
           "queries stacked with UNION ALL.",
    "Q32": "Five shops started buying in year 2 (four of them served by the new Mangaluru warehouse) and one shop, Raichur "
           "Hosiery, was lost after year 1.",
    "Q33": "16 products cost more than the dearest cotton sock (₹560), mostly woollen socks and premium threads.",
    "Q34": "17 products have more than one supplier; for Thermal Socks the gap is ₹32.40 per dozen, worth checking "
           "against the cheaper supplier's late deliveries.",
    "Q35": "Monday is the busiest day (242 orders, about twice any other day) because shops are closed on Sunday and "
           "order first thing on Monday; there are no Sunday rows at all.",
    "Q36": "Cotton Ankle Socks Black is the best seller in three warehouses; Mysuru's top item is sewing thread, "
           "because many of its shops are tailors.",
    "Q37": "The 11 shops in the top quarter each bought over ₹1.6 lakh; NTILE(4) splits the 43 buying shops into four "
           "groups of nearly equal size.",
    "Q38": "Panipat Wool Traders improved from 44% to 100% on time, while Surat Synthetic Yarns fell from 80% to 67%; "
           "Ludhiana is still the worst.",
    "Q39": "The LED light-up socks sold for only four months (a fad); the bamboo socks launched in 2026 are still selling.",
}

PAGE_LIST = [  # (text, level) as on the sample's CONTENT page
    ("1. Problem Statement", 0), ("2. Design", 0), ("2.1 ER Diagram", 1), ("2.2 Schema Diagram", 1),
    ("2.3 Normalization", 1), ("3. Implementation", 0), ("3.1 Table Creation (DDL)", 1),
    ("3.2 Data Insertion (DML)", 1), ("3.3 SQL Queries and Data Analysis", 1), ("3.4 Frontend and Backend", 1),
    ("3.5 Data Analysis with Python", 1), ("4. Output", 0), ("5. Conclusion", 0), ("6. References", 0),
]


def python_function(source, name):
    """The full text of a top-level def (with its decorators) from a Python file."""
    lines = source.splitlines()
    start = next(k for k, l in enumerate(lines) if l.startswith(f"def {name}("))
    while start > 0 and lines[start - 1].startswith("@"):
        start -= 1
    end = next(k for k, l in enumerate(lines) if l.startswith(f"def {name}(")) + 1
    while end < len(lines) and not (lines[end] and not lines[end][0].isspace() and not lines[end].startswith(")")):
        end += 1
    return "\n".join(lines[start:end]).rstrip()


def build_body(data, img):
    x = []
    schema_sql = read("sql/01_schema.sql")
    seed_sql = read("sql/02_seed.sql")
    tables = ["category", "product", "supplier", "product_supplier", "warehouse", "stock", "customer",
              "purchase_order", "po_item", "sales_order", "so_item", "stock_movement"]
    counts = {t: data.rows(f"SELECT COUNT(*) FROM {t}")[1][0][0] for t in tables}

    # ------------------------------------------------------------- 1. PROBLEM STATEMENT
    x.append(chapter("PROBLEM STATEMENT", first=True))
    x.append(body("StockSense is a database for a small **wholesale business in Bengaluru that sells socks and threads**. "
                  "The business buys from 10 manufacturers (in Tiruppur, Ludhiana, Surat, Kolkata, Erode, Ahmedabad, "
                  "Bhiwandi, Coimbatore, Panipat and Bengaluru), keeps the goods in 4 warehouses (Bengaluru, Hubballi, "
                  "Mysuru and Mangaluru) and sells them to 45 retail shops in Karnataka and five neighbouring states."))
    x.append(body("Today such a business usually keeps everything in one large Excel sheet or a paper register. The same "
                  "shop and product details are typed again on every order, stock is counted by hand, nobody notices "
                  "when an item is about to run out, and questions like \"which supplier is always late?\" or \"which "
                  "items are not selling?\" cannot be answered without hours of manual work."))
    x.append(body("A **relational database** solves these problems. Each fact is stored once in its own table and linked "
                  "with keys, so there is no repeated data and no update anomaly. Constraints (PRIMARY KEY, FOREIGN KEY, "
                  "UNIQUE, CHECK) stop wrong data from being saved, transactions make sure an order is saved completely "
                  "or not at all, triggers keep the stock correct automatically, and SQL can answer business questions "
                  "in seconds."))
    x.append(subsection("Objectives"))
    for t in ["Store products, categories, suppliers, warehouses, customers, purchase orders, sales orders and stock "
              "in a normalized (BCNF) MySQL database with all integrity constraints.",
              "Keep the stock correct automatically: triggers reduce stock on every sale, add stock when a purchase "
              "order is received, block a sale when there is not enough stock, and log every movement.",
              "Analyse 24 months of data (December 2024 to November 2026) with 39 SQL queries and 6 views to find "
              "insights: best sellers, seasonal peaks, year-over-year growth, late suppliers, dead stock and top customers.",
              "Provide a web application (Python Flask) for daily work: product management, new sales, purchase "
              "orders, low-stock alerts and reports."]:
        x.append(bullet(t))
    x.append(subsection("Scope"))
    x.append(body("**Users:** the owner or manager (looks at the dashboard and reports), the sales staff (enter sales "
                  "orders) and the store or purchase staff (manage products, receive purchase orders and watch low "
                  "stock)."))
    x.append(body("**Main functions:** add, edit, search and delete products; place a sales order as one transaction; "
                  "receive a purchase order; see items below their reorder level with the cheapest supplier; run the "
                  "39 analysis queries with their SQL; and view a dashboard of revenue, stock value and trends."))
    x.append(body(f"**Data:** {counts['product']} products in {counts['category']} categories, {counts['supplier']} "
                  f"suppliers, {counts['warehouse']} warehouses, {counts['customer']} shops, {counts['sales_order']} "
                  f"sales orders ({counts['so_item']} order lines), {counts['purchase_order']} purchase orders and "
                  f"{counts['stock_movement']:,} stock movements."))

    # ------------------------------------------------------------- 2. DESIGN
    x.append(chapter("DESIGN"))
    x.append(section("2.1 ER Diagram"))
    x.append(body("The ER diagram (Fig 2.1, on the next page) is drawn in Chen notation. Rectangles are entities, diamonds are relationships "
                  "and ovals are attributes; key attributes are underlined, the dashed oval is a derived attribute and "
                  "a double line shows total participation. The cardinality (1, M, N) is written beside each line."))
    x.append(subsection("Entities"))
    x.append(table(["Entity", "Key attribute", "Other attributes"], [
        ["CATEGORY", "category_id", "name (unique), description"],
        ["PRODUCT", "product_id", "sku (unique), name, unit, cost_price, selling_price, reorder_level, is_active"],
        ["SUPPLIER", "supplier_id", "name, gstin (unique), city, state, phone, email"],
        ["WAREHOUSE", "warehouse_id", "name (unique), city, capacity"],
        ["CUSTOMER", "customer_id", "shop_name, owner_name, gstin, city, state, phone (unique), credit_limit"],
        ["PURCHASE_ORDER", "po_id", "order_date, expected_date, received_date, status"],
        ["SALES_ORDER", "so_id", "order_date, status, order_total (derived)"],
        ["STOCK_MOVEMENT", "movement_id", "movement_type, quantity, ref_type, ref_id, moved_at"],
    ], widths=[2100, 1700, 5560], sz=20))
    x.append(subsection("Relationships"))
    x.append(table(["Relationship", "Between", "Cardinality", "Participation"], [
        ["BELONGS_TO", "CATEGORY – PRODUCT", "1 : N", "Product total"],
        ["SUPPLIES", "SUPPLIER – PRODUCT", "M : N", "Partial (attributes: supply_price, lead_time_days)"],
        ["STORED_IN", "PRODUCT – WAREHOUSE", "M : N", "Partial (attributes: quantity, last_updated)"],
        ["ORDERED_FROM", "SUPPLIER – PURCHASE_ORDER", "1 : N", "Purchase order total"],
        ["DELIVERED_TO", "WAREHOUSE – PURCHASE_ORDER", "1 : N", "Purchase order total"],
        ["PO_LINE", "PURCHASE_ORDER – PRODUCT", "M : N", "Purchase order total (quantity, unit_cost)"],
        ["PLACES", "CUSTOMER – SALES_ORDER", "1 : N", "Sales order total"],
        ["SHIPS_FROM", "WAREHOUSE – SALES_ORDER", "1 : N", "Sales order total"],
        ["SO_LINE", "SALES_ORDER – PRODUCT", "M : N", "Sales order total (quantity, unit_price)"],
        ["LOGS", "STOCK (aggregation) – STOCK_MOVEMENT", "1 : N", "Movement total"],
    ], widths=[1950, 3250, 1250, 2910], sz=20))
    x.append(body("**STOCK** is shown as an aggregation: the relationship PRODUCT–STORED_IN–WAREHOUSE is treated as one "
                  "unit, and every STOCK_MOVEMENT is logged against it. `unit_price` is kept on the sales line because "
                  "the price at the time of sale must not change when the list price changes later."))
    x.append(img.add(os.path.join(ROOT, "docs/diagrams/er_diagram_portrait.png"), 6.1, page_break=True))
    x.append(caption("Fig 2.1: ER Diagram of StockSense"))

    x.append(section("2.2 Schema Diagram"))
    x.append(body("The ER diagram is mapped to relations with the standard ER-to-relational mapping rules:"))
    for t in ["**Strong entity** → a table; its key becomes the PRIMARY KEY.",
              "**1 : N relationship** → the key of the \"1\" side becomes a FOREIGN KEY in the \"N\" side "
              "(NOT NULL when participation is total), e.g. `product.category_id`.",
              "**M : N relationship** → a new table whose primary key is made of both foreign keys; the relationship "
              "attributes become its columns: `product_supplier`, `stock`, `po_item`, `so_item`.",
              "**Aggregation (LOGS)** → `stock_movement` gets a composite foreign key (product_id, warehouse_id) "
              "referring to `stock`.",
              "**Derived attribute** (order total) → not stored; it is calculated by the view `v_order_totals`."]:
        x.append(bullet(t))
    x.append(img.add(os.path.join(ROOT, "docs/diagrams/schema_diagram.png"), 6.4))
    x.append(caption("Fig 2.2: Schema Diagram (primary keys underlined, arrows from foreign key to primary key)"))

    x.append(section("2.3 Normalization"))
    x.append(body("Before StockSense, the owner kept one sales register with a row per order and the items and suppliers "
                  "listed inside a cell. We normalize it step by step."))
    x.append(subsection("Functional dependencies"))
    x.append(table(["FD", "Dependency", "Type in SALES_1NF"], [
        ["FD1", "order_no → order_date, shop_phone", "Partial (part of the key)"],
        ["FD2", "shop_phone → shop_name, shop_city", "Transitive"],
        ["FD3", "sku → product_name, category_name, cost_price", "Partial (part of the key)"],
        ["FD4", "category_name → category_desc", "Transitive"],
        ["FD5", "(order_no, sku) → qty, unit_price", "Full"],
        ["FD6", "supplier_gstin → supplier_name, supplier_city", "Partial in PRODUCT_SUPPLIER_1NF"],
        ["FD7", "(sku, supplier_gstin) → supply_price, lead_time_days", "Full"],
    ], widths=[800, 5260, 3300], sz=20))
    x.append(subsection("Step by step"))
    x.append(bullet("**UNF:** SALES_REGISTER(order_no, order_date, shop details, items{…}, suppliers{…}) has repeating "
                    "groups inside cells, so we cannot even count how many of one product were sold. It also has "
                    "insertion, update and deletion anomalies (a new shop cannot be added without an order; a shop's "
                    "phone is repeated on every order; deleting a shop's only order loses the shop)."))
    x.append(bullet("**1NF:** one row per order line, every cell atomic. SALES_1NF(**order_no, sku**, order_date, "
                    "shop_phone, shop_name, shop_city, product_name, category_name, category_desc, cost_price, qty, "
                    "unit_price) and PRODUCT_SUPPLIER_1NF(**sku, supplier_gstin**, supplier_name, supplier_city, "
                    "supply_price, lead_time_days)."))
    x.append(bullet("**2NF:** remove partial dependencies (FD1, FD3, FD6): ORDER(order_no, order_date, shop_phone, "
                    "shop_name, shop_city), ORDER_ITEM(order_no, sku, qty, unit_price), PRODUCT(sku, product_name, "
                    "category_name, category_desc, cost_price), SUPPLIER(gstin, name, city) and "
                    "PRODUCT_SUPPLIER(sku, gstin, supply_price, lead_time_days)."))
    x.append(bullet("**3NF:** remove transitive dependencies (FD2, FD4): shop details move to CUSTOMER and category "
                    "details move to CATEGORY. With surrogate keys this gives customer, sales_order, so_item, "
                    "category, product, supplier and product_supplier."))
    x.append(bullet("**BCNF:** in every table the only determinants are candidate keys (the primary key, or the UNIQUE "
                    "columns sku, gstin, phone and name), so all tables are in BCNF. warehouse, stock, purchase_order, "
                    "po_item and stock_movement are added in the same form."))
    x.append(img.add(os.path.join(ROOT, "docs/diagrams/normalization_portrait.png"), 6.1))
    x.append(caption("Fig 2.3: Functional dependencies and decomposition from UNF to BCNF"))

    # ------------------------------------------------------------- 3. IMPLEMENTATION
    x.append(chapter("IMPLEMENTATION"))
    x.append(section("3.1 Table Creation (DDL)"))
    x.append(body("The database is created by `sql/01_schema.sql` in MySQL 8. It has 12 tables with PRIMARY KEY, "
                  "FOREIGN KEY (with ON DELETE RESTRICT / CASCADE), NOT NULL, UNIQUE, DEFAULT and CHECK constraints, "
                  "plus 6 extra indexes for the columns we search and sort on."))
    for stmt in blocks(schema_sql, "CREATE TABLE"):
        x.append(code(stmt))
    x.append(subsection("Indexes"))
    x.append(code("\n".join(l for l in schema_sql.splitlines() if l.startswith("CREATE INDEX"))))

    x.append(section("3.2 Data Insertion (DML)"))
    x.append(body("The sample data is in `sql/02_seed.sql`. It was generated by `tools/generate_seed.py` with a fixed "
                  "random seed, so it is the same on every run, and it contains deliberate patterns for the analysis: "
                  "a winter peak, a festive peak, a late supplier, suppliers that improved or got worse, dead stock, "
                  "discontinued and newly launched products, a warehouse opened mid-year, shops from other states and "
                  "without a GSTIN, lost and new customers, overdue purchase orders and items below the reorder level. "
                  "The seed is loaded **before** the triggers are created, so the 24 months of history do not change "
                  "the stock a second time."))
    x.append(table(["Table", "Rows"], [[t, counts[t]] for t in tables], widths=[3000, 1500], sz=20,
                   align=["left", "right"]))
    for t in tables:
        x.append(subsection(t))
        m = re.search(rf"^INSERT INTO {t} \(.*?\) VALUES\n(.*?);", seed_sql, re.S | re.M)
        if m:
            header = m.group(0).split("\n")[0]
            values = [v for v in m.group(1).split("\n") if v.strip()][:3]
            x.append(code(header + "\n" + "\n".join(values).rstrip(",") + ",\n  ... ;"))
        cols, rows = data.rows(f"SELECT * FROM {t} LIMIT 3")
        x.append(label(f"SELECT * FROM {t};",
                       f"({counts[t]:,} rows in total; the first 3 are shown)"))
        x.append(table(cols, rows, sz=16))

    x.append(section("3.3 SQL Queries and Data Analysis"))
    x.append(body("`sql/06_queries.sql` holds 39 queries, each answering a business question. Together they cover "
                  "joins (inner, left, self, multi-table), nested and correlated subqueries, EXISTS and NOT EXISTS, "
                  "aggregate functions with GROUP BY and HAVING, CTEs, window functions (RANK, ROW_NUMBER, NTILE, "
                  "SUM OVER, LAG), and every kind of condition: BETWEEN, LIKE, IS NULL, IN, ALL, CASE, UNION and "
                  "date conditions. Each query is shown with its output and what it tells us."))
    mysql_qs = split_queries(read("sql/06_queries.sql"))
    lite_qs = {q["id"]: q for q in split_queries(read("web/queries.txt"))}
    for k, q in enumerate(mysql_qs, 1):
        run_sql = q["sql"] if USE_MYSQL else lite_qs[q["id"]]["sql"]
        cols, rows = data.rows(run_sql.rstrip(";"))
        x.append(subsection(f"Query {k}: {q['title']}"))
        x.append(label("Question:", q["question"]))
        x.append(label("Concept:", q["concept"]))
        x.append(label("SQL:"))
        x.append(code(q["sql"]))
        shown = rows[:5]
        x.append(label("Output:", f"({len(rows)} row{'s' if len(rows) != 1 else ''}"
                       + (f"; the first {len(shown)} are shown)" if len(rows) > len(shown) else ")")))
        x.append(table(cols, shown, sz=16))
        x.append(label("Insight:", INSIGHTS.get(q["id"], ""), keep_next=False))

    # views
    x.append(subsection("Views"))
    x.append(body("Six views are created by `sql/03_views.sql`. A view stores a query, not data, so the reports always "
                  "show current numbers, and the order total is calculated instead of being stored."))
    views_sql = read("sql/03_views.sql")
    for stmt in re.findall(r"^CREATE OR REPLACE VIEW .*?;\s*$", views_sql, re.M | re.S):
        x.append(code(stmt.strip()))
    for v, sql, title in [("v_low_stock", "SELECT * FROM v_low_stock", "Items to re-order now")]:
        cols, rows = data.rows(sql)
        x.append(label(f"{sql};", f"{title} ({len(rows)} rows)"))
        x.append(table(cols, rows[:12], sz=16))

    # triggers
    x.append(subsection("Triggers"))
    x.append(body("`sql/04_triggers.sql` creates four triggers. **trg_so_item_check_stock** (BEFORE INSERT on so_item) "
                  "raises an error with SIGNAL when the warehouse has too little stock; **trg_so_item_reduce_stock** "
                  "(AFTER INSERT) reduces the stock and writes an OUT row to stock_movement; "
                  "**trg_po_before_receive** stops a purchase order from being received twice; and "
                  "**trg_po_after_receive** adds the received quantities to stock and writes IN rows."))
    trig_sql = read("sql/04_triggers.sql")
    trig_body = trig_sql[trig_sql.index("DELIMITER $$"):] if "DELIMITER $$" in trig_sql else strip_banner(trig_sql)
    x.append(code(trig_body.strip()))
    x.append(subsection("Triggers in action"))
    x += trigger_demo(data)

    # procedures
    x.append(subsection("Stored procedures and function"))
    x.append(body("`sql/05_procedures.sql` has **place_sales_order** (saves an order and all its lines in one "
                  "transaction; on any error the EXIT HANDLER rolls everything back), **receive_purchase_order** and "
                  "the function **fn_profit_margin** (used in Query 1)."))
    proc_sql = read("sql/05_procedures.sql")
    proc_body = proc_sql[proc_sql.index("DELIMITER $$"):] if "DELIMITER $$" in proc_sql else strip_banner(proc_sql)
    x.append(code(proc_body.strip()))
    x.append(body("Calling it: `CALL place_sales_order(1, 1, '[{\"product_id\":1,\"qty\":5}]', @so); SELECT @so;` "
                  "The web application uses exactly this call for the New Sale page (Fig 4.4 and Fig 4.5)."))

    # ------------------------------------------------------------- 3.4 FRONTEND AND BACKEND
    x.append(section("3.4 Frontend and Backend"))
    x.append(table(["Layer", "Technology"], [
        ["Database", "MySQL 8.0 (tables, constraints, indexes, views, triggers, stored procedures, function)"],
        ["Backend", "Python 3 with Flask; mysql-connector-python with raw, parameterized SQL (no ORM)"],
        ["Frontend", "HTML with Jinja2 templates, Bootstrap 5.3 and Chart.js 4 (bundled, works offline)"],
        ["Analysis", "Python with pandas and matplotlib: tools/make_charts.py draws the charts in section 3.5"],
        ["Online version", "The same pages in one HTML file, running the same schema on SQLite (sql.js) in the browser"],
    ], widths=[2000, 7360], sz=20))
    x.append(body("**How the frontend talks to the database:** the browser sends a request to a Flask route in "
                  "`app.py`. The route calls a helper in `db.py`, which opens a connection with the settings from the "
                  "`.env` file and runs SQL with `%s` placeholders, so values are always escaped and SQL injection is "
                  "not possible. The rows come back as dictionaries and are rendered into a Jinja2 template. Database "
                  "errors (for example a CHECK or FOREIGN KEY failure, or the trigger's \"Insufficient stock\" "
                  "message) are caught and shown to the user as a clear message."))
    x.append(subsection("Modules"))
    for t in ["**Dashboard:** revenue, stock value, low-stock count and pending orders, with charts from the views.",
              "**Products:** add, edit, search and delete products (INSERT, UPDATE, DELETE, LIKE).",
              "**New Sale:** places an order through `CALL place_sales_order()`; the triggers check and reduce stock.",
              "**Purchase Orders:** lists orders and marks one received through `CALL receive_purchase_order()`.",
              "**Low Stock:** reads the view `v_low_stock` with the cheapest supplier for each item.",
              "**Reports:** runs any of the 39 queries or 5 views and shows the SQL behind it.",
              "**About:** team details, the ER diagram and a live count of tables, views, triggers and routines."]:
        x.append(bullet(t))
    db_src = read("db.py")
    app_src = read("app.py")
    x.append(subsection("Database connection (db.py)"))
    x.append(code(python_function(db_src, "get_connection") + "\n\n\n" + python_function(db_src, "query")
                  + "\n\n\n" + python_function(db_src, "call_procedure")))
    x.append(subsection("Inserting data: placing a sale (app.py)"))
    x.append(code(python_function(app_src, "sales_new")))

    # ------------------------------------------------------------- 3.5 DATA ANALYSIS WITH PYTHON
    x += charts_section(img)

    # ------------------------------------------------------------- 4. OUTPUT
    x.append(chapter("OUTPUT"))
    x.append(body("Screenshots of the working application with the sample data."))
    shots = [
        ("01_dashboard", "Dashboard (home page) with revenue, stock value and charts from the views"),
        ("02_products", "Products page: list with search; red figures are at or below the reorder level"),
        ("03_product_form", "Add product form; the fields follow the table's UNIQUE and CHECK constraints"),
        ("04_sale_blocked_by_trigger", "New sale blocked by the trigger: insufficient stock, the transaction is rolled back"),
        ("05_sale_placed", "New sale placed: the trigger reduced the stock and logged an OUT movement"),
        ("06_purchase_orders", "Purchase orders: marking an order received adds stock through the trigger"),
        ("07_low_stock", "Low stock page reading the view v_low_stock"),
        ("08_reports", "Reports page: Query 12 with its SQL and result"),
        ("11_about", "About page with a live count of database objects"),
    ]
    for k, (f, cap) in enumerate(shots, 1):
        x.append(img.add(os.path.join(REPORT, "screenshots", f + ".png"), 5.4))
        x.append(caption(f"Fig 4.{k}: {cap}"))

    # ------------------------------------------------------------- 5. CONCLUSION
    x.append(chapter("CONCLUSION"))
    x.append(body("StockSense shows the full path of a database project: a real problem, an ER design, mapping to 12 "
                  "relations, normalization to BCNF, implementation in MySQL with constraints, views, triggers and "
                  "stored procedures, 39 analysis queries, and a Flask web application that the staff of a small "
                  "wholesale business could use every day."))
    x.append(subsection("Key insights from the data"))
    for t in ["The business sold ₹67.37 lakh in 24 months and grew 28.8% from year 1 to year 2; December is the peak "
              "month and revenue drops by about 42% every February.",
              "Cotton Socks bring 30% of the revenue, but Embroidery Thread has the best margin (24.8%); Elastic & Tapes "
              "grew fastest (109%).",
              "Ludhiana Woollen Mills delivers on time only 13.6% of the time, and it supplies the winter stock; Panipat "
              "Wool Traders improved to 100% in year 2.",
              "₹2.77 lakh of stock has not sold in 180 days, and 13 overstocked products hold over half of all stock value.",
              "The top 3 shops give 30% of the sales, which is a concentration risk."]:
        x.append(bullet(t))
    x.append(subsection("Limitations"))
    for t in ["There is no login, so every user can do everything.",
              "Returns and payments are not handled, and GST is only calculated in a report (Query 28), not stored on invoices.",
              "The analysis runs on demand; there are no automatic alerts by SMS or e-mail."]:
        x.append(bullet(t))
    x.append(subsection("Future enhancements"))
    for t in ["User accounts with roles (owner, sales, store) using MySQL privileges.",
              "Automatic purchase orders when an item falls below its reorder level.",
              "Demand forecasting from the monthly sales, and a mobile layout for the warehouse staff."]:
        x.append(bullet(t))

    # ------------------------------------------------------------- 6. REFERENCES
    x.append(chapter("REFERENCES"))
    refs = ["Ramez Elmasri, Shamkant B. Navathe, “Fundamentals of Database Systems”, 7th Edition, Pearson.",
            "Raghu Ramakrishnan, Johannes Gehrke, “Database Management Systems”, 3rd Edition, McGraw Hill.",
            "MySQL 8.0 Reference Manual, Oracle Corporation. https://dev.mysql.com/doc/refman/8.0/en/",
            "Flask Documentation, Pallets Projects. https://flask.palletsprojects.com/",
            "Bootstrap 5 Documentation. https://getbootstrap.com/docs/5.3/",
            "Chart.js Documentation. https://www.chartjs.org/docs/",
            "pandas Documentation. https://pandas.pydata.org/docs/",
            "Matplotlib Documentation. https://matplotlib.org/stable/"]
    refs += [r for r in DET.get("extra_references", []) if r.strip()]
    for k, r in enumerate(refs, 1):
        x.append(para(run(f"[{k}]") + "<w:r><w:tab/></w:r>" + run(r), left=576, hanging=576,
                      tabs=[("left", 576)], after=120, jc="left"))
    return "".join(x)


def charts_section(img):
    """3.5: the business charts from tools/make_charts.py, each with its question, SQL and insight."""
    import subprocess
    cmd = [sys.executable, os.path.join(ROOT, "tools", "make_charts.py")] + (["--mysql"] if USE_MYSQL else [])
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL,
                   env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    with open(os.path.join(ROOT, "docs", "charts", "charts.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    x = [section("3.5 Data Analysis with Python")]
    x.append(body("The queries in 3.3 return tables. To see patterns at a glance, `tools/make_charts.py` runs eight more "
                  "queries and draws each result with **pandas** and **matplotlib**. The database does the joins and "
                  "the aggregation; pandas only does the last step (a running total, a pivot or a date calculation), "
                  "and matplotlib draws the figure. Run it with `python tools/make_charts.py` (add `--mysql` to read "
                  f"from MySQL). The figures below use the sample data up to {meta['as_of']}."))
    x.append(table(["Fig", "Business question", "DBMS concepts used"],
                   [[f"3.{k}", c["title"], c["concept"]] for k, c in enumerate(meta["charts"], 1)],
                   widths=[700, 4300, 4360], sz=18))
    for k, c in enumerate(meta["charts"], 1):
        x.append(subsection(f"Chart {k}: {c['title']}"))
        tall = c["id"] in ("02_stock_cover",)
        x.append(img.add(os.path.join(ROOT, "docs", "charts", c["id"] + ".png"), 4.6 if tall else 5.3))
        x.append(caption(f"Fig 3.{k}: {c['title']}"))
        x.append(label("Insight:", c["insight"], keep_next=False))
        x.append(label("SQL:"))
        x.append(code(c["sql"]))
    return x


def trigger_demo(data):
    """Runs the triggers inside a transaction that is rolled back, and reports what happened."""
    x = []
    data.begin()
    try:
        # 1. a sale with too little stock
        _, r = data.rows("SELECT p.product_id, p.name, s.quantity FROM stock s JOIN product p ON p.product_id = s.product_id "
                         "WHERE s.warehouse_id = 3 AND p.sku = 'ET-ZRI-GLD'")
        pid, pname, qty = r[0]
        data.execute("INSERT INTO sales_order (so_id, customer_id, warehouse_id, order_date, status) "
                     "VALUES (9001, 16, 3, '2026-11-28', 'CONFIRMED')")
        err = data.execute("INSERT INTO so_item (so_id, product_id, quantity, unit_price) VALUES (9001, ?, 25, 720)", (pid,))
        x.append(label("1. Selling more than the stock (BEFORE INSERT trigger):",
                       f"{pname} has {qty} in the Mysuru warehouse; we try to sell 25."))
        x.append(code(f"INSERT INTO so_item (so_id, product_id, quantity, unit_price)\nVALUES (9001, {pid}, 25, 720);\n\n"
                      f"Error: {err}"))
        # 2. a normal sale
        data.execute("UPDATE sales_order SET warehouse_id = 1 WHERE so_id = 9001")
        _, before = data.rows("SELECT quantity FROM stock WHERE product_id = 1 AND warehouse_id = 1")
        data.execute("INSERT INTO so_item (so_id, product_id, quantity, unit_price) VALUES (9001, 1, 2, 300)")
        _, after = data.rows("SELECT quantity FROM stock WHERE product_id = 1 AND warehouse_id = 1")
        x.append(label("2. A sale that fits (AFTER INSERT trigger):", ""))
        x.append(code("INSERT INTO so_item (so_id, product_id, quantity, unit_price) VALUES (9001, 1, 2, 300);"))
        cols, rows = data.rows("SELECT movement_id, product_id, warehouse_id, movement_type, quantity, ref_type, ref_id "
                               "FROM stock_movement ORDER BY movement_id DESC LIMIT 1")
        x.append(body(f"Stock of product 1 in warehouse 1 went from **{before[0][0]}** to **{after[0][0]}**, and the "
                      "trigger wrote this row to stock_movement:"))
        x.append(table(cols, rows, sz=16))
        # 3. receiving a purchase order
        _, po = data.rows("SELECT po_id, warehouse_id FROM purchase_order WHERE status = 'PENDING' ORDER BY po_id LIMIT 1")
        po_id, wh = po[0]
        _, items = data.rows("SELECT product_id, quantity FROM po_item WHERE po_id = ?", (po_id,))
        pid2, q2 = items[0]
        _, b2 = data.rows("SELECT quantity FROM stock WHERE product_id = ? AND warehouse_id = ?", (pid2, wh))
        data.execute("UPDATE purchase_order SET status = 'RECEIVED', received_date = '2026-11-28' WHERE po_id = ?", (po_id,))
        _, a2 = data.rows("SELECT quantity FROM stock WHERE product_id = ? AND warehouse_id = ?", (pid2, wh))
        err2 = data.execute("UPDATE purchase_order SET status = 'CANCELLED' WHERE po_id = ?", (po_id,))
        x.append(label("3. Receiving a purchase order (AFTER UPDATE trigger):", ""))
        x.append(code(f"UPDATE purchase_order SET status = 'RECEIVED', received_date = '2026-11-28'\nWHERE po_id = {po_id};"))
        x.append(body(f"Purchase order {po_id} brought {q2} units of product {pid2}: the stock in warehouse {wh} went "
                      f"from **{b2[0][0]}** to **{a2[0][0]}**. Changing a closed order afterwards is stopped by "
                      f"trg_po_before_receive:"))
        x.append(code(f"UPDATE purchase_order SET status = 'CANCELLED' WHERE po_id = {po_id};\n\nError: {err2}"))
    finally:
        data.rollback()     # the demo leaves the data unchanged
    x.append(note("These statements were run inside a transaction that was then rolled back, so the data is unchanged."))
    return x


# =====================================================================
# Front matter: cover, certificate, content page
# =====================================================================
def fill_front(doc):
    title = DET["project_title"]
    doc = doc.replace("“XYZ”", "“" + esc(title) + "”")
    members = [m for m in DET["members"] if m.get("name", "").strip()]
    shown = members or [{"name": f"Name {k}", "usn": "USN"} for k in range(1, 5)]

    # cover table: names in row 1, USNs in row 2
    tbl = re.search(r"<w:tbl>.*?Name 1.*?</w:tbl>", doc, re.S).group(0)
    new = tbl
    for k in range(4):
        m = shown[k] if k < len(shown) else {"name": "", "usn": ""}
        new = new.replace(f"<w:t>Name {k + 1}</w:t>", f"<w:t>{esc(m['name'])}</w:t>", 1)
        new = new.replace("<w:t>USN</w:t>", f"<w:t>{esc(m.get('usn') or 'USN')}§</w:t>", 1)
    new = new.replace("§</w:t>", "</w:t>")
    # widen columns in proportion to name length so long names stay on one line
    weights = [max(len((shown[k] if k < len(shown) else {}).get("name", "")), 10) for k in range(4)]
    total = sum(int(w) for w in re.findall(r'<w:gridCol w:w="(\d+)"/>', new))
    widths = [total * w // sum(weights) for w in weights]
    cols = iter(widths)
    new = re.sub(r'<w:gridCol w:w="\d+"/>', lambda _: f'<w:gridCol w:w="{next(cols)}"/>', new)
    cells = iter(widths * 10)
    new = re.sub(r'<w:tcW w:type="dxa" w:w="\d+"/>', lambda _: f'<w:tcW w:type="dxa" w:w="{next(cells)}"/>', new)
    doc = doc.replace(tbl, new)

    # guide
    g = DET["guide"]
    if g.get("name", "").strip():
        doc = doc.replace("<w:t>XYZ</w:t>", f"<w:t>{esc(g['name'])}</w:t>", 1)
    if g.get("designation", "").strip():
        doc = doc.replace("Designation , Department of CSE,",
                          f"{esc(g['designation'])}, Department of {esc(g.get('department') or 'CSE')},")

    # certificate: rebuild the run of names
    para_m = re.search(r"<w:p [^>]*>(?:(?!</w:p>).)*This is to certify.*?</w:p>", doc, re.S)
    cert = para_m.group(0)
    runs = re.findall(r"<w:r>.*?</w:r>", cert, re.S)
    first = next(k for k, r in enumerate(runs) if "Name 1 (USN)" in r)
    last = next(k for k, r in enumerate(runs) if "Name 4 (USN)" in r)
    bold_rpr = re.search(r"<w:rPr>.*?</w:rPr>", runs[first], re.S).group(0)
    plain_rpr = re.search(r"<w:rPr>.*?</w:rPr>", runs[first + 1], re.S).group(0)
    out = []
    for k, m in enumerate(shown):
        if k:
            sep = " and " if k == len(shown) - 1 else ", "
            out.append(f'<w:r>{plain_rpr}<w:t xml:space="preserve">{sep}</w:t></w:r>')
        out.append(f'<w:r>{bold_rpr}<w:t xml:space="preserve">{esc(m["name"])} ({esc(m.get("usn") or "USN")})</w:t></w:r>')
    new_cert = cert.replace("".join(runs[first:last + 1]), "".join(out))
    doc = doc.replace(cert, new_cert)

    c = DET["course"]
    doc = doc.replace("Database Management Systems (26CS3IPDBM)", f"{esc(c['name'])} ({esc(c['code'])})")
    doc = doc.replace("Third Semester", f"{esc(c['semester'])} Semester")
    doc = doc.replace("2026-27", esc(c["year"]))
    return doc


def content_page(sect_pr):
    pages = {}
    if os.path.exists(PAGES):
        with open(PAGES, encoding="utf-8") as f:
            pages = json.load(f)
    out = []
    for k, (text, level) in enumerate(PAGE_LIST):
        last = k == len(PAGE_LIST) - 1
        ppr = ('<w:tabs><w:tab w:val="right" w:pos="8640"/></w:tabs>'
               '<w:spacing w:before="0" w:after="120" w:line="360" w:lineRule="auto"/>'
               + (f'<w:ind w:left="{576 * level}"/>' if level else "")
               + (sect_pr if last else ""))
        out.append(f"<w:p><w:pPr>{ppr}</w:pPr>{run(text, sz=28)}<w:r><w:tab/></w:r>"
                   f"{run(str(pages.get(text, '')), sz=28)}</w:p>")
    return "".join(out)


FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:ftr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
          f'<w:r><w:rPr><w:rFonts w:ascii="{TNR}" w:hAnsi="{TNR}"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="begin"/></w:r>'
          f'<w:r><w:rPr><w:rFonts w:ascii="{TNR}" w:hAnsi="{TNR}"/><w:sz w:val="22"/></w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
          f'<w:r><w:rPr><w:rFonts w:ascii="{TNR}" w:hAnsi="{TNR}"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="separate"/></w:r>'
          f'<w:r><w:rPr><w:rFonts w:ascii="{TNR}" w:hAnsi="{TNR}"/><w:sz w:val="22"/></w:rPr><w:t>1</w:t></w:r>'
          f'<w:r><w:rPr><w:rFonts w:ascii="{TNR}" w:hAnsi="{TNR}"/><w:sz w:val="22"/></w:rPr><w:fldChar w:fldCharType="end"/></w:r>'
          '</w:p></w:ftr>')


def main():
    zin = zipfile.ZipFile(TEMPLATE)
    files = {n: zin.read(n) for n in zin.namelist()}
    doc = files["word/document.xml"].decode("utf-8")

    doc = fill_front(doc)

    # split: everything up to the CONTENT heading stays; the rest is rebuilt
    content_head = re.search(r"<w:p [^>]*>(?:(?!</w:p>).)*<w:t>CONTENT</w:t></w:r></w:p>", doc, re.S)
    # the sample's margins are 1.25" left and 0.52" right, which pushes the text towards the right
    # border; equal margins keep the same text width (TEXT_W) and centre it on the page
    doc = re.sub(r'w:right="747"( w:bottom="1080") w:left="1800"', r'w:right="1273"\1 w:left="1274"', doc)
    sect_pr = re.search(r"<w:sectPr .*?</w:sectPr>", doc, re.S).group(0)
    front = doc[:content_head.end()]
    tail = doc[doc.index("</w:body>"):]

    # section 1 (cover .. content) keeps the template's section properties; section 2 gets page numbers
    sect1 = sect_pr
    sect2 = re.sub(r'<w:footerReference [^>]*/>', '<w:footerReference w:type="default" r:id="rIdRptFooter"/>', sect_pr)
    sect2 = sect2.replace("<w:titlePg/>", "").replace("<w:cols ", '<w:pgNumType w:start="1"/><w:cols ')

    data = Data()
    img = Images()
    body_xml = build_body(data, img)
    new_doc = front + content_page(sect1) + body_xml + sect2 + tail
    # make sure the namespaces for pictures exist on the root element
    root_end = new_doc.index(">", new_doc.index("<w:document"))
    root = new_doc[:root_end]
    for prefix, uri in [("wp", "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"),
                        ("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")]:
        if f"xmlns:{prefix}=" not in root:
            root += f' xmlns:{prefix}="{uri}"'
    new_doc = root + new_doc[root_end:]
    files["word/document.xml"] = new_doc.encode("utf-8")

    rels = files["word/_rels/document.xml.rels"].decode("utf-8")
    extra = "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                    f'Target="{t}"/>' for rid, t in img.rels)
    extra += ('<Relationship Id="rIdRptFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
              'Target="footer_pages.xml"/>')
    files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>", extra + "</Relationships>").encode("utf-8")
    ct = files["[Content_Types].xml"].decode("utf-8")
    ct = ct.replace("</Types>", '<Override PartName="/word/footer_pages.xml" '
                    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>')
    files["[Content_Types].xml"] = ct.encode("utf-8")
    files["word/footer_pages.xml"] = FOOTER.encode("utf-8")
    for name, b in img.files:
        files[name] = b

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, b in files.items():
            if not name.endswith("/"):
                zout.writestr(name, b)
    print(f"wrote {os.path.relpath(OUTPUT, ROOT)}  (query outputs from {data.kind})")


with open(DETAILS, encoding="utf-8") as _f:
    DET = json.load(_f)

if __name__ == "__main__":
    main()
