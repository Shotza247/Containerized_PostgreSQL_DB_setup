# 02. Logical Data Model (3NF)

> **Purpose:** Defines the FutureMart OLTP logical data model in third normal form (3NF): the 13-entity ERD (Mermaid) with every column, key and relationship, plus the integrity constraints and business rules the schema must enforce. Consult this before writing or changing DDL, migrations, queries or application code that touches the database. It is derived from [`sql/migrations/001_futuremart_oltp_schema.sql`](../../sql/migrations/001_futuremart_oltp_schema.sql). It builds on [`01_conceptual_data_model.md`](01_conceptual_data_model.md) and feeds [`../04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md`](../04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md).

## Table of Contents

- [1. Relational Schema Specification](#1-relational-schema-specification)
- [2. Integrity Constraints & Business Rules](#2-integrity-constraints--business-rules)

Source of truth: [`sql/migrations/001_futuremart_oltp_schema.sql`](../../sql/migrations/001_futuremart_oltp_schema.sql) (13-entity approved ERD, Phase 2 Task 3.4).

## 1. Relational Schema Specification

```mermaid
erDiagram
    CUSTOMER {
        bigint customer_id PK
        varchar email UK
        varchar full_name
        varchar phone
        timestamptz registered_at
        timestamptz updated_at
    }
    LOYALTY_ACCOUNT {
        bigint loyalty_account_id PK
        bigint customer_id FK
        timestamptz opted_in_at
        varchar membership_status
        timestamptz updated_at
    }
    LOYALTY_TRANSACTION {
        bigint loyalty_transaction_id PK
        bigint loyalty_account_id FK
        bigint order_id FK
        integer points_delta
        varchar transaction_type
        timestamptz occurred_at
    }
    CATEGORY {
        bigint category_id PK
        varchar category_name UK
        timestamptz updated_at
    }
    PRODUCT {
        bigint product_id PK
        bigint category_id FK
        varchar sku UK
        varchar product_name
        numeric current_list_price
        boolean is_active
        timestamptz updated_at
    }
    SUPPLIER {
        bigint supplier_id PK
        varchar supplier_name
        varchar contact_email
        timestamptz updated_at
    }
    PRODUCT_SUPPLIER {
        bigint product_supplier_id PK
        bigint product_id FK
        bigint supplier_id FK
        varchar supplier_product_code
    }
    LOCATION {
        bigint location_id PK
        varchar location_name
        varchar location_type
        char country_code
        varchar timezone
        timestamptz updated_at
    }
    INVENTORY {
        bigint inventory_id PK
        bigint product_id FK
        bigint location_id FK
        integer quantity_on_hand
        integer quantity_reserved
        timestamptz updated_at
    }
    CUSTOMER_ORDER {
        bigint order_id PK
        bigint customer_id FK
        bigint origin_location_id FK
        varchar purchase_channel
        timestamptz ordered_at
        varchar order_status
        char currency_code
        timestamptz updated_at
    }
    ORDER_ITEM {
        bigint order_item_id PK
        bigint order_id FK
        bigint product_id FK
        integer quantity
        numeric unit_price_at_sale
        numeric discount_amount
    }
    PAYMENT {
        bigint payment_id PK
        bigint order_id FK
        numeric amount
        char currency_code
        varchar payment_status
        varchar payment_method
        timestamptz processed_at
        varchar provider_reference
        timestamptz updated_at
    }
    SHIPMENT {
        bigint shipment_id PK
        bigint order_id FK
        bigint dispatch_location_id FK
        varchar shipment_status
        varchar tracking_reference
        timestamptz dispatched_at
        timestamptz delivered_at
        timestamptz updated_at
    }

    CUSTOMER ||--o| LOYALTY_ACCOUNT : enrols
    LOYALTY_ACCOUNT ||--o{ LOYALTY_TRANSACTION : records
    CUSTOMER |o--o{ CUSTOMER_ORDER : places
    CUSTOMER_ORDER |o--o{ LOYALTY_TRANSACTION : earns
    LOCATION |o--o{ CUSTOMER_ORDER : originates
    CATEGORY ||--o{ PRODUCT : categorizes
    PRODUCT ||--o{ PRODUCT_SUPPLIER : supplied_via
    SUPPLIER ||--o{ PRODUCT_SUPPLIER : supplies
    PRODUCT ||--o{ INVENTORY : stocked_as
    LOCATION ||--o{ INVENTORY : stores
    CUSTOMER_ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : ordered_in
    CUSTOMER_ORDER ||--o{ PAYMENT : settles
    CUSTOMER_ORDER ||--o{ SHIPMENT : fulfilled_by
    LOCATION ||--o{ SHIPMENT : dispatches
```

---

## 2. Integrity Constraints & Business Rules
1. **Primary Keys**: `BIGINT GENERATED ALWAYS AS IDENTITY` on every table (UUIDs were considered and dropped in favour of compact, index-friendly keys).
2. **Foreign Key Integrity**: All foreign keys use the default `NO ACTION` (restrict) behaviour; no cascading deletes. Guest orders have `customer_id` NULL; web/app orders have `origin_location_id` NULL (a `STORE` order must have a location).
3. **Inventory Non-Negativity Check**:
   $$\text{quantity\_on\_hand} \ge \text{quantity\_reserved} \ge 0$$
   $$\text{quantity\_available} = \text{quantity\_on\_hand} - \text{quantity\_reserved}$$
4. **Audit Timestamps**: Mutable tables carry `updated_at TIMESTAMPTZ`, maintained by the `audit.set_updated_at()` trigger. Append-only tables (`order_item`, `loyalty_transaction`, `product_supplier`) have none.
5. **Status Domains**: Status columns are constrained by `CHECK ... IN (...)` lists (order, payment, shipment, loyalty membership and transaction types, location type, channel).
6. **Case-insensitive Email**: uniqueness enforced via unique index on `lower(email)`.
7. **Rules enforced by application/transaction workflow** (not expressible as simple constraints): an order must contain at least one item before confirmation; payment totals and currencies must reconcile with the order; stock reservations are atomic (`SELECT ... FOR UPDATE`); a loyalty award must belong to the order's customer.
