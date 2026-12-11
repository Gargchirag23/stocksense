-- =====================================================================
--  StockSense - File 6 of 6 : 06_queries.sql
--  39 numbered analysis queries, grouped by DBMS concept.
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

-- Q14. Top customers (lifetime purchases above Rs. 2,00,000)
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
HAVING SUM(si.quantity * si.unit_price) > 200000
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

-- Q19. Running (cumulative) revenue month by month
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

-- =====================================================================
-- SECTION E : CONDITIONS IN WHERE
-- =====================================================================

-- Q21. Mid-price socks and wool (Rs. 300 to Rs. 500)
-- Question: Which active socks or wool products sell for Rs. 300 to Rs. 500?
-- Concept : BETWEEN ... AND + AND / OR with brackets (without them AND is applied before OR)
SELECT  p.sku,
        p.name               AS product,
        c.name               AS category,
        p.selling_price
FROM product p
JOIN category c ON c.category_id = p.category_id
WHERE p.selling_price BETWEEN 300 AND 500                    -- both ends are included
  AND p.is_active = TRUE
  AND (c.name LIKE '%Socks%' OR c.name = 'Knitting Wool')
ORDER BY p.selling_price, p.name;

-- Q22. Ankle socks in colours other than white
-- Question: Which ankle socks do we sell, apart from the white ones?
-- Concept : LIKE with % (any text) and _ (exactly one character) + NOT LIKE
SELECT  sku,
        name                 AS product,
        selling_price
FROM product
WHERE sku LIKE '__-ANK-%'                                    -- 2 letters, then -ANK-, then anything
  AND name NOT LIKE '%White%'
ORDER BY sku;

-- Q23. Shops without a GST number
-- Question: Which shops are unregistered (no GSTIN), and how much credit do they get?
-- Concept : IS NULL (writing = NULL never matches) + COALESCE to show a default text
SELECT  customer_id,
        shop_name,
        city,
        COALESCE(gstin, 'Not registered') AS gstin,
        credit_limit
FROM customer
WHERE gstin IS NULL
ORDER BY credit_limit DESC, shop_name;

-- Q24. Diwali-month orders from shops in other states
-- Question: What did shops outside Karnataka order in October 2026?
-- Concept : IN (a list of values) + a date range with BETWEEN
SELECT  ot.so_id,
        ot.order_date,
        cu.shop_name,
        cu.state,
        ot.order_total
FROM v_order_totals ot
JOIN customer cu ON cu.customer_id = ot.customer_id
WHERE cu.state IN ('Kerala', 'Goa', 'Tamil Nadu', 'Andhra Pradesh', 'Maharashtra')
  AND ot.order_date BETWEEN '2026-10-01' AND '2026-10-31'
ORDER BY ot.order_date, ot.so_id;

-- Q25. Overdue purchase orders
-- Question: Which purchase orders are still pending after their expected date?
-- Concept : several conditions joined with AND + date comparison + DATEDIFF
SELECT  po.po_id,
        s.name               AS supplier,
        w.name               AS warehouse,
        po.order_date,
        po.expected_date,
        DATEDIFF((SELECT MAX(order_date) FROM sales_order), po.expected_date) AS days_overdue
FROM purchase_order po
JOIN supplier  s ON s.supplier_id  = po.supplier_id
JOIN warehouse w ON w.warehouse_id = po.warehouse_id
WHERE po.status = 'PENDING'
  AND po.expected_date < (SELECT MAX(order_date) FROM sales_order)
ORDER BY days_overdue DESC, po.po_id;

-- Q26. Discontinued products that still hold stock
-- Question: Which old product lines are no longer sold but still sit in a warehouse?
-- Concept : boolean condition (is_active = FALSE) in WHERE + HAVING on the group
SELECT  p.sku,
        p.name               AS product,
        SUM(s.quantity)                AS units_left,
        SUM(s.quantity) * p.cost_price AS value_at_cost
FROM product p
JOIN stock s ON s.product_id = p.product_id
WHERE p.is_active = FALSE
GROUP BY p.product_id, p.sku, p.name, p.cost_price
HAVING SUM(s.quantity) > 0
ORDER BY value_at_cost DESC;

-- =====================================================================
-- SECTION F : CASE, NULL HANDLING AND SET OPERATIONS
-- =====================================================================

-- Q27. Stock health of every product
-- Question: How many products are out of stock, low, healthy or overstocked?
-- Concept : searched CASE (the first true WHEN wins) inside a derived table
SELECT  stock_status,
        COUNT(*)             AS products,
        SUM(stock_value)     AS value_at_cost
FROM (  SELECT  stock_value,
                CASE
                    WHEN total_qty = 0                 THEN 'Out of stock'
                    WHEN total_qty <= reorder_level    THEN 'Low'
                    WHEN total_qty > 4 * reorder_level THEN 'Overstock'
                    ELSE                                    'Healthy'
                END AS stock_status
        FROM v_current_stock ) AS t
GROUP BY stock_status
ORDER BY products DESC;

-- Q28. GST type and tax on the latest orders
-- Question: Is each recent order taxed as CGST + SGST (same state) or IGST (other state)?
-- Concept : simple CASE on one column + arithmetic in SELECT (5% GST)
SELECT  ot.so_id,
        ot.order_date,
        cu.shop_name,
        cu.state,
        ot.order_total,
        CASE cu.state
            WHEN 'Karnataka' THEN 'CGST 2.5% + SGST 2.5%'
            ELSE                  'IGST 5%'
        END                                  AS gst_type,
        ROUND(ot.order_total * 0.05, 2)      AS gst_amount,
        ROUND(ot.order_total * 1.05, 2)      AS invoice_total
FROM v_order_totals ot
JOIN customer cu ON cu.customer_id = ot.customer_id
ORDER BY ot.so_id DESC
LIMIT 15;

-- Q29. Year-over-year revenue by category
-- Question: Which categories grew from year 1 (Dec-24 to Nov-25) to year 2 (Dec-25 to Nov-26)?
-- Concept : CTE + conditional aggregation (CASE inside SUM splits one column into two) + NULLIF
WITH yearly AS (
        SELECT  c.name AS category,
                SUM(CASE WHEN so.order_date <  '2025-12-01' THEN si.quantity * si.unit_price ELSE 0 END) AS year1,
                SUM(CASE WHEN so.order_date >= '2025-12-01' THEN si.quantity * si.unit_price ELSE 0 END) AS year2
        FROM so_item si
        JOIN sales_order so ON so.so_id       = si.so_id
        JOIN product p      ON p.product_id   = si.product_id
        JOIN category c     ON c.category_id  = p.category_id
        GROUP BY c.name
)
SELECT  category,
        year1                AS year1_revenue,
        year2                AS year2_revenue,
        ROUND(100 * (year2 - year1) / NULLIF(year1, 0), 1) AS growth_pct    -- NULL for a brand-new category
FROM yearly
ORDER BY growth_pct DESC;

-- Q30. Customer segments by lifetime purchases
-- Question: Which shops are Gold, Silver or Bronze customers, and who has never ordered?
-- Concept : CASE on an aggregate + LEFT JOIN + COALESCE (shops with no orders show 0)
SELECT  cu.shop_name,
        cu.city,
        COALESCE(SUM(ot.order_total), 0) AS lifetime_purchases,
        CASE
            WHEN SUM(ot.order_total) >= 300000 THEN 'Gold'
            WHEN SUM(ot.order_total) >= 100000 THEN 'Silver'
            WHEN SUM(ot.order_total) >  0      THEN 'Bronze'
            ELSE                                    'No orders yet'     -- SUM is NULL: every WHEN is unknown
        END                              AS segment
FROM customer cu
LEFT JOIN v_order_totals ot ON ot.customer_id = cu.customer_id
GROUP BY cu.customer_id, cu.shop_name, cu.city
ORDER BY lifetime_purchases DESC, cu.shop_name;

-- Q31. One list of everything that needs attention
-- Question: What should the manager act on today?
-- Concept : UNION ALL stacks the rows of three different queries (same number of columns)
SELECT  'Low stock'          AS alert,
        product_name         AS about,
        CONCAT('Only ', total_qty, ' left, reorder level ', reorder_level) AS detail
FROM v_low_stock
UNION ALL
SELECT  'Overdue PO',
        s.name,
        CONCAT('PO ', po.po_id, ' was expected on ', po.expected_date)
FROM purchase_order po
JOIN supplier s ON s.supplier_id = po.supplier_id
WHERE po.status = 'PENDING'
  AND po.expected_date < (SELECT MAX(order_date) FROM sales_order)
UNION ALL
SELECT  'No order in 60 days',
        cu.shop_name,
        CONCAT('Call ', cu.owner_name, ' on ', cu.phone)
FROM customer cu
WHERE NOT EXISTS (SELECT 1 FROM sales_order so
                  WHERE so.customer_id = cu.customer_id
                    AND so.order_date >= DATE_SUB((SELECT MAX(order_date) FROM sales_order), INTERVAL 60 DAY))
ORDER BY alert, about;

-- Q32. New and lost customers between the two years
-- Question: Which shops started buying in year 2, and which stopped after year 1?
-- Concept : IN + NOT IN with two subqueries (set difference), joined with UNION
SELECT  'New in year 2'      AS change_type,
        shop_name,
        city
FROM customer
WHERE customer_id IN     (SELECT customer_id FROM sales_order WHERE order_date >= '2025-12-01')
  AND customer_id NOT IN (SELECT customer_id FROM sales_order WHERE order_date <  '2025-12-01')
UNION
SELECT  'Lost after year 1',
        shop_name,
        city
FROM customer
WHERE customer_id IN     (SELECT customer_id FROM sales_order WHERE order_date <  '2025-12-01')
  AND customer_id NOT IN (SELECT customer_id FROM sales_order WHERE order_date >= '2025-12-01')
ORDER BY change_type, shop_name;

-- =====================================================================
-- SECTION G : MORE ADVANCED CONDITIONS
-- =====================================================================

-- Q33. Products dearer than every cotton sock
-- Question: Which products cost more than even the most expensive cotton sock?
-- Concept : > ALL (subquery) is true only if the value beats every value the subquery returns
SELECT  p.name               AS product,
        c.name               AS category,
        p.selling_price
FROM product p
JOIN category c ON c.category_id = p.category_id
WHERE p.selling_price > ALL (SELECT selling_price FROM product WHERE category_id = 1)
ORDER BY p.selling_price DESC, p.name;

-- Q34. Products with more than one supplier
-- Question: Which products can we buy from several suppliers, and how big is the price gap?
-- Concept : GROUP BY + HAVING COUNT(*) > 1 + MIN / MAX
SELECT  p.name               AS product,
        COUNT(*)                                    AS suppliers,
        MIN(ps.supply_price)                        AS cheapest,
        MAX(ps.supply_price)                        AS dearest,
        ROUND(MAX(ps.supply_price) - MIN(ps.supply_price), 2) AS price_gap
FROM product_supplier ps
JOIN product p ON p.product_id = ps.product_id
GROUP BY p.product_id, p.name
HAVING COUNT(*) > 1
ORDER BY price_gap DESC, p.name;

-- Q35. Busiest day of the week
-- Question: On which weekday do shops order the most? (shops are closed on Sunday)
-- Concept : date functions DAYNAME / DAYOFWEEK + GROUP BY on an expression
SELECT  DAYNAME(order_date)  AS weekday,
        COUNT(*)             AS orders,
        SUM(order_total)     AS revenue
FROM v_order_totals
GROUP BY DAYOFWEEK(order_date), DAYNAME(order_date)
ORDER BY DAYOFWEEK(order_date);

-- Q36. Top 3 products in each warehouse
-- Question: What are the three best sellers (by units) shipped from each warehouse?
-- Concept : ROW_NUMBER() OVER (PARTITION BY ...) in a CTE, then WHERE on its result
WITH ranked AS (
        SELECT  w.name           AS warehouse,
                p.name           AS product,
                SUM(si.quantity) AS units_sold,
                ROW_NUMBER() OVER (PARTITION BY w.warehouse_id
                                   ORDER BY SUM(si.quantity) DESC, p.name) AS rn
        FROM so_item si
        JOIN sales_order so ON so.so_id        = si.so_id
        JOIN warehouse w    ON w.warehouse_id  = so.warehouse_id
        JOIN product p      ON p.product_id    = si.product_id
        GROUP BY w.warehouse_id, w.name, p.product_id, p.name
)
SELECT  warehouse,
        rn                   AS position,
        product,
        units_sold
FROM ranked
WHERE rn <= 3                                    -- a window result cannot be used in WHERE directly
ORDER BY warehouse, rn;

-- Q37. Customers split into four equal groups by spending
-- Question: Which shops are in the top quarter of spenders?
-- Concept : NTILE(4) window function (quartiles)
SELECT  shop_name,
        SUM(order_total)     AS total_purchases,
        NTILE(4) OVER (ORDER BY SUM(order_total) DESC) AS quartile
FROM v_order_totals
GROUP BY customer_id, shop_name
ORDER BY total_purchases DESC;

-- Q38. Supplier on-time delivery, year 1 vs year 2
-- Question: Which suppliers got better or worse at delivering on time?
-- Concept : conditional aggregation with two conditions in each CASE (AND) + NULLIF
SELECT  s.name               AS supplier,
        ROUND(100 * SUM(CASE WHEN po.order_date <  '2025-12-01' AND po.received_date <= po.expected_date THEN 1 ELSE 0 END)
                  / NULLIF(SUM(CASE WHEN po.order_date <  '2025-12-01' THEN 1 ELSE 0 END), 0), 1) AS year1_on_time_pct,
        ROUND(100 * SUM(CASE WHEN po.order_date >= '2025-12-01' AND po.received_date <= po.expected_date THEN 1 ELSE 0 END)
                  / NULLIF(SUM(CASE WHEN po.order_date >= '2025-12-01' THEN 1 ELSE 0 END), 0), 1) AS year2_on_time_pct
FROM purchase_order po
JOIN supplier s ON s.supplier_id = po.supplier_id
WHERE po.status = 'RECEIVED'
GROUP BY s.supplier_id, s.name
ORDER BY s.name;

-- Q39. New product launches
-- Question: Which products were first sold after 1-Oct-2025, and are they still selling?
-- Concept : HAVING on MIN(date) - keeps only groups whose earliest row is recent
SELECT  p.name               AS product,
        MIN(so.order_date)   AS first_sold,
        MAX(so.order_date)   AS last_sold,
        SUM(si.quantity)     AS units_sold
FROM so_item si
JOIN sales_order so ON so.so_id      = si.so_id
JOIN product p      ON p.product_id  = si.product_id
GROUP BY p.product_id, p.name
HAVING MIN(so.order_date) >= '2025-10-01'
ORDER BY first_sold, p.name;
