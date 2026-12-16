# FutureMart Enterprise Data Architecture (EDA)
## Deliverables Flow & Architecture Overview

```mermaid
flowchart TD
    subgraph Merging_Entities [Source Architectures & Merger]
        A[Legacy FashionMart<br/>• Monolithic ERP / Siloed RDBMS<br/>• Brick-and-Mortar Focus<br/>• Daily Batch ETL]
        B[TrendyThreads<br/>• Cloud-Native / Microservices<br/>• Digital / E-Commerce Only<br/>• Event-Driven / JSON NoSQL]
    end

    subgraph Phase_1 [01. Business Architecture & Requirements]
        C[Business Process & Data Flow Analysis<br/>• Unified Omni-channel Retail<br/>• Real-time Inventory Visibility<br/>• Single Customer View]
    end

    subgraph Phase_2 [02. Information & Data Architecture]
        D[Conceptual Data Model<br/>Customer | Product | Inventory | Order | Fulfillment | Payment]
        E[Logical Data Model<br/>3NF Entities, Cardinality, Data Dictionaries, Domain Constraints]
        F[Source-to-Target & Data Harmonization<br/>Legacy Cleansing, Deduplication, Mapping Rules]
    end

    subgraph Phase_3 [03. Integration & Application Architecture]
        G[Integration Strategy<br/>• Real-time Change Data Capture (CDC)<br/>• Kafka / Event Streams for Async Events<br/>• Synchronous REST/gRPC for Core OLTP]
    end

    subgraph Phase_4 [04. Technical & Database Architecture]
        H[Containerized PostgreSQL OLTP Database<br/>• Multi-schema Enterprise Design<br/>• Connection Pooling (PgBouncer)<br/>• Persistent Volumes, WAL, Partitioning]
    end

    subgraph Phase_5 [05. Governance, Security & Quality]
        I[Data Governance & Compliance<br/>• Role-Based Access Control (RBAC)<br/>• PII & Payment Tokenization (PCI-DSS)<br/>• Audit Logging & Lineage Tracking]
    end

    A --> C
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    E --> H
    G --> H
    H --> I
```

---

## Directory Navigation

- [`01_business_architecture_and_requirements/`](./01_business_architecture_and_requirements/01_merger_context_and_business_drivers.md)
  - `01_merger_context_and_business_drivers.md`: Executive summary of merger context, strategic imperatives, and legacy vs modern trade-offs.
  - `02_business_process_and_data_flow_requirements.md`: End-to-end data flow requirements for Order-to-Cash, Procure-to-Pay, and Inventory.
- [`02_information_and_data_architecture/`](./02_information_and_data_architecture/01_conceptual_data_model.md)
  - `01_conceptual_data_model.md`: Domain boundaries and enterprise conceptual entities.
  - `02_logical_data_model.md`: Entity-Relationship specification in 3NF with key constraints.
  - `03_source_to_target_and_data_migration.md`: Field-level transformation and harmonization mapping.
- [`03_application_and_integration_architecture/`](./03_application_and_integration_architecture/01_integration_and_event_flows.md)
  - `01_integration_and_event_flows.md`: Synchronous vs asynchronous messaging and integration architecture.
  - `02_mvc_operational_workflows_architecture.md`: MVC layered topology and sequence diagrams for customer onboarding, stock allocation, and atomic checkout.
  - `03_mvc_design_pattern_rationale.md`: Production rationale, separation of concerns, transaction boundaries, and comparative architectural analysis for MVC.
- [`04_technical_and_infrastructure_architecture/`](./04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md)
  - `01_oltp_database_architecture.md`: Containerized PostgreSQL setup, schema segregation, indexing, and storage.
  - `02_data_governance_and_security.md`: Data classification, RBAC policies, and auditability.
