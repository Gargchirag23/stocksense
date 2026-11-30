-- =====================================================================
--  StockSense - File 6 of 6 : 06_queries.sql
--  20 numbered analysis queries, grouped by DBMS concept.
--  Each query has:  -- Qnn. Title
--                   -- Question: the business question it answers
--                   -- Concept : the SQL concept it demonstrates
--  (The Flask "Reports" page reads this file and shows the same SQL.)
--
--  NOTE on dates: "last N days" is measured from the latest order in
--  the data (SELECT MAX(order_date) FROM sales_order), not from today,
--  so the results stay the same whenever you run them.
-- =====================================================================
USE stocksense;

-- =====================================================================
-- SECTION A : JOINS
-- =====================================================================

-- Q01. Product catalogue with category and margin
-- Question: What do we sell, in which category, and at what margin?
-- Concept : INNER JOIN (2 tables) + calling a stored FUNCTION in SELECT
SELECT  p.sku,
        p.name               AS product,
        c.name               AS category,
        p.cost_price,
        p.selling_price,
        fn_profit_margin(p.product_id) AS margin_pct
FROM product p
INNER JOIN category c ON c.category_id = p.category_id
ORDER BY c.name, p.name;

-- Q02. Latest 15 order lines with full details
-- Question: What exactly was sold recently, to whom, from which warehouse?
-- Concept : multi-table INNER JOIN (5 tables)
SELECT  so.so_id,
        so.order_date,
        cu.shop_name,
        cu.city,
        w.name               AS warehouse,
        p.name               AS product,
        si.quantity,
        si.unit_price,
        si.quantity * si.unit_price AS line_total
FROM sales_order so
JOIN customer  cu ON cu.customer_id  = so.customer_id
JOIN warehouse w  ON w.warehouse_id  = so.warehouse_id
JOIN so_item   si ON si.so_id        = so.so_id
JOIN product   p  ON p.product_id    = si.product_id
ORDER BY so.order_date DESC, so.so_id DESC, p.name
LIMIT 15;

-- Q03. Products that have never been sold
-- Question: Which products have no sales at all (candidates for clearance)?
-- Concept : LEFT JOIN + IS NULL (anti-join)
SELECT  p.product_id,
        p.sku,
        p.name               AS product
FROM product p
LEFT JOIN so_item si ON si.product_id = p.product_id
WHERE si.product_id IS NULL;

-- Q04. Pending purchase orders per supplier (including suppliers with none)
-- Question: How many orders is each supplier still to deliver?
-- Concept : LEFT JOIN with condition in ON + COUNT (zero rows kept)
SELECT  s.name               AS supplier,
        s.city,
        COUNT(po.po_id)      AS pending_pos
FROM supplier s
LEFT JOIN purchase_order po
       ON po.supplier_id = s.supplier_id AND po.status = 'PENDING'
GROUP BY s.supplier_id, s.name, s.city
ORDER BY pending_pos DESC, s.name;

-- Q05. Products frequently bought together
-- Question: Which pairs of products appear in the same order most often?
-- Concept : SELF JOIN (so_item joined with itself)
SELECT  p1.name              AS product_a,
        p2.name              AS product_b,
        COUNT(*)             AS times_together
FROM so_item a
JOIN so_item b  ON a.so_id = b.so_id AND a.product_id < b.product_id   -- '<' avoids (A,A) and duplicate (B,A)
JOIN product p1 ON p1.product_id = a.product_id
JOIN product p2 ON p2.product_id = b.product_id
GROUP BY p1.name, p2.name
HAVING COUNT(*) >= 10
ORDER BY times_together DESC
LIMIT 10;

-- Q06. Every product with all its suppliers
-- Question: Who can supply each product, at what price and lead time?
-- Concept : joining through an M:N junction table (product_supplier)
SELECT  p.name               AS product,
        s.name               AS supplier,
        s.city,
        ps.supply_price,
        ps.lead_time_days
FROM product p
JOIN product_supplier ps ON ps.product_id  = p.product_id
JOIN supplier s          ON s.supplier_id  = ps.supplier_id
ORDER BY p.name, ps.supply_price;

-- =====================================================================
-- SECTION B : SUBQUERIES
-- =====================================================================

-- Q07. Shops that bought woollen / thermal socks
-- Question: Which customers buy winter wear (target them before winter)?
-- Concept : nested subquery with IN (two levels deep)
SELECT  customer_id, shop_name, city
FROM customer
WHERE customer_id IN (
        SELECT so.customer_id
        FROM sales_order so
        JOIN so_item si ON si.so_id = so.so_id
        WHERE si.product_id IN (
                SELECT product_id FROM product
                WHERE category_id = (SELECT category_id FROM category
                                     WHERE name = 'Woollen & Thermal Socks')))
ORDER BY shop_name;

-- Q08. Inactive customers (no order in the last 60 days)
-- Question: Which shops have stopped ordering and need a follow-up call?
-- Concept : subquery with NOT IN
SELECT  customer_id, shop_name, city, phone
FROM customer
WHERE customer_id NOT IN (
        SELECT customer_id
        FROM sales_order
        WHERE order_date >= DATE_SUB((SELECT MAX(order_date) FROM sales_order), INTERVAL 60 DAY));

-- Q09. Products priced above their own category's average
-- Question: Which are the premium products within each category?
-- Concept : CORRELATED subquery (inner query uses p.category_id of the outer row)
SELECT  p.name               AS product,
        c.name               AS category,
        p.selling_price,
        (SELECT ROUND(AVG(p2.selling_price), 2)
           FROM product p2
          WHERE p2.category_id = p.category_id) AS category_avg
FROM product p
JOIN category c ON c.category_id = p.category_id
WHERE p.selling_price > (SELECT AVG(p2.selling_price)
                           FROM product p2
                          WHERE p2.category_id = p.category_id)
ORDER BY c.name, p.selling_price DESC;

-- Q10. Suppliers with at least one late delivery
-- Question: Which suppliers have ever delivered after the promised date?
-- Concept : EXISTS (stops at the first matching row)
SELECT  s.supplier_id, s.name AS supplier, s.city
FROM supplier s
WHERE EXISTS (
        SELECT 1
        FROM purchase_order po
        WHERE po.supplier_id   = s.supplier_id
          AND po.status        = 'RECEIVED'
          AND po.received_date > po.expected_date);

-- Q11. Customers whose average order value beats the overall average
-- Question: Which shops place bigger-than-usual orders?
-- Concept : subquery in FROM (derived table) + scalar subquery
SELECT  t.shop_name,
        t.orders,
        t.avg_order_value
FROM (  SELECT  cu.shop_name,
                COUNT(*)                     AS orders,
                ROUND(AVG(ot.order_total), 2) AS avg_order_value
        FROM v_order_totals ot
        JOIN customer cu ON cu.customer_id = ot.customer_id
        GROUP BY cu.customer_id, cu.shop_name ) AS t          -- derived table must have an alias
WHERE t.avg_order_value > (SELECT AVG(order_total) FROM v_order_totals)
ORDER BY t.avg_order_value DESC;

-- =====================================================================
-- SECTION C : AGGREGATION (GROUP BY / HAVING)
-- =====================================================================

-- Q12. Revenue, profit and share by category
-- Question: Which category earns the most, and which is the most profitable?
-- Concept : SUM + GROUP BY + scalar subquery for % share
SELECT  c.name                                         AS category,
        SUM(si.quantity)                               AS units_sold,
        SUM(si.quantity * si.unit_price)               AS revenue,
        SUM(si.quantity * (si.unit_price - p.cost_price)) AS profit,
        ROUND(100 * SUM(si.quantity * (si.unit_price - p.cost_price))
                  / SUM(si.quantity * si.unit_price), 1) AS margin_pct,
        ROUND(100 * SUM(si.quantity * si.unit_price)
                  / (SELECT SUM(quantity * unit_price) FROM so_item), 1) AS revenue_share_pct
FROM so_item si
JOIN product  p ON p.product_id  = si.product_id
JOIN category c ON c.category_id = p.category_id
GROUP BY c.name
ORDER BY revenue DESC;

-- Q13. Top 10 products by revenue
-- Question: Which products bring in the most money?
-- Concept : SUM + COUNT + GROUP BY + ORDER BY ... LIMIT
SELECT  p.name                                  AS product,
        COUNT(DISTINCT si.so_id)                AS orders,
        SUM(si.quantity)                        AS units_sold,
        SUM(si.quantity * si.unit_price)        AS revenue
FROM so_item si
JOIN product p ON p.product_id = si.product_id
GROUP BY p.product_id, p.name
ORDER BY revenue DESC
LIMIT 10;

-- Q14. Top customers (lifetime purchases above Rs. 1,00,000)
-- Question: Who are our most valuable shops?
-- Concept : GROUP BY + HAVING (filter on an aggregate - WHERE cannot do this)
SELECT  cu.shop_name,
        cu.city,
        COUNT(DISTINCT so.so_id)                AS orders,
        SUM(si.quantity * si.unit_price)        AS total_purchases
FROM customer cu
JOIN sales_order so ON so.customer_id = cu.customer_id
JOIN so_item si     ON si.so_id       = so.so_id
GROUP BY cu.customer_id, cu.shop_name, cu.city
HAVING SUM(si.quantity * si.unit_price) > 100000
ORDER BY total_purchases DESC;

-- Q15. Stock summary per warehouse
-- Question: How much stock does each warehouse hold, and how evenly?
-- Concept : COUNT, SUM, MIN, MAX, AVG together
SELECT  w.name                                  AS warehouse,
        COUNT(*)                                AS product_lines,
        SUM(s.quantity)                         AS total_units,
        MIN(s.quantity)                         AS min_qty,
        MAX(s.quantity)                         AS max_qty,
        ROUND(AVG(s.quantity), 1)               AS avg_qty,
        SUM(s.quantity * p.cost_price)          AS stock_value
FROM stock s
JOIN warehouse w ON w.warehouse_id = s.warehouse_id
JOIN product   p ON p.product_id   = s.product_id
GROUP BY w.warehouse_id, w.name
ORDER BY stock_value DESC;

-- Q16. Supplier on-time delivery performance
-- Question: Which supplier is the least reliable?
-- Concept : conditional aggregation (CASE inside SUM) + AVG + DATEDIFF
SELECT  s.name                                  AS supplier,
        COUNT(*)                                AS pos_received,
        SUM(CASE WHEN po.received_date > po.expected_date THEN 1 ELSE 0 END) AS late_pos,
        ROUND(100 * SUM(CASE WHEN po.received_date <= po.expected_date THEN 1 ELSE 0 END)
                  / COUNT(*), 1)                AS on_time_pct,
        MAX(DATEDIFF(po.received_date, po.expected_date)) AS worst_delay_days
FROM purchase_order po
JOIN supplier s ON s.supplier_id = po.supplier_id
WHERE po.status = 'RECEIVED'
GROUP BY s.supplier_id, s.name
ORDER BY on_time_pct;

-- =====================================================================
-- SECTION D : ADVANCED (CTE + WINDOW FUNCTIONS)
-- =====================================================================

-- Q17. Dead stock: items with stock but no sale in the last 180 days
-- Question: How much money is locked in stock that is not moving?
-- Concept : CTE (WITH ...) - a named temporary result used like a table
WITH last_sale AS (
        SELECT si.product_id, MAX(so.order_date) AS last_sold
        FROM so_item si
        JOIN sales_order so ON so.so_id = si.so_id
        GROUP BY si.product_id
)
SELECT  cs.product_name,
        cs.category,
        ls.last_sold,                                   -- NULL = never sold
        cs.total_qty,
        cs.stock_value
FROM v_current_stock cs
LEFT JOIN last_sale ls ON ls.product_id = cs.product_id
WHERE cs.total_qty > 0
  AND (ls.last_sold IS NULL
       OR ls.last_sold < DATE_SUB((SELECT MAX(order_date) FROM sales_order), INTERVAL 180 DAY))
ORDER BY cs.stock_value DESC;

-- Q18. Rank of each product inside its category
-- Question: What is the best seller in every category?
-- Concept : window function RANK() OVER (PARTITION BY ... ORDER BY ...)
SELECT  category,
        product_name,
        revenue,
        RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS rank_in_category
FROM v_product_sales
WHERE revenue > 0
ORDER BY category, rank_in_category;

-- Q19. Running (cumulative) revenue through the year
-- Question: How did revenue build up month by month?
-- Concept : window function SUM() OVER (ORDER BY ...) = running total
SELECT  sale_month,
        revenue,
        SUM(revenue) OVER (ORDER BY sale_month) AS cumulative_revenue
FROM v_monthly_sales
ORDER BY sale_month;

-- Q20. Month-over-month revenue growth
-- Question: Which months grew or dropped compared with the previous month?
-- Concept : window function LAG() - looks at the previous row
SELECT  sale_month,
        revenue,
        LAG(revenue) OVER (ORDER BY sale_month) AS prev_month_revenue,
        ROUND(100 * (revenue - LAG(revenue) OVER (ORDER BY sale_month))
                  / LAG(revenue) OVER (ORDER BY sale_month), 1) AS growth_pct
FROM v_monthly_sales
ORDER BY sale_month;
