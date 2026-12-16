# 02. Data Governance, Security & Lineage Monitoring

> **Purpose:** Defines the data security policies (RBAC, PII tokenization, encryption), regulatory compliance, and **OpenLineage / Marquez** data lineage tracing and governance architecture for FutureMart.

---

## 1. Security Architecture & Access Control (RBAC)

FutureMart enforces the Principle of Least Privilege across all database users and applications:

```mermaid
graph TD
    ADMIN["Role: db_admin<br/>DDL, Schema Migration, User Management"]
    SVC_RW["Role: app_service_rw<br/>DML: SELECT, INSERT, UPDATE, DELETE on domain schemas"]
    REPORT_RO["Role: analytics_ro<br/>DML: SELECT only, filtered / masked views"]
    AUDIT_APP["Role: audit_writer<br/>INSERT-only on audit.audit_log_entries"]

    ADMIN --> SCHEMAS[("All FutureMart Schemas")]
    SVC_RW --> DOMAIN_SCHEMAS[("party, catalog, inventory, sales, finance")]
    REPORT_RO --> DOMAIN_SCHEMAS
    AUDIT_APP --> AUDIT_SCHEMA[("audit schema")]
```

---

## 2. Regulatory Compliance & PII Protection
1. **PII Classification**: Customer personal identifying details (SSN/ID, exact birth dates, plaintext credit cards) are strictly prohibited from raw table storage.
2. **Payment Tokenization**: Credit card data is handled exclusively via PCI-DSS Level 1 compliant gateway tokens (`provider_reference`).
3. **Column-Level Encryption**: Sensitive contact details (e.g., customer mobile numbers, unlisted addresses) are protected at rest.
4. **Data Retention & Right-to-be-Forgotten**: Soft-deletes and anonymization sanitize customer records upon GDPR/POPIA deletion requests without breaking historical financial integrity.

---

## 3. Data Lineage, Tracing & Monitoring with Marquez & OpenLineage

FutureMart integrates **Marquez** (the reference implementation of the **OpenLineage** standard) from Day 1 to establish end-to-end data provenance, automated metadata collection, and pipeline observability.

```mermaid
flowchart TD
    subgraph Operational_Core [FutureMart OLTP Core & Pipelines]
        SEEDER["seed_data.py<br/>Job: seed_futuremart_oltp_data"]
        CHECKOUT["OrderController.checkout()<br/>Job: process_customer_checkout"]
        CDC_JOB["Future CDC / Outbox Streamer<br/>Job: cdc_order_events_stream"]
    end

    subgraph OpenLineage_Emitter [Application Lineage Layer]
        EMITTER["utils/lineage.py<br/>OpenLineage Standard Event Producer"]
        SEEDER -->|START / COMPLETE / FAIL| EMITTER
        CHECKOUT -->|START / COMPLETE / FAIL| EMITTER
        CDC_JOB -->|START / COMPLETE / FAIL| EMITTER
    end

    subgraph Marquez_Stack [Marquez Data Lineage Ecosystem]
        MARQUEZ_API["Marquez API Server<br/>(Port 5000 / 5001)<br/>/api/v1/lineage"]
        MARQUEZ_DB[("Marquez Metadata DB<br/>(PostgreSQL 15)<br/>Datasets, Jobs, Runs, Facets")]
        MARQUEZ_WEB["Marquez Web UI<br/>(Port 3000)<br/>Lineage Graph & Health Monitor"]

        EMITTER -->|HTTP POST JSON| MARQUEZ_API
        MARQUEZ_API <--> MARQUEZ_DB
        MARQUEZ_WEB <--> MARQUEZ_API
    end

    subgraph Governed_Lineage_Graph [Governed Lineage Relationships]
        DS_IN1[("catalog.product")]
        DS_IN2[("inventory.inventory")]
        JOB_CK["Job: process_customer_checkout"]
        DS_OUT1[("sales.customer_order")]
        DS_OUT2[("sales.order_item")]
        DS_OUT3[("finance.payment")]
        DS_OUT4[("sales.shipment")]
        DS_OUT5[("party.loyalty_transaction")]

        DS_IN1 & DS_IN2 --> JOB_CK
        JOB_CK --> DS_OUT1 & DS_OUT2 & DS_OUT3 & DS_OUT4 & DS_OUT5
    end
```

### 3.1 Lineage Event Model & Facets
All operational workflows emit OpenLineage events following the `https://openlineage.io/spec/1-0-5/OpenLineage.json` standard:

- **Run Events**: Lifecycle events (`START`, `COMPLETE`, `FAIL`) with UTC timestamps and unique UUIDs (`runId`).
- **Job Identifiers**: Namespace (`futuremart_oltp`) and hierarchical job names (e.g. `process_customer_checkout`).
- **Dataset Facets**: Table names with schema facets (column names, types) and documentation facets.
- **Error Facets**: When an atomic transaction fails or rolls back, a `FAIL` event is logged to Marquez with full exception details and stack tracing.

### 3.2 Service Configuration & Access

| Service | Container Name | Port Mapping | Description |
| :--- | :--- | :--- | :--- |
| **Marquez Web UI** | `marquez-web` | `http://localhost:3000` | Interactive web dashboard for exploring data lineage graphs, dataset dependencies, and job run histories. |
| **Marquez API** | `marquez-api` | `http://localhost:5000` | REST API for OpenLineage ingestion and lineage queries. |
| **Marquez Admin** | `marquez-api` | `http://localhost:5001` | Marquez Dropwizard admin / metrics interface. |
| **Marquez DB** | `marquez-db` | `5433:5432` | Dedicated PostgreSQL 15 metadata repository for lineage storage. |

### 3.3 Incremental Governance Roadmap
1. **Phase 1 (Current)**: Direct OLTP transaction instrumentation in seeder and checkout controllers.
2. **Phase 2 (Streaming / CDC)**: Outbox event lineage tracing capturing events moving from PostgreSQL to Apache Kafka topics.
3. **Phase 3 (Analytics / ETL)**: Lineage tracing for batch ETL/ELT pipelines loading from Kafka/OLTP into analytical data lakehouse tables.
