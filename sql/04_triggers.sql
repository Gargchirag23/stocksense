-- =====================================================================
--  StockSense - File 4 of 6 : 04_triggers.sql
--  A TRIGGER is code the database runs AUTOMATICALLY when a row is
--  inserted / updated / deleted in a table.  Nobody calls it directly.
--    NEW.col = value of the row being inserted/updated
--    OLD.col = value before an update/delete
--  Created AFTER the seed data, so the historical rows don't fire them.
--
--  DELIMITER: inside a trigger body we use ';' many times, so we
--  temporarily change the statement terminator to $$ .
-- =====================================================================
USE stocksense;

DROP TRIGGER IF EXISTS trg_so_item_check_stock;
DROP TRIGGER IF EXISTS trg_so_item_reduce_stock;
DROP TRIGGER IF EXISTS trg_po_before_receive;
DROP TRIGGER IF EXISTS trg_po_after_receive;

DELIMITER $$

-- ---------------------------------------------------------------------
-- TRIGGER 1 (BEFORE INSERT on so_item)
-- Blocks a sale if the warehouse does not have enough stock.
-- SIGNAL raises a custom error -> the INSERT is cancelled.
-- SQLSTATE '45000' = "user-defined exception".
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_so_item_check_stock
BEFORE INSERT ON so_item
FOR EACH ROW
BEGIN
    DECLARE v_wh        INT;
    DECLARE v_available INT;
    DECLARE v_name      VARCHAR(100);
    DECLARE v_msg       VARCHAR(255);

    -- which warehouse ships this order?
    SELECT warehouse_id INTO v_wh
      FROM sales_order WHERE so_id = NEW.so_id;

    -- how much is in that warehouse? (NULL if no stock row -> treat as 0)
    SELECT COALESCE(MAX(quantity), 0) INTO v_available
      FROM stock
     WHERE product_id = NEW.product_id AND warehouse_id = v_wh;

    IF v_available < NEW.quantity THEN
        SELECT name INTO v_name FROM product WHERE product_id = NEW.product_id;
        SET v_msg = CONCAT('Insufficient stock for "', v_name, '": available ',
                           v_available, ', requested ', NEW.quantity);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
    END IF;
END$$

-- ---------------------------------------------------------------------
-- TRIGGER 2 (AFTER INSERT on so_item)
-- After a sale line is saved: reduce stock and write the audit log.
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_so_item_reduce_stock
AFTER INSERT ON so_item
FOR EACH ROW
BEGIN
    DECLARE v_wh INT;
    SELECT warehouse_id INTO v_wh FROM sales_order WHERE so_id = NEW.so_id;

    UPDATE stock
       SET quantity = quantity - NEW.quantity
     WHERE product_id = NEW.product_id AND warehouse_id = v_wh;

    INSERT INTO stock_movement (product_id, warehouse_id, movement_type, quantity, ref_type, ref_id)
    VALUES (NEW.product_id, v_wh, 'OUT', NEW.quantity, 'SO', NEW.so_id);
END$$

-- ---------------------------------------------------------------------
-- TRIGGER 3 (BEFORE UPDATE on purchase_order)
-- Business rules when the status changes:
--   * a RECEIVED or CANCELLED PO cannot be changed again
--   * when it becomes RECEIVED, fill received_date automatically
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_po_before_receive
BEFORE UPDATE ON purchase_order
FOR EACH ROW
BEGIN
    IF OLD.status IN ('RECEIVED', 'CANCELLED') AND NEW.status <> OLD.status THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'This purchase order is already closed (received or cancelled).';
    END IF;

    IF NEW.status = 'RECEIVED' AND OLD.status = 'PENDING' AND NEW.received_date IS NULL THEN
        SET NEW.received_date = CURDATE();
    END IF;
END$$

-- ---------------------------------------------------------------------
-- TRIGGER 4 (AFTER UPDATE on purchase_order)
-- When a PO changes PENDING -> RECEIVED, add every PO line to stock.
-- INSERT ... ON DUPLICATE KEY UPDATE = "insert a new stock row, or if
-- (product, warehouse) already exists, add to its quantity" (an upsert).
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_po_after_receive
AFTER UPDATE ON purchase_order
FOR EACH ROW
BEGIN
    IF NEW.status = 'RECEIVED' AND OLD.status = 'PENDING' THEN

        INSERT INTO stock (product_id, warehouse_id, quantity)
        SELECT pi.product_id, NEW.warehouse_id, pi.quantity
          FROM po_item pi
         WHERE pi.po_id = NEW.po_id
        ON DUPLICATE KEY UPDATE quantity = stock.quantity + pi.quantity;

        INSERT INTO stock_movement (product_id, warehouse_id, movement_type, quantity, ref_type, ref_id)
        SELECT pi.product_id, NEW.warehouse_id, 'IN', pi.quantity, 'PO', NEW.po_id
          FROM po_item pi
         WHERE pi.po_id = NEW.po_id;
    END IF;
END$$

DELIMITER ;
