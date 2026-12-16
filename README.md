# FutureMart Containerized PostgreSQL OLTP System

Enterprise-grade, multi-schema OLTP transactional database and application layer for FutureMart, built with PostgreSQL, Docker Compose, and Python using the MVC architecture and Repository pattern.

> **Purpose:** Entry point for the FutureMart OLTP repository. Covers the architecture overview and schema layout, the directory structure, and step-by-step setup (container, Python environment, seeding, demo run, test suites), with links to the detailed documents in `project_docs/`. Start here for how to run or verify the system; use `project_docs/` for design rationale.

## Table of Contents

- [Architecture Overview](#architecture-overview)
  - [Key Architectural Characteristics](#key-architectural-characteristics)
- [Directory Structure](#directory-structure)
- [Getting Started](#getting-started)
  - [1. Prerequisites](#1-prerequisites)
  - [2. Start the PostgreSQL & Marquez Containers](#2-start-the-postgresql--marquez-containers)
  - [3. Environment & Python Setup](#3-environment--python-setup)
  - [4. Seed the Database](#4-seed-the-database)
  - [5. Run the Application Demo](#5-run-the-application-demo)
  - [6. Run the Test Suites](#6-run-the-test-suites)
- [Architecture Documentation](#architecture-documentation)

---

## Architecture Overview

The system implements the approved 13-entity relational model segregated across five domain schemas to enforce security isolation and clean domain boundaries:

```mermaid
graph TD
    subgraph Client_MVC [Application Layer - MVC & Repository Pattern]
        CTRL[Controllers<br/>Customer, Catalog, Inventory, Order]
        REPO[Repositories<br/>Party, Catalog, Inventory, Sales, Finance]
        MODELS[Domain Models<br/>Typed Dataclasses & Invariants]
        CTRL --> REPO --> MODELS
    end

    subgraph PostgreSQL_Container [Containerized PostgreSQL 16 Engine]
        SCH_PARTY[(party<br/>customer, loyalty_*)]
        SCH_CATALOG[(catalog<br/>product, category, supplier)]
        SCH_INVENTORY[(inventory<br/>location, inventory - SELECT FOR UPDATE)]
        SCH_SALES[(sales<br/>customer_order, order_item, shipment)]
        SCH_FINANCE[(finance<br/>payment)]
    end

    REPO --> SCH_PARTY
    REPO --> SCH_CATALOG
    REPO --> SCH_INVENTORY
    REPO --> SCH_SALES
    REPO --> SCH_FINANCE
```

### Key Architectural Characteristics
- **Multi-Schema Partitioning**: Domain tables organized into `party`, `catalog`, `inventory`, `sales`, and `finance`.
- **Pessimistic Concurrency Control**: Uses row-level locking (`SELECT ... FOR UPDATE` via `InventoryRepository.get_inventory_for_update`) during checkout to eliminate race conditions and stock overdrafts.
- **Atomic Transaction Boundaries**: Single-transaction checkout workflow orchestrating stock reservation $\rightarrow$ order placement $\rightarrow$ payment capture $\rightarrow$ stock fulfillment $\rightarrow$ shipment creation $\rightarrow$ loyalty point allocation.
- **Repository Pattern**: Strict encapsulation of database queries and parameterized SQL statements.

---

## Directory Structure

```
Containerized_PostgreSQL_DB_setup/
├── controllers/                  # Business logic & transaction orchestration
│   ├── catalog_controller.py
│   ├── customer_controller.py
│   ├── inventory_controller.py
│   └── order_controller.py
├── models/                       # Typed domain entities & data contracts
│   ├── catalog.py
│   ├── finance.py
│   ├── inventory.py
│   ├── party.py
│   └── sales.py
├── repositories/                 # Data access layer with parameterized SQL
│   ├── catalog_repo.py
│   ├── finance_repo.py
│   ├── inventory_repo.py
│   ├── party_repo.py
│   └── sales_repo.py
├── seed/                         # Idempotent database seeder
│   └── seed_data.py
├── sql/
│   └── migrations/               # PostgreSQL schema DDL (auto-run on init)
│       └── 001_futuremart_oltp_schema.sql
├── project_docs/                 # Comprehensive architecture & design docs
│   ├── 01_business_architecture_and_requirements/
│   ├── 02_information_and_data_architecture/
│   ├── 03_application_and_integration_architecture/
│   └── 04_technical_and_infrastructure_architecture/
├── tests/                        # Automated unit & integration tests
│   ├── FutureMart OLTP Validation Tests.sql  # Unified SQL transactional validation suite
│   ├── run_sql_tests.ps1         # Cross-platform SQL test runner (Podman/Docker)
│   ├── test_oltp_mvc.py          # MVC application & checkout workflow tests
│   └── test_seed_data.py         # DB pre-flight schema & seeder verification tests
├── utils/                        # Shared DB connection & logging utilities
│   ├── DB_SetUp.py
│   ├── config.py
│   ├── lineage.py                # OpenLineage & Marquez lineage emitter
│   └── logging_config.py
├── .env.example                  # Environment configuration template
├── AUDIT_LOG.md                  # Project development audit log
├── docker-compose.yml            # Containerized PostgreSQL service definition
├── main.py                       # Application execution entry point
├── requirements.txt              # Python dependencies
└── README.md
```

---

## Getting Started

### 1. Prerequisites
- [Docker](https://www.docker.com/) or [Podman](https://podman.io/) with Docker/Podman Compose
- Python 3.10+

### 2. Start the PostgreSQL & Marquez Containers
Start the FutureMart database and Marquez data lineage stack with Compose:

**Using Docker:**
```powershell
docker compose up -d
docker compose ps
```

**Using Podman:**
```powershell
podman compose up -d
podman ps
```

#### Service URLs & Ports
- **PostgreSQL Database**: `localhost:5432` (`futuremart_db`)
- **Marquez Web UI**: [`http://localhost:3000`](http://localhost:3000) (Interactive lineage graphs and job health)
- **Marquez API**: `http://localhost:5000` (OpenLineage endpoint: `/api/v1/lineage`)
- **Marquez Admin**: `http://localhost:5001`

#### Useful Container & Database Commands
| Action | Docker Command | Podman Command |
| :--- | :--- | :--- |
| **Interactive psql Shell** | `docker exec -it futuremart-postgres psql -U futuremart_admin -d futuremart_db` | `podman exec -it futuremart-postgres psql -U futuremart_admin -d futuremart_db` |
| **Verify Schema Tables** | `docker exec -it futuremart-postgres psql -U futuremart_admin -d futuremart_db -c "\dt (*.*)"` | `podman exec -it futuremart-postgres psql -U futuremart_admin -d futuremart_db -c "\dt (*.*)"` |
| **View Container Logs** | `docker logs -f futuremart-postgres` | `podman logs -f futuremart-postgres` |
| **View Marquez Logs** | `docker logs -f marquez-api` | `podman logs -f marquez-api` |
| **Check Health Status** | `docker exec -it futuremart-postgres pg_isready -U futuremart_admin -d futuremart_db` | `podman exec -it futuremart-postgres pg_isready -U futuremart_admin -d futuremart_db` |
| **Inspect Environment** | `docker exec -it futuremart-postgres env` | `podman exec -it futuremart-postgres env` |
| **Stop Containers** | `docker compose down` | `podman compose down` |

### 3. Environment & Python Setup
Set up your Python virtual environment and install the required dependencies:

```powershell
# Create virtual environment
python -m venv .venv

# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

*(Optional)* Copy `.env.example` to `.env` if custom connection parameters are required:
```powershell
Copy-Item .env.example .env
```

### 4. Seed the Database
Run the idempotent seeder to populate sample customers, categories, suppliers, catalog products, locations, and multi-location stock levels:

```powershell
python -m seed.seed_data
```

### 5. Run the Application Demo
Execute the main entrypoint to see the MVC controllers, inventory locking, checkout workflow, and rollback safety in action:

```powershell
python main.py
```

### 6. Run the Test Suites

#### A. Automated Python Unit & Integration Tests

Execute the Python test suite (including pre-flight schema, seeding, and MVC workflow tests):

```powershell
python -m unittest discover -s tests
```

#### B. Direct SQL Database Validation Script

Execute the comprehensive SQL integration test suite directly against the running PostgreSQL container:

**Using PowerShell Test Runner:**

```powershell
.\tests\run_sql_tests.ps1
```

**Or Executing Directly via Terminal:**

```powershell
# Run the FutureMart OLTP validation tests (rolls back automatically upon completion)
Get-Content "tests/FutureMart OLTP Validation Tests.sql" | podman exec -i futuremart-postgres psql -U futuremart_admin -d futuremart_db
```

---

## Architecture Documentation

Detailed enterprise architecture documents are located in [`project_docs/`](project_docs/README.md):

- [Business Architecture & Merger Context](project_docs/01_business_architecture_and_requirements/01_merger_context_and_business_drivers.md)
- [Business Process & Data Flow Requirements](project_docs/01_business_architecture_and_requirements/02_business_process_and_data_flow_requirements.md)
- [Conceptual Data Model](project_docs/02_information_and_data_architecture/01_conceptual_data_model.md)
- [Logical Data Model & 13-Entity ERD](project_docs/02_information_and_data_architecture/02_logical_data_model.md)
- [Source-to-Target Data Migration Mapping](project_docs/02_information_and_data_architecture/03_source_to_target_and_data_migration.md)
- [Integration & Event Flows](project_docs/03_application_and_integration_architecture/01_integration_and_event_flows.md)
- [MVC Operational Workflows & Sequence Diagrams](project_docs/03_application_and_integration_architecture/02_mvc_operational_workflows_architecture.md)
- [MVC Design Pattern Production Rationale & ADR](project_docs/03_application_and_integration_architecture/03_mvc_design_pattern_rationale.md)
- [PostgreSQL OLTP Database Architecture](project_docs/04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md)
- [Data Governance, Security & RBAC](project_docs/04_technical_and_infrastructure_architecture/02_data_governance_and_security.md)
