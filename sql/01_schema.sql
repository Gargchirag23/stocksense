-- =====================================================================
--  StockSense - Inventory & Supply Chain Analytics
--  File 1 of 6 : 01_schema.sql   (DDL - Data Definition Language)
--  Creates the database, all 12 tables, constraints and indexes.
--  Run order: 01_schema -> 02_seed -> 03_views -> 04_triggers
--             -> 05_procedures -> 06_queries
-- =====================================================================

DROP DATABASE IF EXISTS stocksense;
CREATE DATABASE stocksense CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE stocksense;

-- ---------------------------------------------------------------------
-- 1. CATEGORY : product groups (Cotton Socks, Sewing Thread, ...)
-- ---------------------------------------------------------------------
CREATE TABLE category (
    category_id   INT          AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(50)  NOT NULL UNIQUE,          -- no two categories with same name
    description   VARCHAR(200)
);

-- ---------------------------------------------------------------------
-- 2. PRODUCT : every item we sell.  Category (1) ---- (N) Product
-- ---------------------------------------------------------------------
CREATE TABLE product (
    product_id     INT           AUTO_INCREMENT PRIMARY KEY,
    sku            VARCHAR(20)   NOT NULL UNIQUE,         -- stock keeping unit code (candidate key)
    name           VARCHAR(100)  NOT NULL,
    category_id    INT           NOT NULL,                -- total participation: every product has a category
    unit           VARCHAR(30)   NOT NULL DEFAULT 'dozen pairs',
    cost_price     DECIMAL(10,2) NOT NULL,                -- what we pay (standard cost)
    selling_price  DECIMAL(10,2) NOT NULL,                -- current list price to shops
    reorder_level  INT           NOT NULL DEFAULT 20,     -- reorder when total stock falls to this
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_product_cost   CHECK (cost_price > 0),
    CONSTRAINT chk_product_price  CHECK (selling_price >= cost_price),   -- never sell below cost
    CONSTRAINT chk_product_reorder CHECK (reorder_level >= 0),
    CONSTRAINT fk_product_category FOREIGN KEY (category_id)
        REFERENCES category(category_id)
        ON DELETE RESTRICT          -- cannot delete a category that still has products
        ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 3. SUPPLIER : manufacturers we buy from
--    GSTIN format: 2-digit state code + 10-char PAN + entity no + 'Z' + checksum
--    e.g. 33AABCT1234F1Z5
-- ---------------------------------------------------------------------
CREATE TABLE supplier (
    supplier_id  INT          AUTO_INCREMENT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    gstin        CHAR(15)     NOT NULL UNIQUE,
    city         VARCHAR(50)  NOT NULL,
    state        VARCHAR(50)  NOT NULL,
    phone        VARCHAR(15)  NOT NULL,
    email        VARCHAR(100),
    CONSTRAINT chk_supplier_gstin
        CHECK (REGEXP_LIKE(gstin, '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$', 'c'))
);

-- ---------------------------------------------------------------------
-- 4. PRODUCT_SUPPLIER : junction table for the M:N relationship
--    "a product can be supplied by many suppliers and a supplier
--     supplies many products".  Relationship attributes live here.
-- ---------------------------------------------------------------------
CREATE TABLE product_supplier (
    product_id      INT           NOT NULL,
    supplier_id     INT           NOT NULL,
    supply_price    DECIMAL(10,2) NOT NULL,
    lead_time_days  INT           NOT NULL DEFAULT 7,
    PRIMARY KEY (product_id, supplier_id),               -- composite primary key
    CONSTRAINT chk_ps_price CHECK (supply_price > 0),
    CONSTRAINT chk_ps_lead  CHECK (lead_time_days BETWEEN 1 AND 60),
    CONSTRAINT fk_ps_product  FOREIGN KEY (product_id)  REFERENCES product(product_id)
        ON DELETE CASCADE ON UPDATE CASCADE,             -- link rows die with the product
    CONSTRAINT fk_ps_supplier FOREIGN KEY (supplier_id) REFERENCES supplier(supplier_id)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 5. WAREHOUSE
-- ---------------------------------------------------------------------
CREATE TABLE warehouse (
    warehouse_id  INT          AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(60)  NOT NULL UNIQUE,
    city          VARCHAR(50)  NOT NULL,
    capacity      INT          NOT NULL,
    CONSTRAINT chk_wh_capacity CHECK (capacity > 0)
);

-- ---------------------------------------------------------------------
-- 6. STOCK : how many units of a product are in a warehouse right now.
--    Product (M) ---- (N) Warehouse, with attribute quantity.
-- ---------------------------------------------------------------------
CREATE TABLE stock (
    product_id    INT       NOT NULL,
    warehouse_id  INT       NOT NULL,
    quantity      INT       NOT NULL DEFAULT 0,
    last_updated  DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (product_id, warehouse_id),
    CONSTRAINT chk_stock_qty CHECK (quantity >= 0),      -- stock can never go negative
    CONSTRAINT fk_stock_product   FOREIGN KEY (product_id)   REFERENCES product(product_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_stock_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 7. CUSTOMER : retail shops that buy from us
--    gstin is NULL for small unregistered shops (allowed, but unique if given)
-- ---------------------------------------------------------------------
CREATE TABLE customer (
    customer_id   INT           AUTO_INCREMENT PRIMARY KEY,
    shop_name     VARCHAR(100)  NOT NULL,
    owner_name    VARCHAR(60)   NOT NULL,
    gstin         CHAR(15)      UNIQUE,
    city          VARCHAR(50)   NOT NULL,
    state         VARCHAR(50)   NOT NULL DEFAULT 'Karnataka',
    phone         VARCHAR(15)   NOT NULL UNIQUE,
    credit_limit  DECIMAL(12,2) NOT NULL DEFAULT 50000.00,
    CONSTRAINT chk_cust_credit CHECK (credit_limit >= 0),
    CONSTRAINT chk_cust_gstin
        CHECK (gstin IS NULL OR REGEXP_LIKE(gstin, '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$', 'c'))
);

-- ---------------------------------------------------------------------
-- 8. PURCHASE_ORDER : we order goods FROM a supplier INTO a warehouse
--    received_date stays NULL until the goods arrive.
-- ---------------------------------------------------------------------
CREATE TABLE purchase_order (
    po_id          INT       AUTO_INCREMENT PRIMARY KEY,
    supplier_id    INT       NOT NULL,
    warehouse_id   INT       NOT NULL,
    order_date     DATE      NOT NULL,
    expected_date  DATE      NOT NULL,
    received_date  DATE      NULL,
    status         VARCHAR(10) NOT NULL DEFAULT 'PENDING',
    CONSTRAINT chk_po_status   CHECK (status IN ('PENDING', 'RECEIVED', 'CANCELLED')),
    CONSTRAINT chk_po_expected CHECK (expected_date >= order_date),
    CONSTRAINT chk_po_received CHECK (received_date IS NULL OR received_date >= order_date),
    CONSTRAINT fk_po_supplier  FOREIGN KEY (supplier_id)  REFERENCES supplier(supplier_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,            -- keep purchase history
    CONSTRAINT fk_po_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 9. PO_ITEM : lines of a purchase order (weak entity, depends on PO)
-- ---------------------------------------------------------------------
CREATE TABLE po_item (
    po_id       INT           NOT NULL,
    product_id  INT           NOT NULL,
    quantity    INT           NOT NULL,
    unit_cost   DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (po_id, product_id),
    CONSTRAINT chk_poi_qty  CHECK (quantity > 0),
    CONSTRAINT chk_poi_cost CHECK (unit_cost > 0),
    CONSTRAINT fk_poi_po      FOREIGN KEY (po_id)      REFERENCES purchase_order(po_id)
        ON DELETE CASCADE ON UPDATE CASCADE,             -- delete PO => delete its lines
    CONSTRAINT fk_poi_product FOREIGN KEY (product_id) REFERENCES product(product_id)
        ON DELETE RESTRICT ON UPDATE CASCADE             -- cannot delete a product that was purchased
);

-- ---------------------------------------------------------------------
-- 10. SALES_ORDER : a shop's order, shipped from one warehouse.
--     NOTE: no total_amount column - it is derived from so_item
--     (storing it would be redundant; see docs/normalization.md).
-- ---------------------------------------------------------------------
CREATE TABLE sales_order (
    so_id         INT         AUTO_INCREMENT PRIMARY KEY,
    customer_id   INT         NOT NULL,
    warehouse_id  INT         NOT NULL,
    order_date    DATE        NOT NULL,
    status        VARCHAR(10) NOT NULL DEFAULT 'CONFIRMED',
    CONSTRAINT chk_so_status CHECK (status IN ('CONFIRMED', 'DELIVERED')),
    CONSTRAINT fk_so_customer  FOREIGN KEY (customer_id)  REFERENCES customer(customer_id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_so_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouse(warehouse_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ---------------------------------------------------------------------
-- 11. SO_ITEM : lines of a sales order.
--     unit_price is stored (not looked up) because the product's price
--     can change later - the invoice must keep the price at sale time.
-- ---------------------------------------------------------------------
CREATE TABLE so_item (
    so_id       INT           NOT NULL,
    product_id  INT           NOT NULL,
    quantity    INT           NOT NULL,
    unit_price  DECIMAL(10,2) NOT NULL,
    PRIMARY KEY (so_id, product_id),
    CONSTRAINT chk_soi_qty   CHECK (quantity > 0),
    CONSTRAINT chk_soi_price CHECK (unit_price > 0),
    CONSTRAINT fk_soi_so      FOREIGN KEY (so_id)      REFERENCES sales_order(so_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_soi_product FOREIGN KEY (product_id) REFERENCES product(product_id)
        ON DELETE RESTRICT ON UPDATE CASCADE             -- cannot delete a product that was sold
);

-- ---------------------------------------------------------------------
-- 12. STOCK_MOVEMENT : audit log of every stock change.
--     Rows are written automatically by triggers (04_triggers.sql).
--     ref_type/ref_id say which document caused the movement.
-- ---------------------------------------------------------------------
CREATE TABLE stock_movement (
    movement_id    INT          AUTO_INCREMENT PRIMARY KEY,
    product_id     INT          NOT NULL,
    warehouse_id   INT          NOT NULL,
    movement_type  VARCHAR(3)   NOT NULL,                -- IN or OUT
    quantity       INT          NOT NULL,
    ref_type       VARCHAR(10)  NOT NULL,                -- OPENING / PO / SO
    ref_id         INT          NULL,                    -- po_id or so_id
    moved_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_sm_type CHECK (movement_type IN ('IN', 'OUT')),
    CONSTRAINT chk_sm_qty  CHECK (quantity > 0),
    CONSTRAINT chk_sm_ref  CHECK (ref_type IN ('OPENING', 'PO', 'SO')),
    CONSTRAINT fk_sm_stock FOREIGN KEY (product_id, warehouse_id)    -- composite foreign key
        REFERENCES stock(product_id, warehouse_id)
        ON DELETE RESTRICT ON UPDATE CASCADE             -- never lose audit history
);

-- =====================================================================
-- INDEXES
-- InnoDB already creates an index for every PRIMARY KEY, UNIQUE column
-- and FOREIGN KEY. The extra indexes below speed up the columns we
-- often search, filter or sort on.
-- =====================================================================
CREATE INDEX idx_product_name      ON product(name);                  -- product search box
CREATE INDEX idx_customer_city     ON customer(city);                 -- group / filter by city
CREATE INDEX idx_so_date           ON sales_order(order_date);        -- monthly reports, date ranges
CREATE INDEX idx_so_cust_date      ON sales_order(customer_id, order_date);   -- composite: a customer's history
CREATE INDEX idx_po_status         ON purchase_order(status);         -- "pending POs" lookups
CREATE INDEX idx_sm_product_time   ON stock_movement(product_id, moved_at);   -- movement history of a product
