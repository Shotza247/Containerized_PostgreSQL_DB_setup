# 01. Integration & Event Flows Architecture

## 1. Enterprise Integration Patterns (EIP)

```mermaid
flowchart TD
    subgraph Ingestion_Layer [Ingestion & Client Channels]
        POS[Store POS Terminals]
        WEB[E-Commerce Web Application]
        MOBILE[Mobile App APIs]
        SUPP[Supplier B2B Portal]
    end

    subgraph API_Gateway [API Gateway & Ingress Layer]
        KONG[Kong / Envoy API Gateway]
    end

    subgraph Core_Services [FutureMart Core Microservices / Applications]
        ORDER_SVC[Order Service]
        INV_SVC[Inventory Service]
        CUST_SVC[Customer Service]
    end

    subgraph Transactional_DB [ACID OLTP Core]
        PG[(Containerized PostgreSQL 16+)]
    end

    subgraph Event_Stream [Event Backbone & CDC Engine]
        DEBEZIUM[Debezium CDC]
        KAFKA[[Apache Kafka Event Bus]]
    end

    subgraph Downstream_Analytics [Downstream Systems]
        DWH[(Analytical Data Warehouse / Lakehouse)]
        SEARCH[(Elasticsearch / Vector Catalog)]
        NOTIFY[Notification & Marketing Engine]
    end

    POS --> KONG
    WEB --> KONG
    MOBILE --> KONG
    SUPP --> KONG

    KONG --> ORDER_SVC
    KONG --> INV_SVC
    KONG --> CUST_SVC

    ORDER_SVC --> PG
    INV_SVC --> PG
    CUST_SVC --> PG

    PG --> DEBEZIUM
    DEBEZIUM --> KAFKA
    KAFKA --> DWH
    KAFKA --> SEARCH
    KAFKA --> NOTIFY
```

---

## 2. Synchronous vs. Asynchronous Communication Boundaries

1. **Synchronous Boundary (REST / gRPC)**:
   - Order placement, stock reservation, and payment processing demand synchronous ACID guarantees at the database level to prevent overselling and duplicate charges.
2. **Asynchronous Boundary (Event Streaming / Kafka)**:
   - Post-commit business events (e.g., `OrderPlaced`, `InventoryThresholdBreached`, `CustomerRegistered`) are published asynchronously using the **Transactional Outbox Pattern** or **Change Data Capture (CDC)** to decouple downstream consumers.
