# 03. MVC Design Pattern Rationale & Production Architecture

> **Purpose:** Articulates the architectural decision records (ADR) and engineering rationale for adopting the **Model-View-Controller (MVC)** design pattern and **Repository Pattern** for the FutureMart containerized PostgreSQL OLTP system.

---

## 1. Executive Summary & Architectural Motivation

FutureMart’s OLTP core manages high-concurrency retail transactions across web storefronts, mobile apps, and physical store POS terminals. Prior to this design, monolithic scripts coupled database queries, inventory updates, and business validation into unmaintainable procedural routines.

We selected **MVC combined with the Repository Pattern** as the core software architecture to achieve:
1. **Strict Separation of Concerns (SoC)** across data structures, business orchestration, and presentation.
2. **Explicit ACID Transactional Boundaries** to prevent race conditions and inventory overselling.
3. **High Testability** enabling rapid mock and unit test execution without mandatory database overhead.
4. **Channel-Agnostic Reusability** allowing the same business logic to power CLI tools, REST APIs, or event handlers.

```mermaid
graph LR
    subgraph View_Layer [Presentation / Delivery Layer]
        CLI[main.py CLI / Demo]
        API[Future REST / gRPC Ingress]
        POS[Store POS Integration]
    end

    subgraph Controller_Layer [Controller / Business Orchestration]
        CTRL[OrderController / CustomerController<br/>• Transaction Boundaries<br/>• Business Rules & Invariants<br/>• Workflow Coordination]
    end

    subgraph Model_Repo_Layer [Model & Repository Layer]
        REPO[Repositories<br/>• Parameterized SQL<br/>• Row-Level Locking]
        MODEL[Domain Models<br/>• Typed Data Contracts<br/>• Calculated Invariants]
    end

    subgraph Database_Layer [PostgreSQL 16 Engine]
        DB[(Multi-Schema Database<br/>party, catalog, inventory, sales, finance)]
    end

    CLI & API & POS -->|1. Request / Action| CTRL
    CTRL -->|2. Orchestrates Queries & Locks| REPO
    REPO -->|3. Maps Rows to Entities| MODEL
    MODEL -->|4. Domain State| CTRL
    REPO <-->|5. SQL & Row Locks| DB
    CTRL -->|6. Result Payload| CLI & API & POS
```

---

## 2. Deep Dive: Why MVC is a Resilient Production Pattern

### 2.1 Strict Separation of Concerns (SoC)
In enterprise production systems, code rot occurs when SQL statements, validation rules, and output formatting are intermingled. MVC decouples the system into distinct single-responsibility layers:
- **Domain Models ([`models/`](../../models/__init__.py))**: Pure, typed Python dataclasses representing business entities and invariants (e.g. `available_quantity = quantity_on_hand - quantity_reserved`). Models remain completely decoupled from database drivers and presentation formatting.
- **Repositories ([`repositories/`](../../repositories/__init__.py))**: Encapsulate SQL execution, query parameterization, and schema mappings.
- **Controllers ([`controllers/`](../../controllers/__init__.py))**: Orchestrate multi-step business transactions, validate business constraints, and control database commit/rollback boundaries.
- **Presentation / View Layer ([`main.py`](../../main.py))**: Handles output formatting (CLI tables, JSON payloads, or HTTP responses) without executing business rules or direct SQL.

### 2.2 Isolated Transaction Boundaries & ACID Concurrency Control
Production OLTP systems require bulletproof concurrency management under high traffic (e.g., flash sales or peak in-store shopping). MVC places transaction boundaries explicitly within the controller:
- **Pessimistic Row Locking (`SELECT ... FOR UPDATE`)**: In [`OrderController.checkout()`](../../controllers/order_controller.py), the controller requests row locks from [`InventoryRepository.get_inventory_for_update()`](../../repositories/inventory_repo.py) before modifying state.
- **Atomic Rollback**: If any operation in the checkout sequence fails (e.g., payment failure or insufficient stock), the controller issues an immediate `connection.rollback()`, ensuring zero database corruption or orphan records.

### 2.3 Independent Testability & Mockability
A major production risk is slow or fragile test suites that require a live database container for every simple assertion. With MVC and Repository decoupling:
- **Unit Testing Without Database Latency**: Controllers and models are validated using lightweight mock connections and cursors, executing in milliseconds (e.g., [`tests/test_oltp_mvc.py`](../../tests/test_oltp_mvc.py) completes in $<0.01\text{s}$).
- **Isolated Integration Testing**: Database constraints, triggers, and SQL syntax are tested independently in dedicated integration suites ([`tests/test_seed_data.py`](../../tests/test_seed_data.py)).

### 2.4 Multi-Channel Reusability (Omni-Channel Support)
FutureMart operates across multiple physical and digital sales channels:
- The core checkout logic in `OrderController` is identical whether called from an in-store POS barcode scan, a mobile app API route, a web checkout button, or an administrative CLI runner.
- New presentation channels can be attached without rewriting or duplicating business validation rules.

### 2.5 Parallel Engineering & Domain Decoupling
MVC establishes clear boundaries that accelerate team velocity:
- **DBAs / Data Engineers** optimize indexes, partitioning, and SQL queries in `repositories/` and `sql/migrations/`.
- **Domain / Backend Engineers** implement business rules, discount logic, and loyalty calculations in `controllers/`.
- **Frontend / Integration Engineers** focus on API contracts and views.

---

## 3. Architecture Comparison: MVC vs. Alternative Patterns

| Dimension | Monolithic Procedural Scripts | Active Record (ORM Coupled) | MVC + Repository Pattern (FutureMart Choice) |
| :--- | :--- | :--- | :--- |
| **Separation of Concerns** | Poor (SQL, Logic, Output mixed) | Moderate (Entities coupled to DB) | **High** (Pure models, distinct repositories & controllers) |
| **Concurrency Control** | Hard to coordinate across files | Implicit / Often hides locking | **Explicit** (Deterministic row locks & atomic rollback boundaries) |
| **Unit Test Speed** | Slow / Hard to mock | Requires DB / Complex ORM mocks | **Ultra-Fast** (Standard Python mocks, runs in milliseconds) |
| **Omni-Channel Reusability** | Low (Duplicated across scripts) | Moderate | **High** (Plug-and-play controllers for CLI, REST, gRPC) |
| **Schema Migration Safety** | Fragile | ORM auto-generation risks | **Strict & Audited** (Versioned DDL migrations) |

---

## 4. Concrete Implementation Mapping in FutureMart

| MVC Component | Directory / File | Core Responsibility |
| :--- | :--- | :--- |
| **Model** | [`models/`](../../models/) | Typed data contracts (`Customer`, `Product`, `InventoryItem`, `CustomerOrder`, `Payment`). |
| **Repository** | [`repositories/`](../../repositories/) | Parameterized queries, schema mapping, and pessimistic locking (`SELECT ... FOR UPDATE`). |
| **Controller** | [`controllers/`](../../controllers/) | Business workflows, transaction boundaries, stock reservation, and payment reconciliation. |
| **View / Runner** | [`main.py`](../../main.py) | CLI presentation, demonstration workflow execution, and logging output. |
