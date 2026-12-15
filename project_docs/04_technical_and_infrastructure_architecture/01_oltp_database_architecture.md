# 01. Containerized PostgreSQL OLTP Architecture

## 1. Database Deployment & Container Topology

```mermaid
graph TD
    subgraph Client_Layer [Application Clients & Workers]
        App1[Inventory Service]
        App2[Order Processing]
        App3[Customer Profile Service]
    end

    subgraph Connection_Pool [PgBouncer Connection Pooling]
        POOL[PgBouncer Container<br/>Port 6432 - Transaction Pooling Mode]
    end

    subgraph Database_Cluster [Primary Database Engine]
        PG_PRIMARY[(PostgreSQL Primary<br/>Port 5432 - WAL Archive & Replication)]
    end

    subgraph Storage_Layer [Persistent Storage]
        VOL_DATA[(Docker Volume: pgdata<br/>Local / NVMe Persistent Mount)]
        VOL_LOGS[(Docker Volume: pglogs<br/>Write-Ahead Log & Audit)]
    end

    App1 --> POOL
    App2 --> POOL
    App3 --> POOL

    POOL --> PG_PRIMARY
    PG_PRIMARY --> VOL_DATA
    PG_PRIMARY --> VOL_LOGS
```

---

## 2. Multi-Schema Enterprise Partitioning Strategy

Rather than dumping all tables into the default `public` schema, FutureMart utilizes domain-segregated schemas for security isolation, microservice ownership, and modular maintenance:

| PostgreSQL Schema | Domain / Purpose | Tables (see `sql/migrations/001_futuremart_oltp_schema.sql`) |
| :--- | :--- | :--- |
| `party` | Customer & loyalty management | `customer`, `loyalty_account`, `loyalty_transaction` |
| `catalog` | Products, categories, suppliers | `category`, `product`, `supplier`, `product_supplier` |
| `inventory` | Stock levels and location nodes | `location`, `inventory` |
| `sales` | Orders, line items, fulfilment | `customer_order`, `order_item`, `shipment` |
| `finance` | Payment records | `payment` |
| `audit` | Shared audit helpers | `set_updated_at()` trigger function (changelog tables are future work) |

The schema is created by `sql/migrations/001_futuremart_oltp_schema.sql`, mounted into `/docker-entrypoint-initdb.d` and executed automatically the first time the container starts with an empty `pgdata` volume. To re-apply after changes, remove the volume (`docker compose down -v`) or run the file manually with `psql`.

---

## 3. High-Concurrency Concurrency Control & Indexing
- **Pessimistic Row-Level Locking (`SELECT ... FOR UPDATE`)**: Used during checkout stock reservation to guarantee race-condition-free inventory allocation.
- **B-Tree Indexes**: Primary keys, foreign keys, unique business codes (`sku`, `lower(email)`).
- **Composite Unique Constraints**: `(product_id, location_id)` on `inventory.inventory`, `(product_id, supplier_id)` on `catalog.product_supplier`.
- **Partial Indexes**: High-efficiency indexes on active records (e.g., `CREATE INDEX idx_customer_order_active ON sales.customer_order (ordered_at) WHERE order_status IN ('PENDING_PAYMENT', 'PROCESSING');`).
