-- =====================================================================
--  StockSense - File 3 of 6 : 03_views.sql
--  A VIEW is a saved SELECT query that behaves like a virtual table.
--  It stores no data itself; it is re-computed each time it is queried.
--  Benefits: hides complex joins, gives a simple interface to the app,
--  and can restrict which columns a user sees (security).
-- =====================================================================
USE stocksense;

-- ---------------------------------------------------------------------
-- VIEW 1: v_current_stock
-- One row per product: total quantity across all warehouses and its value.
-- Concepts: JOIN, LEFT JOIN, GROUP BY, SUM, COALESCE
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_current_stock AS
SELECT  p.product_id,
        p.sku,
        p.name                                   AS product_name,
        c.name                                   AS category,
        p.unit,
        p.cost_price,
        p.selling_price,
        p.reorder_level,
        COALESCE(SUM(s.quantity), 0)             AS total_qty,      -- 0 if no stock rows
        COALESCE(SUM(s.quantity), 0) * p.cost_price AS stock_value   -- valued at cost
FROM product p
JOIN category c     ON c.category_id = p.category_id
LEFT JOIN stock s   ON s.product_id  = p.product_id                -- LEFT: keep products with no stock row
WHERE p.is_active = TRUE
GROUP BY p.product_id, p.sku, p.name, c.name, p.unit,
         p.cost_price, p.selling_price, p.reorder_level;

-- ---------------------------------------------------------------------
-- VIEW 2: v_low_stock
-- Products at or below their reorder level + the preferred (cheapest)
-- supplier and a suggested order quantity.  A view built on another view.
-- Concepts: view-on-view, correlated subquery, ORDER BY ... LIMIT 1
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_low_stock AS
SELECT  cs.product_id,
        cs.sku,
        cs.product_name,
        cs.category,
        cs.total_qty,
        cs.reorder_level,
        (cs.reorder_level * 2 - cs.total_qty)    AS suggested_order_qty,   -- refill to 2x reorder level
        (SELECT s.name
           FROM product_supplier ps
           JOIN supplier s ON s.supplier_id = ps.supplier_id
          WHERE ps.product_id = cs.product_id
          ORDER BY ps.supply_price, ps.lead_time_days
          LIMIT 1)                               AS preferred_supplier,
        (SELECT COUNT(*)                                                  -- is something already on the way?
           FROM po_item pi
           JOIN purchase_order po ON po.po_id = pi.po_id
          WHERE pi.product_id = cs.product_id AND po.status = 'PENDING') AS pending_po_count
FROM v_current_stock cs
WHERE cs.total_qty <= cs.reorder_level;

-- ---------------------------------------------------------------------
-- VIEW 3: v_order_totals
-- Order total is NOT stored in sales_order (it would be redundant /
-- derived data).  This view calculates it whenever needed.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_order_totals AS
SELECT  so.so_id,
        so.order_date,
        so.customer_id,
        cu.shop_name,
        so.warehouse_id,
        so.status,
        COUNT(*)                                 AS line_count,
        SUM(si.quantity)                         AS total_units,
        SUM(si.quantity * si.unit_price)         AS order_total
FROM sales_order so
JOIN customer cu ON cu.customer_id = so.customer_id
JOIN so_item  si ON si.so_id       = so.so_id
GROUP BY so.so_id, so.order_date, so.customer_id, cu.shop_name, so.warehouse_id, so.status;

-- ---------------------------------------------------------------------
-- VIEW 4: v_monthly_sales
-- Revenue, cost, profit and order count per calendar month.
-- Concepts: DATE_FORMAT, GROUP BY on an expression, COUNT(DISTINCT)
-- (cost uses the product's standard cost_price)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_monthly_sales AS
SELECT  DATE_FORMAT(so.order_date, '%Y-%m')            AS sale_month,
        COUNT(DISTINCT so.so_id)                       AS orders,
        SUM(si.quantity)                               AS units_sold,
        SUM(si.quantity * si.unit_price)               AS revenue,
        SUM(si.quantity * p.cost_price)                AS cost,
        SUM(si.quantity * (si.unit_price - p.cost_price)) AS profit
FROM sales_order so
JOIN so_item si ON si.so_id      = so.so_id
JOIN product p  ON p.product_id  = si.product_id
GROUP BY DATE_FORMAT(so.order_date, '%Y-%m');

-- ---------------------------------------------------------------------
-- VIEW 5: v_supplier_performance
-- On-time delivery % and average delay for every supplier
-- (only RECEIVED purchase orders are counted).
-- Concepts: LEFT JOIN, CASE inside SUM, DATEDIFF, ROUND, NULLIF
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_supplier_performance AS
SELECT  s.supplier_id,
        s.name                                         AS supplier,
        s.city,
        COUNT(po.po_id)                                AS pos_received,
        SUM(CASE WHEN po.received_date <= po.expected_date THEN 1 ELSE 0 END) AS on_time,
        SUM(CASE WHEN po.received_date >  po.expected_date THEN 1 ELSE 0 END) AS late,
        ROUND(100 * SUM(CASE WHEN po.received_date <= po.expected_date THEN 1 ELSE 0 END)
                  / NULLIF(COUNT(po.po_id), 0), 1)     AS on_time_pct,       -- NULLIF avoids divide-by-zero
        ROUND(AVG(GREATEST(DATEDIFF(po.received_date, po.expected_date), 0)), 1) AS avg_delay_days
FROM supplier s
LEFT JOIN purchase_order po
       ON po.supplier_id = s.supplier_id AND po.status = 'RECEIVED'
GROUP BY s.supplier_id, s.name, s.city;

-- ---------------------------------------------------------------------
-- VIEW 6: v_product_sales
-- Lifetime units, revenue and profit per product (0 for never-sold items).
-- Used by the dashboard "top products" chart and several reports.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_product_sales AS
SELECT  p.product_id,
        p.name                                          AS product_name,
        c.name                                          AS category,
        COALESCE(SUM(si.quantity), 0)                   AS units_sold,
        COALESCE(SUM(si.quantity * si.unit_price), 0)   AS revenue,
        COALESCE(SUM(si.quantity * (si.unit_price - p.cost_price)), 0) AS profit
FROM product p
JOIN category c    ON c.category_id = p.category_id
LEFT JOIN so_item si ON si.product_id = p.product_id
GROUP BY p.product_id, p.name, c.name;
