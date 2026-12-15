# 01. Merger Context & Business Drivers

## 1. Executive Summary & Business Context
FutureMart is the newly formed enterprise resulting from the strategic merger of two distinct retail entities:
1. **Legacy FashionMart**: A long-standing traditional brick-and-mortar retailer with extensive physical store footprint, centralized warehouse distribution, and established supply chain networks, running on legacy on-premise ERP/RDBMS stacks with batch overnight processing.
2. **TrendyThreads**: A high-growth, digital-first, cloud-native e-commerce brand with real-time web/mobile customer engagement, dynamic pricing, and event-driven microservice architectures using NoSQL and document stores.

```mermaid
graph LR
    subgraph Legacy_FashionMart [Legacy FashionMart]
        FM1[Brick-and-Mortar POS]
        FM2[Legacy ERP & DB2/Oracle]
        FM3[Nightly Batch ETL]
    end

    subgraph TrendyThreads [TrendyThreads]
        TT1[Mobile App & Web Storefront]
        TT2[Cloud-Native Microservices]
        TT3[Real-time Event Streams]
    end

    subgraph FutureMart [Target: FutureMart Enterprise]
        FM_Target[Unified Omni-Channel OLTP Core on PostgreSQL<br/>Unified Inventory, Customer 360, Real-Time Fulfillment]
    end

    Legacy_FashionMart --> FutureMart
    TrendyThreads --> FutureMart
```

## 2. Strategic Business Goals for FutureMart
- **Unified Omni-channel Customer Experience**: Single identity across web, mobile app, and physical store POS (Buy Online Pick up in Store - BOPIS, Ship from Store).
- **Real-Time Global Inventory Visibility**: Eliminate stockouts and overselling by unifying warehouse, store shelf, and in-transit inventory into a single synchronized transactional state.
- **Dynamic Pricing & Unified Product Catalog**: Single source of truth for SKUs, pricing tiers, promotions, and hierarchical category structures.
- **Operational Efficiency & Low Latency**: Replacing nightly batch reconciliations with real-time ACID-compliant OLTP transactions and streaming event distribution.

## 3. As-Is vs. To-Be Enterprise Architecture Comparison

| Architectural Dimension | Legacy FashionMart (As-Is) | TrendyThreads (As-Is) | FutureMart (To-Be Enterprise Target) |
| :--- | :--- | :--- | :--- |
| **Primary Channels** | Physical Stores, Catalogs | Web Storefront, Mobile App | Unified Omni-Channel (In-Store, Web, Mobile, B2B) |
| **Database Paradigms** | Monolithic RDBMS (Siloed per region) | Polyglot / Document NoSQL (Eventual Consistency) | Centralized ACID PostgreSQL OLTP Core + CQRS/Read Replicas |
| **Data Synchronization** | Nightly Batch Files / Stored Procedures | Event Streams / Webhooks | Hybrid: ACID OLTP for transactions + CDC & Event Streaming |
| **Customer Identification** | Store Loyalty Card # / Phone Number | OAuth / Email / Social Login | Master Customer 360 (Unified Global Customer UUID) |
| **Inventory Tracking** | Store & Warehouse level (End-of-day sync) | Virtual stock pool per web region | Real-time global inventory with reservation locking & store-level allocation |
| **Infrastructure** | On-premise bare-metal / VMs | Public Cloud Multi-tenant | Containerized, Cloud-agnostic (Docker / Kubernetes / PostgreSQL) |
