// Builds docs/StockSense_Project_Report.docx from the project files.
// Run from the project root:  node tools/report/build_report.js   (needs: npm install docx)
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, ImageRun, PageBreak, Footer, PageNumber, LevelFormat,
  TableOfContents, PageOrientation,
} = require('docx');

const PROJ = path.resolve(__dirname, '..', '..');   // project root
const OUT = path.join(PROJ, 'docs', 'StockSense_Project_Report.docx');
const FONT = 'Times New Roman';
const MONO = 'Courier New';
const CONTENT_W = 9026; // A4 width 11906 - 2 x 1440 margins (DXA)

// ---------------------------------------------------------------- helpers
const P = (text, o = {}) => new Paragraph({
  alignment: o.align ?? AlignmentType.JUSTIFIED,
  spacing: { after: o.after ?? 120, line: 360 },
  children: (Array.isArray(text) ? text : [text]).map(t => typeof t === 'string' ? new TextRun(t) : t),
  ...(o.keepNext ? { keepNext: true } : {}),
});
const B = t => new TextRun({ text: t, bold: true });
const I = t => new TextRun({ text: t, italics: true });
const C = t => new TextRun({ text: t, font: MONO, size: 21 });
const H1 = (t, br = true) => new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: br, children: [new TextRun(t)] });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = t => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const bullet = (t, level = 0) => new Paragraph({
  numbering: { reference: 'bullets', level }, spacing: { after: 60, line: 340 },
  children: (Array.isArray(t) ? t : [t]).map(x => typeof x === 'string' ? new TextRun(x) : x),
});
const numbered = (t, ref = 'numbers') => new Paragraph({
  numbering: { reference: ref, level: 0 }, spacing: { after: 60, line: 340 },
  children: (Array.isArray(t) ? t : [t]).map(x => typeof x === 'string' ? new TextRun(x) : x),
});
const code = lines => lines.map((l, i) => new Paragraph({
  spacing: { after: 0, line: 260 },
  shading: { type: ShadingType.CLEAR, fill: 'F2F2F2', color: 'auto' },
  indent: { left: 200, right: 200 },
  keepLines: true, keepNext: i < lines.length - 1,
  children: [new TextRun({ text: l.length ? l : ' ', font: MONO, size: 18 })],
}));
const caption = t => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 60, after: 240 },
  children: [new TextRun({ text: t, italics: true, size: 20 })],
});
const border = { style: BorderStyle.SINGLE, size: 4, color: '808080' };
const borders = { top: border, bottom: border, left: border, right: border };
function table(headers, rows, widthsPct, o = {}) {
  const total = CONTENT_W;
  const widths = widthsPct.map(p => Math.round(total * p / 100));
  widths[widths.length - 1] = total - widths.slice(0, -1).reduce((a, b) => a + b, 0);
  const sz = o.size ?? 20;
  const cell = (t, w, head) => new TableCell({
    width: { size: w, type: WidthType.DXA }, borders,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    shading: head ? { type: ShadingType.CLEAR, fill: 'D9E2F3', color: 'auto' } : undefined,
    children: [new Paragraph({ spacing: { after: 0 }, children: [new TextRun({ text: String(t), bold: head, size: sz, font: o.mono && !head ? MONO : FONT })] })],
  });
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], true)) }),
      ...rows.map(r => new TableRow({ children: r.map((c, i) => cell(c, widths[i], false)) }))],
  });
}
const spacer = () => new Paragraph({ spacing: { after: 120 }, children: [] });
function figure(file, wPx, caption_) {
  const { w, h } = pngSize(path.join(PROJ, 'docs/screenshots', file));
  const hPx = Math.round(wPx * h / w);
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 0 },
    children: [new ImageRun({ type: 'png', data: fs.readFileSync(path.join(PROJ, 'docs/screenshots', file)),
      transformation: { width: wPx, height: hPx }, altText: { title: caption_, description: caption_, name: file } })] }),
  caption(caption_)];
}
function pngSize(f) { const b = fs.readFileSync(f); return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) }; }

// read the 20 queries from sql/06_queries.sql (same format the web app parses)
function loadQueries() {
  const lines = fs.readFileSync(path.join(PROJ, 'sql/06_queries.sql'), 'utf8').split('\n');
  const qs = []; let cur = null;
  for (const line of lines) {
    const m = line.match(/^-- (Q\d+)\.\s+(.*)$/);
    if (m) { cur = { id: m[1], title: m[2], question: '', concept: '', sql: [], done: false }; qs.push(cur); continue; }
    if (!cur || cur.done) continue;
    if (!cur.sql.length && line.startsWith('-- Question:')) cur.question = line.split(':').slice(1).join(':').trim();
    else if (!cur.sql.length && line.startsWith('-- Concept')) cur.concept = line.split(':').slice(1).join(':').trim();
    else if (line.trim()) { cur.sql.push(line.replace(/\s+$/, '')); if (line.trim().endsWith(';')) cur.done = true; }
  }
  return qs;
}
const sqlBlock = (file, startPat, endPat) => {
  const all = fs.readFileSync(path.join(PROJ, file), 'utf8').split('\n');
  const s = all.findIndex(l => l.includes(startPat));
  let e = all.findIndex((l, i) => i > s && l.includes(endPat));
  return all.slice(s, e + 1);
};

// ---------------------------------------------------------------- content
const kids = [];
const add = (...x) => x.flat().forEach(e => kids.push(e));

// ---- title page
add(
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 600, after: 120 }, children: [new TextRun({ text: 'VISVESVARAYA TECHNOLOGICAL UNIVERSITY', bold: true, size: 28 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 480 }, children: [new TextRun({ text: 'Belagavi, Karnataka', size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: 'A DBMS Micro Project Report on', size: 26, italics: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: 'StockSense', bold: true, size: 56 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [new TextRun({ text: 'Inventory & Supply Chain Analytics', bold: true, size: 32 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ text: 'Submitted by', size: 24 })] }),
  ...['[Member 1 Name]  –  [USN]', '[Member 2 Name]  –  [USN]', '[Member 3 Name]  –  [USN]', '[Member 4 Name]  –  [USN]'].map(t =>
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: t, bold: true, size: 24 })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 480, after: 60 }, children: [new TextRun({ text: 'Under the guidance of', size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [new TextRun({ text: '[Guide Name], [Designation], Lab Batch In-charge', bold: true, size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: 'Department of Computer Science and Engineering', bold: true, size: 26 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: 'B.M.S. College of Engineering, Bengaluru – 560019', bold: true, size: 26 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 60 }, children: [new TextRun({ text: '(Autonomous Institute, Affiliated to VTU)', size: 22 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: 'Academic Year 2025–26', size: 24 })] }),
);

// ---- certificate / declaration / acknowledgement
add(
  H1('Certificate'),
  P(['This is to certify that the DBMS micro project titled ', B('“StockSense – Inventory & Supply Chain Analytics”'), ' has been carried out by [Member 1], [Member 2], [Member 3] and [Member 4], students of the Department of Computer Science and Engineering, B.M.S. College of Engineering, Bengaluru, in partial fulfilment of the requirements of the Database Management Systems course during the academic year 2025–26. The project report has been approved as it satisfies the academic requirements in respect of the project work prescribed for the course.']),
  spacer(), spacer(),
  P([B('Signature of the Guide'), new TextRun('\t\t\t\t\t'), B('Signature of the HOD')], { align: AlignmentType.LEFT }),
  P('[Guide Name]\t\t\t\t\t\t[HOD Name]', { align: AlignmentType.LEFT }),
  H1('Declaration'),
  P('We, the undersigned students of the Department of Computer Science and Engineering, B.M.S. College of Engineering, hereby declare that the micro project “StockSense – Inventory & Supply Chain Analytics” is our own work, carried out under the guidance of [Guide Name], and has not been submitted elsewhere for any other course.'),
  spacer(),
  P('Place: Bengaluru\t\t\t\t\t\t[Member names and signatures]', { align: AlignmentType.LEFT }),
  P('Date: [dd-mm-yyyy]', { align: AlignmentType.LEFT }),
  H1('Acknowledgement'),
  P('We thank our guide, [Guide Name], for the support and feedback throughout this project. We thank the Head of the Department of Computer Science and Engineering and the Principal of B.M.S. College of Engineering for providing the facilities needed to complete this work. We also thank our classmates and families for their encouragement.'),
);

// ---- TOC
add(H1('Table of Contents'),
  P([I('(In Microsoft Word: right-click the table below and choose “Update Field” to fill in the page numbers.)')], { align: AlignmentType.LEFT }),
  new TableOfContents('Table of Contents', { hyperlink: true, headingStyleRange: '1-2' }));

// ---- abstract
add(H1('Abstract'),
  P('A small wholesale business in Bengaluru buys socks and threads from six manufacturers, stores them in three warehouses (Bengaluru, Hubballi and Mysuru) and sells them to twenty retail shops. All of this is tracked in a single spreadsheet, which causes stock-outs, unnoticed dead stock, no measure of supplier reliability, and the classic insert, update and delete anomalies.'),
  P('StockSense replaces the spreadsheet with a normalized MySQL 8 database of 12 tables in Boyce–Codd Normal Form, protected by primary and foreign keys, UNIQUE, NOT NULL, DEFAULT and 21 CHECK constraints. Business rules are enforced inside the database by 4 triggers, 2 stored procedures and 1 function, with transactions that roll back a whole sales order if any line cannot be fulfilled. A simple Flask web application with raw, parameterized SQL provides a dashboard, product CRUD, sales and purchase order screens, a low-stock list and a reports page that runs 20 analysis queries and shows their SQL.'),
  P('Twelve months of realistic sample data (250 sales orders, 88 purchase orders) were analysed with joins, subqueries, aggregation, views and window functions. The analysis found that December is the peak month (₹3,02,205), that one supplier delivers on time only 40% of the time, that ₹2,78,950 (27% of stock value) is dead stock, and that three shops account for 47% of revenue.'),
  P([B('Keywords: '), 'DBMS, MySQL, ER model, normalization, BCNF, SQL, triggers, stored procedures, transactions, Flask, inventory analytics.']),
);

// ---- Chapter 1
add(H1('Chapter 1: Introduction'),
  H2('1.1 Background'),
  P('Wholesale distributors of hosiery and threads are common in Karnataka. They buy in bulk from manufacturing clusters such as Tiruppur, Ludhiana and Surat and supply small retail shops and tailors. Margins are thin, demand is seasonal (woollens in winter, embroidery thread before festivals), and money tied up in unsold stock directly hurts cash flow. Good stock and order records are therefore essential.'),
  H2('1.2 Problem Statement'),
  P('The business keeps all its orders in one “sales register” spreadsheet. As a result:'),
  bullet('there is no single, reliable figure for current stock in each warehouse, so items run out or pile up;'),
  bullet('re-ordering is manual and is often late;'),
  bullet('supplier delays are never measured, so unreliable suppliers keep being used;'),
  bullet('slow-moving (dead) stock is not noticed;'),
  bullet('shop and product details are repeated in many rows, which causes insert, update and delete anomalies.'),
  H2('1.3 Objectives'),
  numbered('Design an ER model of the business and convert it into a normalized (3NF/BCNF) relational schema.', 'obj'),
  numbered('Enforce business rules in the database using constraints, triggers, stored procedures and transactions.', 'obj'),
  numbered('Build a simple web application for daily operations: products, sales orders and purchase orders.', 'obj'),
  numbered('Analyse the stored data with SQL (joins, subqueries, aggregation, views, window functions) to produce useful business insights.', 'obj'),
  H2('1.4 Scope and Limitations'),
  P('The project covers one business with three warehouses. It does not include user login, GST invoice generation, payments or stock transfers between warehouses; these are listed as future scope. The sample data is generated by a simulation script and represents one year of activity (1 December 2025 to 28 November 2026).'),
);

// ---- Chapter 2
add(H1('Chapter 2: Requirements and Tools'),
  H2('2.1 Functional Requirements'),
  table(['Page', 'Function'], [
    ['Dashboard', 'Show revenue, stock value, low-stock count and pending purchase orders; charts of monthly sales, category share and top 5 products'],
    ['Products', 'List and search products; add, edit and delete a product'],
    ['New Sale', 'Place a sales order for a shop from a warehouse; reject it if stock is insufficient'],
    ['Purchase Orders', 'List purchase orders by status; mark a pending order as received'],
    ['Low Stock', 'List products at or below their reorder level with a suggested quantity and supplier'],
    ['Reports', 'Run any of the 20 analysis queries and show the result and the SQL'],
  ], [22, 78]),
  spacer(),
  H2('2.2 Non-functional Requirements'),
  bullet('Data integrity must be enforced by the database itself, not only by the application.'),
  bullet('All SQL must be visible and parameterized (no ORM), to prevent SQL injection and to allow explanation in the viva.'),
  bullet('The application must run on a standard Windows laptop, and must work without internet access during the demonstration.'),
  H2('2.3 Hardware and Software'),
  table(['Component', 'Used'], [
    ['Database', 'MySQL Server 8.0 (InnoDB)'],
    ['Backend', 'Python 3.10+, Flask 3.0, mysql-connector-python 9.0, python-dotenv'],
    ['Frontend', 'HTML5, Jinja2 templates, Bootstrap 5.3, Chart.js 4.4 (bundled locally)'],
    ['Tools', 'MySQL Workbench / command-line client, VS Code, Git'],
    ['Hardware', 'Any laptop with 4 GB RAM or more'],
  ], [25, 75]),
);

// ---- Chapter 3: ER
add(H1('Chapter 3: ER Model'),
  H2('3.1 Entities'),
  table(['Entity', 'Type', 'Primary key', 'Description'], [
    ['CATEGORY', 'Strong', 'category_id', 'Product group, e.g. Cotton Socks'],
    ['PRODUCT', 'Strong', 'product_id', 'Item sold; sku is a candidate key'],
    ['SUPPLIER', 'Strong', 'supplier_id', 'Manufacturer; gstin is a candidate key'],
    ['WAREHOUSE', 'Strong', 'warehouse_id', 'Storage location'],
    ['CUSTOMER', 'Strong', 'customer_id', 'Retail shop'],
    ['PURCHASE_ORDER', 'Strong', 'po_id', 'Our order to a supplier'],
    ['SALES_ORDER', 'Strong', 'so_id', 'A shop’s order to us'],
    ['PO_ITEM', 'Weak', '(po_id, product_id)', 'Line of a purchase order'],
    ['SO_ITEM', 'Weak', '(so_id, product_id)', 'Line of a sales order'],
    ['PRODUCT_SUPPLIER', 'Associative', '(product_id, supplier_id)', 'Who supplies what, at what price'],
    ['STOCK', 'Associative', '(product_id, warehouse_id)', 'Quantity of a product in a warehouse'],
    ['STOCK_MOVEMENT', 'Strong', 'movement_id', 'Audit log of every stock IN / OUT'],
  ], [22, 14, 26, 38]),
  spacer(),
  H2('3.2 ER Diagram'),
  ...figure('00_er_diagram.png', 600, 'Figure 3.1: ER diagram of StockSense (crow’s-foot notation)'),
  H2('3.3 Relationships, Cardinality and Participation'),
  table(['Relationship', 'Cardinality', 'Participation'], [
    ['Category has Product', '1 : N', 'Product total; Category partial'],
    ['Product supplied by Supplier', 'M : N', 'Both partial'],
    ['Product stored in Warehouse', 'M : N', 'Both partial'],
    ['Supplier receives Purchase_Order', '1 : N', 'Purchase_Order total'],
    ['Warehouse receives Purchase_Order', '1 : N', 'Purchase_Order total'],
    ['Purchase_Order contains Product', 'M : N', 'Purchase_Order total (at least one line)'],
    ['Customer places Sales_Order', '1 : N', 'Sales_Order total; Customer partial'],
    ['Warehouse ships Sales_Order', '1 : N', 'Sales_Order total'],
    ['Sales_Order contains Product', 'M : N', 'Sales_Order total (at least one line)'],
    ['Stock logged in Stock_Movement', '1 : N', 'Stock_Movement total'],
  ], [45, 17, 38]),
  spacer(),
  H2('3.4 Mapping the ER Model to Tables'),
  table(['ER construct', 'Mapping rule', 'Result'], [
    ['Strong entity', 'One table; key attribute becomes the PRIMARY KEY', 'category, product, supplier, warehouse, customer, purchase_order, sales_order, stock_movement'],
    ['1 : N relationship', 'PK of the “1” side becomes a FOREIGN KEY in the “N” side', 'product.category_id, sales_order.customer_id, …'],
    ['Total participation', 'The foreign key is NOT NULL', 'product.category_id NOT NULL'],
    ['M : N relationship', 'New junction table; PK = both foreign keys; relationship attributes become columns', 'product_supplier, stock, po_item, so_item'],
    ['Weak entity', 'PK = owner’s key + partial key; ON DELETE CASCADE', 'so_item (so_id, product_id)'],
    ['Derived attribute', 'Not stored; computed in a view', 'Order total in v_order_totals'],
  ], [20, 45, 35]),
  spacer(),
  P(['For example, a product can be supplied by many suppliers and a supplier supplies many products. Putting supplier_id in the product table would need several values in one cell, which breaks 1NF. Instead the junction table ', C('product_supplier(product_id, supplier_id, supply_price, lead_time_days)'), ' stores one row per pair, and the relationship attributes (price and lead time) live there.']),
);

// ---- Chapter 4: Schema
add(H1('Chapter 4: Schema Design'),
  H2('4.1 Relational Schema'),
  ...[
    'category(category_id, name, description)',
    'product(product_id, sku, name, category_id→category, unit, cost_price, selling_price, reorder_level, is_active)',
    'supplier(supplier_id, name, gstin, city, state, phone, email)',
    'product_supplier(product_id→product, supplier_id→supplier, supply_price, lead_time_days)',
    'warehouse(warehouse_id, name, city, capacity)',
    'stock(product_id→product, warehouse_id→warehouse, quantity, last_updated)',
    'customer(customer_id, shop_name, owner_name, gstin, city, state, phone, credit_limit)',
    'purchase_order(po_id, supplier_id→supplier, warehouse_id→warehouse, order_date, expected_date, received_date, status)',
    'po_item(po_id→purchase_order, product_id→product, quantity, unit_cost)',
    'sales_order(so_id, customer_id→customer, warehouse_id→warehouse, order_date, status)',
    'so_item(so_id→sales_order, product_id→product, quantity, unit_price)',
    'stock_movement(movement_id, (product_id, warehouse_id)→stock, movement_type, quantity, ref_type, ref_id, moved_at)',
  ].map(t => bullet([C(t)])),
  H2('4.2 Constraints'),
  table(['Constraint', 'Examples in 01_schema.sql', 'Purpose'], [
    ['PRIMARY KEY', 'product_id; composite (product_id, warehouse_id) in stock', 'Unique identification of rows'],
    ['FOREIGN KEY … ON DELETE RESTRICT', 'so_item → product, sales_order → customer', 'Cannot delete data that has history'],
    ['FOREIGN KEY … ON DELETE CASCADE', 'so_item → sales_order, po_item → purchase_order', 'Order lines are deleted with their order'],
    ['NOT NULL', 'product.name, product.category_id', 'Mandatory values, total participation'],
    ['UNIQUE', 'product.sku, supplier.gstin, customer.phone', 'Candidate keys stay unique'],
    ['CHECK', 'selling_price >= cost_price; quantity >= 0; GSTIN REGEXP_LIKE; status IN (…)', '21 business rules in total'],
    ['DEFAULT', "status = 'PENDING'; quantity = 0; last_updated = CURRENT_TIMESTAMP", 'Sensible initial values'],
  ], [26, 44, 30]),
  spacer(),
  P('The GSTIN check uses the format of a real Indian GST number: two digits for the state code, a ten-character PAN, an entity number, the letter Z and a check character:'),
  ...code(["CONSTRAINT chk_supplier_gstin", "    CHECK (REGEXP_LIKE(gstin, '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$', 'c'))"]),
  spacer(),
  H2('4.3 Indexes'),
  P('InnoDB automatically indexes every primary key, unique column and foreign key. Six secondary indexes were added for columns that are often searched, filtered or sorted:'),
  table(['Index', 'Used by'], [
    ['idx_product_name ON product(name)', 'Product search box'],
    ['idx_customer_city ON customer(city)', 'Grouping and filtering by city'],
    ['idx_so_date ON sales_order(order_date)', 'Monthly reports and date ranges'],
    ['idx_so_cust_date ON sales_order(customer_id, order_date)', 'A customer’s order history (composite index)'],
    ['idx_po_status ON purchase_order(status)', 'Pending purchase order lookups'],
    ['idx_sm_product_time ON stock_movement(product_id, moved_at)', 'Movement history of a product'],
  ], [60, 40], { mono: true }),
);

// ---- Chapter 5: Normalization
add(H1('Chapter 5: Normalization'),
  H2('5.1 The Unnormalized Sales Register'),
  P('Before StockSense, the owner kept one sheet with columns: order_no, order_date, shop_name, shop_city, shop_phone, items (sku : product : category : qty : price, repeated) and supplier_details (repeated). Sample rows:'),
  table(['order_no', 'date', 'shop', 'items', 'suppliers'], [
    ['101', '03-12-2025', 'Sri Lakshmi Textiles, Bengaluru, 9845011111', 'CS-ANK-WHT … 10 × ₹291, WS-THM-BLK … 6 × ₹699', 'Tiruppur Knitwear, Ludhiana Woollen Mills'],
    ['102', '05-12-2025', 'Hubballi Vastra Bhandar, Hubballi, 9448010101', 'WS-THM-BLK … 8 × ₹699', 'Ludhiana Woollen Mills, Tiruppur Knitwear'],
    ['103', '05-12-2025', 'Sri Lakshmi Textiles, Bengaluru, 9845011111', 'ST-COT-WHT … 12 × ₹223', 'Erode Cotton Spinners, Kolkata Thread House'],
  ], [10, 13, 27, 28, 22], { size: 18 }),
  spacer(),
  H2('5.2 Anomalies'),
  table(['Anomaly', 'Example'], [
    ['Insertion', 'A new shop cannot be recorded until it places an order.'],
    ['Update', 'Sri Lakshmi Textiles’ phone number appears in 30+ rows; changing only some of them leaves conflicting values.'],
    ['Deletion', 'Deleting order 102, the only order of Hubballi Vastra Bhandar, also deletes the shop’s details.'],
  ], [20, 80]),
  spacer(),
  H2('5.3 Functional Dependencies'),
  ...code([
    'FD1  order_no              -> order_date, shop_phone',
    'FD2  shop_phone            -> shop_name, shop_city',
    'FD3  sku                   -> product_name, category_name, cost_price, list_price',
    'FD4  category_name         -> category_description',
    'FD5  (order_no, sku)       -> qty, unit_price',
    'FD6  supplier_gstin        -> supplier_name, supplier_city',
    'FD7  (sku, supplier_gstin) -> supply_price, lead_time_days',
  ]),
  spacer(),
  H2('5.4 First Normal Form'),
  P('Rule: every cell holds one atomic value. The items cell is split into one row per order line, so the key becomes (order_no, sku). The supplier list, a fact about the product and not the order, is moved to its own relation keyed by (sku, supplier_gstin).'),
  H2('5.5 Second Normal Form'),
  P('Rule: 1NF and no partial dependency on part of a composite key. With key (order_no, sku), the shop and date depend on order_no alone (FD1, FD2) and the product details depend on sku alone (FD3). In the supplier relation, supplier_name depends on supplier_gstin alone (FD6). Decomposition gives ORDER(order_no, …), PRODUCT(sku, …), ORDER_ITEM(order_no, sku, qty, unit_price), SUPPLIER(gstin, …) and PRODUCT_SUPPLIER(sku, gstin, supply_price, lead_time_days).'),
  H2('5.6 Third Normal Form'),
  P('Rule: 2NF and no transitive dependency. order_no → shop_phone → shop_name, shop_city is transitive, so shop details move to CUSTOMER and the order keeps only customer_id. sku → category_name → description is transitive, so CATEGORY becomes its own table. All three anomalies disappear: a shop can exist without orders, its phone is stored once, and deleting an order does not delete the shop.'),
  H2('5.7 BCNF Check'),
  P('Rule: for every non-trivial FD X → Y, X is a superkey. In every final table the only determinants are the primary key and the declared candidate keys (sku, gstin, phone, category name), so every table is in BCNF.'),
  H2('5.8 Result'),
  table(['After normalization', 'Table in 01_schema.sql'], [
    ['CATEGORY, PRODUCT, SUPPLIER, PRODUCT_SUPPLIER', 'category, product, supplier, product_supplier'],
    ['CUSTOMER, SALES_ORDER, SO_ITEM', 'customer, sales_order, so_item'],
    ['Added for operations', 'warehouse, stock, purchase_order, po_item, stock_movement'],
  ], [50, 50]),
  spacer(),
  P(['Two design points: the order total is ', B('not'), ' stored, because it is derived from the order lines (the view v_order_totals computes it); and so_item.unit_price ', B('is'), ' stored, because the price charged on the day of sale is a different fact from today’s list price. A 3% price rise on 1 July 2026 in the data shows why.']),
);

// ---- Chapter 6: Implementation
add(H1('Chapter 6: Implementation'),
  H2('6.1 Views'),
  table(['View', 'What it returns'], [
    ['v_current_stock', 'Total quantity and value of each product across warehouses (LEFT JOIN + GROUP BY)'],
    ['v_low_stock', 'Products at or below reorder level, the cheapest supplier and pending POs (view on a view + correlated subqueries)'],
    ['v_order_totals', 'Total of each sales order; replaces a stored derived column'],
    ['v_monthly_sales', 'Orders, units, revenue, cost and profit per month'],
    ['v_supplier_performance', 'On-time % and average delay per supplier (CASE inside SUM)'],
    ['v_product_sales', 'Lifetime units, revenue and profit per product'],
  ], [30, 70]),
  spacer(),
  H2('6.2 Triggers'),
  table(['Trigger', 'Event', 'Action'], [
    ['trg_so_item_check_stock', 'BEFORE INSERT on so_item', 'If the warehouse has less stock than requested, SIGNAL SQLSTATE \'45000\' with a clear message'],
    ['trg_so_item_reduce_stock', 'AFTER INSERT on so_item', 'Reduce stock and insert an OUT row in stock_movement'],
    ['trg_po_before_receive', 'BEFORE UPDATE on purchase_order', 'Block changes to closed POs; set received_date'],
    ['trg_po_after_receive', 'AFTER UPDATE on purchase_order', 'When PENDING → RECEIVED: add every PO line to stock (INSERT … ON DUPLICATE KEY UPDATE) and log IN movements'],
  ], [30, 25, 45]),
  spacer(),
  P('The stock check trigger:', { keepNext: true }),
  ...code(sqlBlock('sql/04_triggers.sql', 'CREATE TRIGGER trg_so_item_check_stock', 'END$$')),
  spacer(),
  H2('6.3 Stored Procedures, Function and Transactions'),
  P(['place_sales_order(customer, warehouse, items JSON, OUT so_id) inserts the order header and one so_item per item inside a transaction. If any statement fails (for example the stock trigger signals an error), the EXIT HANDLER rolls back the whole order and re-raises the error so the web application can display it. This demonstrates ', B('atomicity'), ': the order is saved completely or not at all.']),
  ...code(sqlBlock('sql/05_procedures.sql', 'CREATE PROCEDURE place_sales_order', 'END$$')),
  spacer(),
  P('receive_purchase_order(po_id) checks that the PO is pending and updates its status, which fires the receive triggers. The function fn_profit_margin(product_id) returns the gross margin percentage and is used inside a SELECT (query Q01).'),
  H2('6.4 Sample Data Generation'),
  P('The script tools/generate_seed.py produces sql/02_seed.sql with a fixed random seed, so the data is the same every time. It simulates the business day by day: purchase orders arrive, sales are shipped only from available stock, and the stock is reviewed periodically to raise new purchase orders. Every change is also written to stock_movement, so for every product and warehouse, opening stock + IN − OUT equals the current stock. Deliberate patterns were added for the analysis: one supplier that is usually late, products that never sell, winter and festive peaks, and items left below their reorder level. The seed is loaded before the triggers are created, so the history is not subtracted from stock twice.'),
  H2('6.5 Backend'),
  table(['URL', 'Main SQL used'], [
    ['/', 'SUM over so_item; SELECT from v_current_stock, v_low_stock, v_monthly_sales, v_product_sales'],
    ['/products', 'SELECT … LEFT JOIN stock … WHERE name LIKE %s; INSERT / UPDATE / DELETE product'],
    ['/sales/new', 'CALL place_sales_order(%s, %s, %s, @id); pivot of stock with CASE'],
    ['/purchase-orders', 'SELECT with JOIN + GROUP BY; CALL receive_purchase_order(%s)'],
    ['/low-stock', 'SELECT * FROM v_low_stock'],
    ['/reports', 'Runs the selected query from sql/06_queries.sql'],
  ], [22, 78]),
  spacer(),
  P(['All database access goes through db.py, which uses ', C('%s'), ' placeholders. Values are sent separately from the SQL text, which prevents SQL injection. MySQL errors are converted into friendly messages: 1644 (trigger SIGNAL), 1451 (foreign key), 1062 (duplicate) and 3819 (CHECK).']),
  H2('6.6 Frontend'),
  P('The pages use Jinja2 templates with Bootstrap 5 for layout and Chart.js for the three dashboard charts. Both libraries are saved in static/vendor so that the application works without internet access.'),
);

// ---- Chapter 7: Queries
const qs = loadQueries();
const groups = [['7.1 Joins', 1, 6], ['7.2 Subqueries', 7, 11], ['7.3 Aggregation', 12, 16], ['7.4 Advanced: CTE and Window Functions', 17, 20]];
add(H1('Chapter 7: SQL Queries'),
  P('The file sql/06_queries.sql contains 20 numbered queries, grouped by concept. Each starts with a comment stating the business question and the concept it demonstrates. The Reports page of the web application reads this same file, so every query can be run live.'),
  table(['No.', 'Title', 'Concept'], qs.map(q => [q.id, q.title, q.concept]), [8, 47, 45], { size: 18 }),
);
for (const [title, a, b] of groups) {
  add(H2(title));
  for (const q of qs.slice(a - 1, b)) {
    add(H3(`${q.id}. ${q.title}`),
      P([B('Question: '), q.question], { keepNext: true, after: 40 }),
      P([B('Concept: '), q.concept], { keepNext: true, after: 80 }),
      ...code(q.sql), spacer());
  }
}

// ---- Chapter 8: Insights
add(H1('Chapter 8: Data Analysis and Insights'),
  P('The queries were run on the sample data (1 December 2025 to 28 November 2026: 250 sales orders, 813 order lines, 88 purchase orders). Each insight cites the query that produced it.'),
  H2('8.1 Overall Performance'),
  P('Total revenue was ₹21,83,002 with a gross profit of ₹4,77,102 (21.9%). The average order value was ₹8,732. (Q19, v_monthly_sales, v_order_totals)'),
  H2('8.2 Seasonality'),
  table(['Month', 'Revenue (₹)', 'Change'], [
    ['Dec 2025', '3,02,205', '–'], ['Jan 2026', '2,81,125', '−7.0%'], ['Feb 2026', '1,56,627', '−44.3%'], ['Mar 2026', '1,49,359', '−4.6%'],
    ['Apr 2026', '1,36,832', '−8.4%'], ['May 2026', '1,33,239', '−2.6%'], ['Jun 2026', '1,17,860', '−11.5%'], ['Jul 2026', '1,64,105', '+39.2%'],
    ['Aug 2026', '1,57,315', '−4.1%'], ['Sep 2026', '1,34,225', '−14.7%'], ['Oct 2026', '2,05,920', '+53.4%'], ['Nov 2026', '2,44,190', '+18.6%'],
  ], [30, 35, 35]),
  spacer(),
  P('December is the peak month and June the lowest. 78% of all woollen and thermal units (614 of 789) were sold in November, December and January. Recommendation: place woollen purchase orders in September. (Q20, Q19)'),
  ...figure('01_dashboard.png', 560, 'Figure 8.1: Dashboard showing monthly revenue and profit'),
  H2('8.3 Categories'),
  table(['Category', 'Revenue (₹)', 'Share', 'Margin'], [
    ['Cotton Socks', '7,26,797', '33.3%', '19.7%'], ['Woollen & Thermal Socks', '5,94,102', '27.2%', '23.9%'],
    ['Sewing Thread', '2,23,223', '10.2%', '20.9%'], ['Kids Socks', '2,12,712', '9.7%', '22.6%'],
    ['Sports Socks', '1,80,079', '8.2%', '22.0%'], ['Embroidery Thread', '1,27,629', '5.8%', '25.5%'],
    ['Polyester Thread', '1,18,460', '5.4%', '20.8%'],
  ], [40, 22, 19, 19]),
  spacer(),
  P('Cotton socks bring the most revenue but have the lowest margin; embroidery thread has the best margin. (Q12)'),
  H2('8.4 Top Products'),
  P('The top products by revenue are Thermal Socks Grey (₹1,90,131), Cotton Formal Socks Grey (₹1,67,925) and Cotton Ankle Socks Black (₹1,58,373, the most orders at 77). (Q13, Q18)'),
  H2('8.5 Supplier Reliability'),
  table(['Supplier', 'POs received', 'On time', 'Avg delay (days)'], [
    ['Ludhiana Woollen Mills', '5', '40.0%', '6.2'], ['Ahmedabad Sportswear Co.', '7', '71.4%', '0.6'],
    ['Erode Cotton Spinners', '19', '89.5%', '0.2'], ['Tiruppur Knitwear Exports', '28', '92.9%', '0.1'],
    ['Surat Synthetic Yarns', '15', '93.3%', '0.2'], ['Kolkata Thread House', '7', '100%', '0.0'],
  ], [40, 20, 18, 22]),
  spacer(),
  P('Ludhiana Woollen Mills is the only supplier of three woollen products and is late most of the time, a risk in peak season. Its figure rests on only 5 purchase orders, so it should be monitored as more data arrives. (Q16, Q10, Q06)'),
  H2('8.6 Dead Stock'),
  P('Four products worth ₹2,78,950 at cost (27.3% of the ₹10,22,220 stock value) have not sold in over six months: Compression Running Socks Blue, Silk Embroidery Thread Silver and Rainbow Toe Socks (never sold) and Neon Ankle Socks (last sold 2 March 2026). (Q17, Q03)'),
  H2('8.7 Customers'),
  P('The top three shops, Sri Lakshmi Textiles (₹3,97,628), Ganesh Hosiery (₹3,67,608) and Hubballi Vastra Bhandar (₹2,62,033), make up 47.1% of revenue. Three shops (Tumakuru Cloth Emporium, Kolar Fancy Store and Gadag Tailor Needs) have not ordered in the last 60 days. (Q14, Q11, Q08)'),
  H2('8.8 Reorder and Bundling'),
  P('Five items are at or below their reorder level, and each already has a pending purchase order (v_low_stock, Q04). Customers often buy colour pairs together, for example white and black ankle socks in 30 orders, which suggests combo packs. (Q05)'),
);

// ---- Chapter 9: Testing
add(H1('Chapter 9: Testing'),
  P('Every SQL file was run on a fresh MySQL 8.0 database, and each case below was executed through the web application against the real database.'),
  table(['No.', 'Test case', 'Expected result', 'Actual result'], [
    ['1', 'Run 01–06 SQL files on a fresh server', 'No errors', 'Pass: 12 tables, 6 views, 4 triggers, 3 routines'],
    ['2', 'Place a valid sales order', 'Order saved, stock reduced, OUT movement logged', 'Pass'],
    ['3', 'Order with one line exceeding stock', 'Error message; no part of the order saved', 'Pass: “Insufficient stock …”, order count unchanged'],
    ['4', 'Mark a pending PO received', 'Stock increased, IN movement logged', 'Pass'],
    ['5', 'Receive the same PO again', 'Rejected', 'Pass: “Only a PENDING purchase order can be received.”'],
    ['6', 'Add product with an existing SKU', 'Duplicate error', 'Pass (error 1062)'],
    ['7', 'Selling price below cost price', 'CHECK violation', 'Pass (chk_product_price)'],
    ['8', 'Supplier with invalid GSTIN', 'CHECK violation', 'Pass (chk_supplier_gstin)'],
    ['9', 'Set stock quantity to −5', 'CHECK violation', 'Pass (chk_stock_qty)'],
    ['10', 'Delete a product that has sales', 'Blocked by foreign key', 'Pass (error 1451)'],
    ['11', 'Add, edit, search and delete a new product', 'All succeed', 'Pass'],
    ['12', 'Audit: opening + IN − OUT = stock for every row', '0 mismatches', 'Pass: 0 mismatches'],
    ['13', 'Open every page and all 20 reports', 'HTTP 200, no errors', 'Pass'],
  ], [7, 33, 28, 32], { size: 18 }),
  spacer(),
  ...figure('04_sales_insufficient_stock.png', 560, 'Figure 9.1: Sale rejected by the trigger and rolled back'),
);

// ---- Chapter 10: Screenshots
add(H1('Chapter 10: Screenshots'),
  ...figure('02_products.png', 560, 'Figure 10.1: Products page with search and CRUD actions'),
  ...figure('03_product_edit.png', 560, 'Figure 10.2: Edit product form'),
  ...figure('05_purchase_orders.png', 560, 'Figure 10.3: Purchase orders with “Mark Received”'),
  ...figure('06_low_stock.png', 560, 'Figure 10.4: Low stock page (view v_low_stock)'),
  ...figure('07_reports_show_sql.png', 520, 'Figure 10.5: Reports page with “Show SQL”'),
);

// ---- Chapter 11, 12
add(H1('Chapter 11: Conclusion'),
  P('StockSense meets all four objectives. The ER model was converted into a 12-table schema in BCNF; business rules are enforced by constraints, triggers, procedures and transactions; a six-page Flask application supports daily work with fully visible, parameterized SQL; and analysis of one year of data produced concrete, actionable insights about seasonality, suppliers, dead stock and customers.'),
  P('Through this project we learnt how design decisions in the ER model and normalization directly prevent data anomalies, how triggers and transactions keep data consistent even when an operation fails, and how SQL features such as joins, subqueries, views and window functions turn stored data into business decisions.'),
  H1('Chapter 12: Future Scope'),
  bullet('User login with roles (admin, store keeper) using MySQL users and GRANT.'),
  bullet('Automatic purchase orders created from v_low_stock by a scheduled MySQL EVENT.'),
  bullet('GST invoice PDF for every sales order.'),
  bullet('Demand forecasting from v_monthly_sales.'),
  bullet('Stock transfers between warehouses and barcode scanning.'),
  bullet('Deployment on a cloud MySQL server.'),
  H1('References'),
  numbered('A. Silberschatz, H. F. Korth, S. Sudarshan, Database System Concepts, 7th ed., McGraw-Hill, 2019.', 'refs'),
  numbered('R. Elmasri, S. B. Navathe, Fundamentals of Database Systems, 7th ed., Pearson, 2016.', 'refs'),
  numbered('Oracle Corporation, MySQL 8.0 Reference Manual, dev.mysql.com/doc/refman/8.0/en/.', 'refs'),
  numbered('Pallets Projects, Flask Documentation, flask.palletsprojects.com.', 'refs'),
  numbered('Bootstrap 5 Documentation, getbootstrap.com; Chart.js Documentation, chartjs.org.', 'refs'),
  H1('Appendix A: Running the Project'),
  numbered('Install MySQL 8 and Python 3.10+.', 'run'),
  numbered('Run the SQL files in order: 01_schema, 02_seed, 03_views, 04_triggers, 05_procedures, 06_queries.', 'run'),
  numbered('Create a virtual environment and install the packages: pip install -r requirements.txt.', 'run'),
  numbered('Copy .env.example to .env and set the MySQL password.', 'run'),
  numbered('Start the app with flask run and open http://127.0.0.1:5000.', 'run'),
  P('Full instructions are in README.md; viva questions and answers are in docs/viva_questions.md.'),
);

// ---------------------------------------------------------------- document
const listLevel = (fmt, text) => [{ level: 0, format: fmt, text, alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }];
const doc = new Document({
  creator: 'StockSense team', title: 'StockSense – Project Report',
  styles: {
    default: { document: { run: { font: FONT, size: 24 } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 32, bold: true }, paragraph: { spacing: { before: 0, after: 240 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 28, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true,
        run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
    { reference: 'numbers', levels: listLevel(LevelFormat.DECIMAL, '%1.') },
    { reference: 'obj', levels: listLevel(LevelFormat.DECIMAL, '%1.') },
    { reference: 'refs', levels: listLevel(LevelFormat.DECIMAL, '[%1]') },
    { reference: 'run', levels: listLevel(LevelFormat.DECIMAL, '%1.') },
  ] },
  features: { updateFields: true },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ children: [PageNumber.CURRENT], size: 20 })] })] }) },
    children: kids,
  }],
});
Packer.toBuffer(doc).then(buf => { fs.writeFileSync(OUT, buf); console.log('wrote', OUT, buf.length, 'bytes; queries:', qs.length); });
