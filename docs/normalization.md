# 2. Normalization – from one messy register to the StockSense schema

Before StockSense, imagine the owner keeping **one big Excel sheet**, the "Sales Register". We normalize it step by step and show that the result is the schema in `sql/01_schema.sql`.

## 2.1 The unnormalized table (UNF)

**SALES_REGISTER**

| order_no | order_date | shop_name | shop_city | shop_phone | items (sku : product : category : qty : price) | supplier_details |
|---|---|---|---|---|---|---|
| 101 | 03-12-2025 | Sri Lakshmi Textiles | Bengaluru | 9845011111 | CS-ANK-WHT : Cotton Ankle Socks White : Cotton Socks : 10 : 291, **WS-THM-BLK** : Thermal Socks Black : Woollen & Thermal : 6 : 699 | Tiruppur Knitwear (Tiruppur), **Ludhiana Woollen Mills (Ludhiana)** |
| 102 | 05-12-2025 | Hubballi Vastra Bhandar | Hubballi | 9448010101 | WS-THM-BLK : Thermal Socks Black : Woollen & Thermal : 8 : 699 | Ludhiana Woollen Mills (Ludhiana), Tiruppur Knitwear (Tiruppur) |
| 103 | 05-12-2025 | Sri Lakshmi Textiles | Bengaluru | 9845011111 | ST-COT-WHT : Cotton Sewing Thread White : Sewing Thread : 12 : 223 | Erode Cotton Spinners (Erode), Kolkata Thread House (Kolkata) |

Problems you can already see:
- The `items` and `supplier_details` cells hold **many values** (repeating groups), so you can't easily ask "how many Thermal Socks did we sell?".
- Shop details and product details are **typed again** on every order.

## 2.2 Anomalies

| Anomaly | Example from the register |
|---|---|
| **Insertion** | We sign up a new shop, *Panaji Kids Wear*, but it hasn't ordered yet. There is **no row to put it in** without inventing a fake order. Likewise, a new product can't be recorded until someone buys it. |
| **Update** | Sri Lakshmi Textiles changes its phone number. It appears in orders 101, 103 and 30 more rows. If we miss one, the sheet shows **two different phone numbers** for the same shop (inconsistency). |
| **Deletion** | Order 102 is the only order for Hubballi Vastra Bhandar. If we delete it (say it was cancelled), we **also lose the shop's city and phone**. |
| **Redundancy** | "Thermal Socks Black : Woollen & Thermal" and "Ludhiana Woollen Mills (Ludhiana)" are repeated in every order that contains that product. That wastes space and invites typos. |

## 2.3 Functional dependencies (FDs)

Using the attributes in the register (renaming them to atomic columns):

```
FD1  order_no              → order_date, shop_phone
FD2  shop_phone            → shop_name, shop_city          (phone identifies a shop)
FD3  sku                   → product_name, category_name, cost_price, list_price
FD4  category_name         → category_description
FD5  (order_no, sku)       → qty, unit_price               (price charged on THAT order)
FD6  supplier_gstin        → supplier_name, supplier_city
FD7  (sku, supplier_gstin) → supply_price, lead_time_days
```
In the final design we replace natural keys with surrogate keys (`customer_id`, `product_id`, `supplier_id`). The dependencies stay the same, because `phone`, `sku` and `gstin` remain UNIQUE candidate keys.

## 2.4 First Normal Form (1NF)

**Rule:** every cell holds a single (atomic) value, and there are no repeating groups.

We split the multi-valued `items` cell into one row per item, and the `supplier_details` cell into one row per supplier. Because a product's suppliers are a fact about the *product*, not the order, we pull them out right away into their own relation (otherwise 1NF would multiply every item row by its number of suppliers).

**SALES_1NF** — key = (order_no, sku)

| order_no | order_date | shop_phone | shop_name | shop_city | sku | product_name | category_name | category_desc | cost_price | qty | unit_price |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 101 | 03-12-2025 | 9845011111 | Sri Lakshmi Textiles | Bengaluru | CS-ANK-WHT | Cotton Ankle Socks White | Cotton Socks | Everyday cotton… | 240 | 10 | 291 |
| 101 | 03-12-2025 | 9845011111 | Sri Lakshmi Textiles | Bengaluru | WS-THM-BLK | Thermal Socks Black | Woollen & Thermal | Winter wear… | 540 | 6 | 699 |
| 102 | 05-12-2025 | 9448010101 | Hubballi Vastra Bhandar | Hubballi | WS-THM-BLK | Thermal Socks Black | Woollen & Thermal | Winter wear… | 540 | 8 | 699 |
| 103 | 05-12-2025 | 9845011111 | Sri Lakshmi Textiles | Bengaluru | ST-COT-WHT | Cotton Sewing Thread White | Sewing Thread | Cotton sewing… | 180 | 12 | 223 |

**PRODUCT_SUPPLIER_1NF** — key = (sku, supplier_gstin)

| sku | supplier_gstin | supplier_name | supplier_city | supply_price | lead_time_days |
|---|---|---|---|---|---|
| WS-THM-BLK | 03AACFL7788M1ZQ | Ludhiana Woollen Mills | Ludhiana | 540.00 | 10 |
| WS-THM-BLK | 33AABCT4521K1Z8 | Tiruppur Knitwear Exports | Tiruppur | 572.40 | 5 |
| ST-COT-WHT | 33AAECE6612H1Z4 | Erode Cotton Spinners | Erode | 180.00 | 6 |

Now every cell is atomic, so this is 1NF ✔. But the anomalies remain: shop and product details still repeat.

## 2.5 Second Normal Form (2NF)

**Rule:** 1NF **and** no *partial dependency*, meaning no non-key attribute may depend on only *part* of a composite key.

In SALES_1NF the key is **(order_no, sku)**:
- `order_date, shop_phone, shop_name, shop_city` depend only on **order_no**. That's a partial dependency (FD1, FD2).
- `product_name, category_name, category_desc, cost_price` depend only on **sku**. That's a partial dependency (FD3).
- Only `qty, unit_price` depend on the **whole** key (FD5).

In PRODUCT_SUPPLIER_1NF the key is **(sku, supplier_gstin)**:
- `supplier_name, supplier_city` depend only on **supplier_gstin**. That's a partial dependency (FD6).

**Decompose:**

| Table | Key | Attributes |
|---|---|---|
| ORDER_2NF | order_no | order_date, shop_phone, shop_name, shop_city |
| PRODUCT_2NF | sku | product_name, category_name, category_desc, cost_price, list_price |
| ORDER_ITEM_2NF | (order_no, sku) | qty, unit_price |
| SUPPLIER_2NF | supplier_gstin | supplier_name, supplier_city |
| PRODUCT_SUPPLIER_2NF | (sku, supplier_gstin) | supply_price, lead_time_days |

ORDER_2NF:

| order_no | order_date | shop_phone | shop_name | shop_city |
|---|---|---|---|---|
| 101 | 03-12-2025 | 9845011111 | Sri Lakshmi Textiles | Bengaluru |
| 102 | 05-12-2025 | 9448010101 | Hubballi Vastra Bhandar | Hubballi |
| 103 | 05-12-2025 | 9845011111 | Sri Lakshmi Textiles | Bengaluru |

All tables with a single-column key are automatically in 2NF. ✔
The product-update anomaly is gone, because a product's name is stored once. But **shop details still repeat** in ORDER_2NF (orders 101 and 103).

## 2.6 Third Normal Form (3NF)

**Rule:** 2NF **and** no *transitive dependency*, meaning a non-key attribute must not depend on another non-key attribute.

- ORDER_2NF: `order_no → shop_phone → shop_name, shop_city`. That's transitive (FD1 + FD2).
- PRODUCT_2NF: `sku → category_name → category_desc`. That's transitive (FD3 + FD4).

**Decompose (and add surrogate keys):**

| 3NF table | Key | Attributes | = table in schema.sql |
|---|---|---|---|
| CUSTOMER | customer_id (phone UNIQUE) | shop_name, owner_name, city, state, phone, gstin, credit_limit | `customer` |
| SALES_ORDER | so_id | *customer_id*, *warehouse_id*, order_date, status | `sales_order` |
| SO_ITEM | (so_id, product_id) | quantity, unit_price | `so_item` |
| CATEGORY | category_id (name UNIQUE) | name, description | `category` |
| PRODUCT | product_id (sku UNIQUE) | sku, name, *category_id*, unit, cost_price, selling_price, reorder_level | `product` |
| SUPPLIER | supplier_id (gstin UNIQUE) | name, gstin, city, state, phone, email | `supplier` |
| PRODUCT_SUPPLIER | (product_id, supplier_id) | supply_price, lead_time_days | `product_supplier` |

CUSTOMER (3NF):

| customer_id | shop_name | city | phone |
|---|---|---|---|
| 1 | Sri Lakshmi Textiles | Bengaluru | 9845011111 |
| 10 | Hubballi Vastra Bhandar | Hubballi | 9448010101 |

SALES_ORDER (3NF):

| so_id | customer_id | order_date |
|---|---|---|
| 101 | 1 | 2025-12-03 |
| 102 | 10 | 2025-12-05 |
| 103 | 1 | 2025-12-05 |

Now every non-key attribute depends on **"the key, the whole key, and nothing but the key."** ✔

**All three anomalies are fixed:**
- *Insert:* a new shop is a row in CUSTOMER with no orders needed.
- *Update:* a phone number is stored once, in CUSTOMER.
- *Delete:* deleting an order removes rows from SALES_ORDER/SO_ITEM only, and the shop survives.

## 2.7 BCNF check

**Rule:** for every non-trivial FD X → Y, X must be a **superkey**.

| Table | FDs that hold | Is every determinant a superkey? |
|---|---|---|
| category | category_id → all; name → all | ✔ both are keys (name is UNIQUE) |
| product | product_id → all; sku → all | ✔ both are keys |
| supplier | supplier_id → all; gstin → all | ✔ |
| customer | customer_id → all; phone → all; gstin → all (when not NULL) | ✔ |
| product_supplier | (product_id, supplier_id) → supply_price, lead_time_days | ✔ |
| sales_order / so_item / purchase_order / po_item | only the key determines the rest | ✔ |
| stock | (product_id, warehouse_id) → quantity, last_updated | ✔ |
| warehouse | warehouse_id → all; name → all | ✔ |

There is no FD whose left side is a non-key, so **every table is in BCNF**.

Questions examiners like to ask:
- *"Doesn't `city → state` break 3NF in CUSTOMER?"* Strictly speaking, a city name does not determine a state in India (there are two "Aurangabad"s, for example), so this is not a true FD, and we keep it simple. If it were, we would make a CITY(city, state) table.
- *"Isn't `so_item.unit_price` redundant with `product.selling_price`?"* No. They are different facts: the price **charged on that order** vs the **current list price**. They really do differ in our data after the 1-Jul-2026 price change.
- *"Where is the order total?"* It is derived data, so it is not stored. It is computed in the view `v_order_totals`.

## 2.8 The operational tables added on top

The register only covered sales. The full business also needs:

| Table | Why | Normal form |
|---|---|---|
| warehouse | where stock is kept | BCNF |
| stock (product_id, warehouse_id, quantity) | M:N Product × Warehouse; quantity depends on both | BCNF |
| purchase_order / po_item | buying side, mirrors sales_order / so_item | BCNF |
| stock_movement | audit log; each row is a single event identified by movement_id | BCNF |

## 2.9 Final result = `sql/01_schema.sql`

| Normalization result | schema.sql table | Key in schema.sql |
|---|---|---|
| CATEGORY | `category` | PK category_id, UNIQUE name |
| PRODUCT | `product` | PK product_id, UNIQUE sku, FK category_id |
| SUPPLIER | `supplier` | PK supplier_id, UNIQUE gstin |
| PRODUCT_SUPPLIER | `product_supplier` | PK (product_id, supplier_id) |
| CUSTOMER | `customer` | PK customer_id, UNIQUE phone, UNIQUE gstin |
| SALES_ORDER | `sales_order` | PK so_id, FK customer_id, FK warehouse_id |
| SO_ITEM | `so_item` | PK (so_id, product_id) |
| (added) WAREHOUSE | `warehouse` | PK warehouse_id |
| (added) STOCK | `stock` | PK (product_id, warehouse_id) |
| (added) PURCHASE_ORDER / PO_ITEM | `purchase_order`, `po_item` | PK po_id / (po_id, product_id) |
| (added) STOCK_MOVEMENT | `stock_movement` | PK movement_id, FK (product_id, warehouse_id) |

You can check this live with `SHOW CREATE TABLE so_item;` in MySQL.
