-- =====================================================================
--  StockSense - File 5 of 6 : 05_procedures.sql
--  STORED PROCEDURE = a named block of SQL saved in the database and
--  run with CALL.  It can take IN / OUT parameters, use variables,
--  IF / loops, and control TRANSACTIONS.
--  FUNCTION = like a procedure but RETURNS one value and can be used
--  inside a SELECT.
-- =====================================================================
USE stocksense;

DROP PROCEDURE IF EXISTS place_sales_order;
DROP PROCEDURE IF EXISTS receive_purchase_order;
DROP FUNCTION  IF EXISTS fn_profit_margin;

DELIMITER $$

-- ---------------------------------------------------------------------
-- PROCEDURE 1: place_sales_order
--   p_customer_id  : who is buying
--   p_warehouse_id : which warehouse ships it
--   p_items        : JSON array, e.g. '[{"product_id":1,"qty":5},{"product_id":4,"qty":2}]'
--   p_so_id (OUT)  : the new order number
--
-- ACID in action: the order header + ALL its lines are saved together
-- (Atomicity).  If ANY line fails (e.g. trigger 1 says "insufficient
-- stock"), the EXIT HANDLER does ROLLBACK, so no half-order remains,
-- and RESIGNAL passes the original error message up to the app.
-- ---------------------------------------------------------------------
CREATE PROCEDURE place_sales_order(
    IN  p_customer_id  INT,
    IN  p_warehouse_id INT,
    IN  p_items        JSON,
    OUT p_so_id        INT
)
BEGIN
    DECLARE i       INT DEFAULT 0;         -- loop counter
    DECLARE n       INT;                   -- number of items
    DECLARE v_pid   INT;
    DECLARE v_qty   INT;
    DECLARE v_price DECIMAL(10,2);

    -- If any SQL error happens below: undo everything, then re-raise the error
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    -- basic validation (before the transaction starts)
    IF NOT EXISTS (SELECT 1 FROM customer WHERE customer_id = p_customer_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Customer does not exist.';
    END IF;

    SET n = JSON_LENGTH(p_items);
    IF n IS NULL OR n = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'An order needs at least one item.';
    END IF;

    START TRANSACTION;

        -- 1. order header
        INSERT INTO sales_order (customer_id, warehouse_id, order_date, status)
        VALUES (p_customer_id, p_warehouse_id, CURDATE(), 'CONFIRMED');

        SET p_so_id = LAST_INSERT_ID();     -- auto-increment id just created

        -- 2. one so_item row per JSON element (triggers fire for each row)
        WHILE i < n DO
            SET v_pid = JSON_EXTRACT(p_items, CONCAT('$[', i, '].product_id'));
            SET v_qty = JSON_EXTRACT(p_items, CONCAT('$[', i, '].qty'));

            -- price is copied from the product at the moment of sale
            SELECT selling_price INTO v_price FROM product WHERE product_id = v_pid;

            INSERT INTO so_item (so_id, product_id, quantity, unit_price)
            VALUES (p_so_id, v_pid, v_qty, v_price);

            SET i = i + 1;
        END WHILE;

    COMMIT;                                  -- make it permanent (Durability)
END$$

-- ---------------------------------------------------------------------
-- PROCEDURE 2: receive_purchase_order
-- Marks a PENDING PO as RECEIVED.  The UPDATE fires trigger 3 (sets
-- received_date) and trigger 4 (adds the goods to stock + audit log).
-- ---------------------------------------------------------------------
CREATE PROCEDURE receive_purchase_order(IN p_po_id INT)
BEGIN
    DECLARE v_status VARCHAR(10);

    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    SELECT status INTO v_status FROM purchase_order WHERE po_id = p_po_id;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Purchase order not found.';
    ELSEIF v_status <> 'PENDING' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only a PENDING purchase order can be received.';
    END IF;

    START TRANSACTION;
        UPDATE purchase_order
           SET status = 'RECEIVED', received_date = CURDATE()
         WHERE po_id = p_po_id;
    COMMIT;
END$$

-- ---------------------------------------------------------------------
-- FUNCTION: fn_profit_margin(product_id)
-- Gross margin % on the current list price:
--     (selling_price - cost_price) / selling_price * 100
-- READS SQL DATA: tells MySQL the function only reads tables.
-- Usage:  SELECT name, fn_profit_margin(product_id) FROM product;
-- ---------------------------------------------------------------------
CREATE FUNCTION fn_profit_margin(p_product_id INT)
RETURNS DECIMAL(6,2)
READS SQL DATA
BEGIN
    DECLARE v_margin DECIMAL(6,2);

    SELECT ROUND((selling_price - cost_price) / selling_price * 100, 2)
      INTO v_margin
      FROM product
     WHERE product_id = p_product_id;

    RETURN v_margin;                         -- NULL if product does not exist
END$$

DELIMITER ;
