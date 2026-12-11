# 1. ER Model – StockSense

StockSense models a small wholesale business in Bengaluru that buys **socks and threads** from manufacturers (suppliers), stores them in **4 warehouses**, and sells them to **retail shops** (customers).

## 1.1 Entities

| Entity | Type | Primary key | Description |
|---|---|---|---|
| CATEGORY | Strong | category_id | Product group (Cotton Socks, Sewing Thread …) |
| PRODUCT | Strong | product_id | An item we sell; `sku` is also a candidate key |
| SUPPLIER | Strong | supplier_id | A manufacturer we buy from; `gstin` is a candidate key |
| WAREHOUSE | Strong | warehouse_id | A storage location |
| CUSTOMER | Strong | customer_id | A retail shop that buys from us |
| PURCHASE_ORDER | Strong | po_id | Our order *to* a supplier |
| SALES_ORDER | Strong | so_id | A shop's order *to* us |
| PO_ITEM | Weak (owner: PURCHASE_ORDER) | (po_id, product_id) | One line of a PO |
| SO_ITEM | Weak (owner: SALES_ORDER) | (so_id, product_id) | One line of a sales order |
| PRODUCT_SUPPLIER | Associative (M:N) | (product_id, supplier_id) | Who supplies what, at what price |
| STOCK | Associative (M:N) | (product_id, warehouse_id) | Quantity of a product in a warehouse |
| STOCK_MOVEMENT | Strong (audit log) | movement_id | Every IN / OUT of stock |

## 1.2 ER Diagram (Mermaid)

> Renders automatically on GitHub / VS Code (Markdown Preview Mermaid Support) / mermaid.live.
> Crow's-foot notation: `||` = exactly one, `o|` = zero or one, `|{` = one or many, `o{` = zero or many.
> The side nearest an entity shows **how many of that entity** take part. `o` = optional (partial participation), `|` = mandatory (total participation).
>
> A rendered PNG of this diagram is at [screenshots/00_er_diagram.png](screenshots/00_er_diagram.png), ready to paste into the report.

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : "has"
    PRODUCT ||--o{ PRODUCT_SUPPLIER : "is supplied via"
    SUPPLIER ||--o{ PRODUCT_SUPPLIER : "supplies"
    PRODUCT ||--o{ STOCK : "is stocked as"
    WAREHOUSE ||--o{ STOCK : "holds"
    STOCK ||--o{ STOCK_MOVEMENT : "is logged in"
    SUPPLIER ||--o{ PURCHASE_ORDER : "receives"
    WAREHOUSE ||--o{ PURCHASE_ORDER : "is delivered"
    PURCHASE_ORDER ||--|{ PO_ITEM : "contains"
    PRODUCT ||--o{ PO_ITEM : "is ordered in"
    CUSTOMER ||--o{ SALES_ORDER : "places"
    WAREHOUSE ||--o{ SALES_ORDER : "ships"
    SALES_ORDER ||--|{ SO_ITEM : "contains"
    PRODUCT ||--o{ SO_ITEM : "is sold in"

    CATEGORY {
        int category_id PK
        varchar name UK
        varchar description
    }
    PRODUCT {
        int product_id PK
        varchar sku UK
        varchar name
        int category_id FK
        varchar unit
        decimal cost_price
        decimal selling_price
        int reorder_level
        boolean is_active
    }
    SUPPLIER {
        int supplier_id PK
        varchar name
        char gstin UK
        varchar city
        varchar state
        varchar phone
        varchar email
    }
    PRODUCT_SUPPLIER {
        int product_id PK,FK
        int supplier_id PK,FK
        decimal supply_price
        int lead_time_days
    }
    WAREHOUSE {
        int warehouse_id PK
        varchar name UK
        varchar city
        int capacity
    }
    STOCK {
        int product_id PK,FK
        int warehouse_id PK,FK
        int quantity
        datetime last_updated
    }
    CUSTOMER {
        int customer_id PK
        varchar shop_name
        varchar owner_name
        char gstin UK "nullable"
        varchar city
        varchar state
        varchar phone UK
        decimal credit_limit
    }
    PURCHASE_ORDER {
        int po_id PK
        int supplier_id FK
        int warehouse_id FK
        date order_date
        date expected_date
        date received_date "NULL until received"
        varchar status "PENDING/RECEIVED/CANCELLED"
    }
    PO_ITEM {
        int po_id PK,FK
        int product_id PK,FK
        int quantity
        decimal unit_cost
    }
    SALES_ORDER {
        int so_id PK
        int customer_id FK
        int warehouse_id FK
        date order_date
        varchar status "CONFIRMED/DELIVERED"
    }
    SO_ITEM {
        int so_id PK,FK
        int product_id PK,FK
        int quantity
        decimal unit_price "price at time of sale"
    }
    STOCK_MOVEMENT {
        int movement_id PK
        int product_id FK
        int warehouse_id FK
        varchar movement_type "IN/OUT"
        int quantity
        varchar ref_type "OPENING/PO/SO"
        int ref_id
        datetime moved_at
    }
```

## 1.3 Relationships, cardinality and participation

| # | Relationship | Cardinality | Participation | Read as |
|---|---|---|---|---|
| R1 | CATEGORY – has – PRODUCT | 1 : N | Product **total**, Category partial | Every product belongs to exactly one category; a category may have 0..many products |
| R2 | PRODUCT – supplied by – SUPPLIER | **M : N** | both partial | A product can come from many suppliers; a supplier supplies many products |
| R3 | PRODUCT – stored in – WAREHOUSE | **M : N** | both partial | A product sits in many warehouses; a warehouse holds many products |
| R4 | SUPPLIER – receives – PURCHASE_ORDER | 1 : N | PO **total** | Every PO is addressed to exactly one supplier |
| R5 | WAREHOUSE – receives – PURCHASE_ORDER | 1 : N | PO **total** | Every PO is delivered into one warehouse |
| R6 | PURCHASE_ORDER – contains – PRODUCT | **M : N** | PO **total** (≥1 line) | A PO has many products; a product appears in many POs |
| R7 | CUSTOMER – places – SALES_ORDER | 1 : N | SO **total**, Customer partial | Every order belongs to one shop; a new shop may have no orders yet |
| R8 | WAREHOUSE – ships – SALES_ORDER | 1 : N | SO **total** | Each order ships from one warehouse |
| R9 | SALES_ORDER – contains – PRODUCT | **M : N** | SO **total** (≥1 line) | An order has many products; a product is sold in many orders |
| R10 | STOCK – logged in – STOCK_MOVEMENT | 1 : N | Movement **total** | Each movement changes exactly one stock row |

**Relationship attributes:** in R2 `supply_price` and `lead_time_days` depend on *both* the product and the supplier, so they belong to the relationship, not to either entity. In the same way, `quantity` in R3, and `quantity` with `unit_price`/`unit_cost` in R6 and R9, belong to their relationships.

**Weak entities:** PO_ITEM and SO_ITEM have no meaning without their parent order. Their key is borrowed from the owner (`po_id` / `so_id`) plus `product_id`, and deleting the order deletes its lines (`ON DELETE CASCADE`).

## 1.4 Mapping ER → Relational tables

The standard mapping rules and how we applied them:

| ER construct | Mapping rule | Result in `01_schema.sql` |
|---|---|---|
| Strong entity | One table; key attribute becomes PRIMARY KEY | `category`, `product`, `supplier`, `warehouse`, `customer`, `purchase_order`, `sales_order`, `stock_movement` |
| 1 : N relationship | Put the PK of the "1" side as a **foreign key** in the "N" side. No new table | `product.category_id`, `purchase_order.supplier_id`, `purchase_order.warehouse_id`, `sales_order.customer_id`, `sales_order.warehouse_id` |
| Total participation on the N side | The FK is `NOT NULL` | e.g. `product.category_id INT NOT NULL` |
| **M : N relationship** | **New junction table.** PK = (PK of side A, PK of side B), both are FKs. Relationship attributes become columns | `product_supplier(product_id, supplier_id, supply_price, lead_time_days)`, `stock(product_id, warehouse_id, quantity)` |
| Weak entity | Table whose PK = owner's PK + partial key; FK to owner with `ON DELETE CASCADE` | `po_item(po_id, product_id, …)`, `so_item(so_id, product_id, …)` |
| Derived attribute | **Not stored**; calculated by a view | Order total → `v_order_totals`; stock value → `v_current_stock` |
| Multivalued attribute | Separate table (none needed here; "items of an order" is handled by SO_ITEM) | — |

### Worked example: how the M:N "Product supplied by Supplier" becomes a table

```
PRODUCT (product_id, …)            SUPPLIER (supplier_id, …)
        \                                  /
         \_______ supplied by (M:N) ______/
                   supply_price, lead_time_days
```
We **cannot** put `supplier_id` in PRODUCT, because a product has *many* suppliers and the column would need many values (that breaks 1NF). We also cannot put `product_id` in SUPPLIER for the same reason. So we create:

```sql
CREATE TABLE product_supplier (
    product_id     INT NOT NULL,          -- FK -> product
    supplier_id    INT NOT NULL,          -- FK -> supplier
    supply_price   DECIMAL(10,2) NOT NULL,
    lead_time_days INT NOT NULL,
    PRIMARY KEY (product_id, supplier_id) -- one row per pair
);
```
Each row is one "product–supplier" pair. For example, *Thermal Socks Black* has two rows, one for Ludhiana Woollen Mills (₹540, 10 days) and one for Tiruppur Knitwear (₹572.40, 5 days). Query **Q06** lists this table, and `v_low_stock` uses it to pick the cheapest supplier.

### Final relational schema (PK underlined as **bold**, FK in *italics*)

- category(**category_id**, name, description)
- product(**product_id**, sku, name, *category_id*, unit, cost_price, selling_price, reorder_level, is_active)
- supplier(**supplier_id**, name, gstin, city, state, phone, email)
- product_supplier(***product_id***, ***supplier_id***, supply_price, lead_time_days)
- warehouse(**warehouse_id**, name, city, capacity)
- stock(***product_id***, ***warehouse_id***, quantity, last_updated)
- customer(**customer_id**, shop_name, owner_name, gstin, city, state, phone, credit_limit)
- purchase_order(**po_id**, *supplier_id*, *warehouse_id*, order_date, expected_date, received_date, status)
- po_item(***po_id***, ***product_id***, quantity, unit_cost)
- sales_order(**so_id**, *customer_id*, *warehouse_id*, order_date, status)
- so_item(***so_id***, ***product_id***, quantity, unit_price)
- stock_movement(**movement_id**, *product_id*, *warehouse_id*, movement_type, quantity, ref_type, ref_id, moved_at)

### Design decisions worth mentioning in the viva
1. **`unit_price` is stored in SO_ITEM** even though PRODUCT has `selling_price`. This is *not* redundancy: the price at the time of sale is a separate fact. Our data has a 3% price rise on 1-Jul-2026, so old orders keep their old price.
2. **No `total_amount` in SALES_ORDER.** It is derived (`SUM(quantity × unit_price)`), so storing it could become inconsistent. `v_order_totals` computes it instead.
3. **STOCK_MOVEMENT has a composite FK** `(product_id, warehouse_id) → stock`, so a movement can only refer to a stock row that exists.
4. **`stock_movement.ref_id`** points to either a PO or an SO depending on `ref_type` (a *polymorphic* reference). For that reason it is not a declared FK, which is a deliberate trade-off for a simple audit log.
