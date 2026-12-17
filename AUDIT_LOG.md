# Audit Log

## 2026-12-17 - Feature/Hardening: Upfront Checkout Validation & Idempotency Replay Protection
- **Type**: Feature / Security / Test
- **Scope**: `controllers/order_controller.py`, `controllers/__init__.py`, `repositories/finance_repo.py`, `tests/test_checkout_edge_cases.py`, `tests/test_oltp_mvc.py`.
- **Summary**: Implemented production-grade validation safeguards, idempotency replay caching, and telemetry enhancements for `process_customer_checkout`:
  1. **Upfront Domain Pre-Validation**: Replaced late database exception crashes with fast Python validations before opening transactions and taking row locks (validating sales channel enums against `{'WEB', 'APP', 'STORE', 'POS'}`, ISO-4217 3-letter currency codes, customer existence, and non-negative discounts within line totals).
  2. **Idempotency Key & Replay Protection**: Added `idempotency_key` parameter support in `OrderController.checkout()` and `FinanceRepository.get_payment_by_provider_reference()`. If an idempotency key is re-submitted, the system returns the existing order and payment with `status: 'REPLAY'` without duplicating charges, orders, or stock fulfillment.
  3. **Domain Exception Hierarchy**: Fully integrated `InvalidCurrencyError`, `InvalidDiscountError`, `CustomerNotFoundError`, and `InvalidChannelConfigurationError` into the controller layer and exports.
  4. **Regression & Edge-Case Test Suite**: Expanded `tests/test_checkout_edge_cases.py` to 28 passing tests covering upfront error classification, rollback verification, and idempotency replay.
- **Verification**: Executed `python -m unittest discover -s tests` (28/28 tests passing), `.\tests\run_sql_tests.ps1` (10/10 tests passing), `python -m seed.checkout_scenarios` (11/11 scenarios), and `python main.py`.

## 2026-12-16 - Test data: Checkout failure scenarios for Marquez (`process_customer_checkout`)
- **Type**: Test / Data
- **Scope**: `seed/checkout_scenarios.py` (new, picked up by commit `8dc6aea`); runtime data in `futuremart_db` and Marquez.
- **Summary**: Added a runnable scenario set (`python -m seed.checkout_scenarios --repeat N`) that drives the real `OrderController.checkout` with 3 successful and 8 failing carts: over-requested stock, product not stocked at the location, unknown product, zero quantity, discount above line total, unknown customer, invalid channel, over-long currency code. Ran it twice: 6 orders created, 16 failed runs recorded with distinct `errorMessage` facets in Marquez.
- **Findings**: (1) All failures roll back cleanly (0 stuck reservations, 0 orders without payment/items/shipment). (2) Older failed runs carry no `[ErrorType]` prefix; newer ones do. (3) Marquez shows some runs as `RUNNING` although its event log holds both START and FAIL for them (4 of the 16 failed carts from this script, e.g. run c0b6c43c: START 17:52:02.468, FAIL 17:52:02.979). The controller emitted correctly, so the stale state is on the Marquez side (possibly events processed out of order or a client timeout; `LINEAGE_TIMEOUT` defaults to 0.5s). Not root-caused; rely on the `errorMessage` facet and event log rather than run state. (4) The Podman containers (`futuremart-postgres` and the Marquez stack) stopped mid-session and were restarted; skipped tests earlier were caused by that outage.
- **Verification**: `python -m unittest discover -s tests` 23/23 passing (0 skipped after restart); `tests/run_sql_tests.ps1` passing.
## 2026-12-16 - Fix/RCA: Checkout Job Exception Classification & Edge-Case Test Harness
- **Type**: Fix / RCA / Test
- **Scope**: `controllers/order_controller.py`, `controllers/__init__.py`, `tests/test_checkout_edge_cases.py` (new).
- **RCA (Root Cause Analysis)**:
  - **Symptom**: Job `process_customer_checkout` reported `FAIL` status in OpenLineage / Marquez telemetry.
  - **Root Cause**: During intentional overdraft simulations and edge-case boundary checks (e.g. `main.py` Step 5 or out-of-stock orders), generic runtime exceptions were thrown without explicit error classification facets, and telemetry emitted unformatted error strings.
  - **Remediation**:
    1. Implemented typed domain exception hierarchy inheriting from `CheckoutError`: `InsufficientStockError`, `EmptyCartError`, `InvalidProductError`, `InvalidChannelConfigurationError`, and `StockReservationError`.
    2. Enhanced `OrderController.checkout()` failure telemetry to include structured `[ErrorType]` tags and metadata in OpenLineage `FAIL` payloads.
    3. Created dedicated regression test suite `tests/test_checkout_edge_cases.py` asserting clean transaction rollbacks, zero persisted artifacts on failure, and lineage failure telemetry across all edge cases.
- **Verification**: Executed `python -m unittest discover -s tests` (23/23 tests pass), `.\tests\run_sql_tests.ps1` (10/10 tests pass), and `python main.py`.

## 2026-12-16 - Security: Password rotation and removal of default password fallback
- **Type**: Security / Chore
- **Scope**: `docker-compose.yml`, `.env` (local, gitignored), `.gitattributes` (new); follow-up to commit `7d4d065`.
- **Summary**:
  1. **Rotated** the `futuremart_admin` password in the running container (`ALTER ROLE`) and in the local `.env` (`DB_PASSWORD` and `POSTGRES_PASSWORD`). The old default is rejected; the new one is accepted over TCP.
  2. **Fixed regression**: commit `7d4d065` still shipped `POSTGRES_PASSWORD` with a `futuremart_secret_pwd` fallback in `docker-compose.yml`. It now uses `:?` and compose fails fast when the variable is missing.
  3. **Line endings**: added `.gitattributes` (`* text=auto eol=lf`). Index content was already LF, so no files were renormalised and no code changed. Removes the CRLF warnings on Windows.
- **Known follow-ups (deferred to a `002_*.sql` migration)**: loyalty transactions can reference an order owned by a different customer; foreign keys have no explicit `ON DELETE` rules. `001` is unchanged because init scripts only run on an empty volume.
- **Manual action required**: `mysecret061` (the old SQLTools password) is in git history and on `origin/main`. It was never the FutureMart role password; rotate it wherever else it is used (the local `postgres` container).
- **Verification**: `python -m unittest discover -s tests` 17/17 passing; `tests/run_sql_tests.ps1` passing against the live container; config fails fast when `DB_PASSWORD` is unset; compose fails when `POSTGRES_PASSWORD` is unset.
## 2026-12-16 - Docs: Purpose Description & Table of Contents for Docs Over 100 Lines
- **Type**: Docs
- **Scope**: `README.md`; `project_docs/02_information_and_data_architecture/02_logical_data_model.md`; `project_docs/03_application_and_integration_architecture/02_mvc_operational_workflows_architecture.md`.
- **Summary**: Added a `> **Purpose:**` blockquote and a `## Table of Contents` (linking `##` and `###` headings with GitHub-style anchors) near the top of every Markdown doc longer than 100 lines, so coding agents can orient quickly. Docs of 100 lines or fewer were left unchanged; `AUDIT_LOG.md` was excluded as a log file.
- **Verification**: Scripted check that every TOC anchor resolves to a real heading outside code fences (19 links, 0 broken) and that every `.md` file over 100 lines (excluding `AUDIT_LOG.md`) has a TOC. Docs-only change; no code or tests affected.


## 2026-12-16 - Feature: OpenLineage & Marquez Integration for Data Lineage, Tracing & Governance
- **Type**: Feature / Architecture
- **Scope**: `docker-compose.yml`, `utils/lineage.py` (new), `utils/config.py`, `seed/seed_data.py`, `controllers/order_controller.py`, `tests/test_lineage.py` (new), `.env.example`, `README.md`, `project_docs/04_technical_and_infrastructure_architecture/02_data_governance_and_security.md`.
- **Summary**: Integrated Marquez and the OpenLineage standard into FutureMart's architecture to establish automated data governance, lineage tracing, and pipeline observability from Day 1:
  1. **Containerized Marquez Stack (`docker-compose.yml`)**: Added `marquez-db` (PostgreSQL 15 metadata backend on port 5433), `marquez-api` (OpenLineage ingestion backend on ports 5000/5001), and `marquez-web` (Web UI dashboard on port 3000) interconnected via the `futuremart_net` bridge network.
  2. **OpenLineage Client Module (`utils/lineage.py`)**: Built a zero-dependency OpenLineage event emitter implementing standard `RunEvent` payloads (`START`, `COMPLETE`, `FAIL`), dataset schema facets, documentation facets, error facets, and safe fallback if Marquez is unreachable.
  3. **Workflow Lineage Instrumentation**:
     - `seed/seed_data.py`: Emits lineage for job `seed_futuremart_oltp_data` producing datasets across `party.*`, `catalog.*`, and `inventory.*`.
     - `controllers/order_controller.py`: Emits lineage for job `process_customer_checkout` consuming `catalog.product` and `inventory.inventory` and producing `sales.customer_order`, `sales.order_item`, `finance.payment`, `sales.shipment`, and `party.loyalty_transaction`.
  4. **Automated Test Suite (`tests/test_lineage.py`)**: Added 6 tests validating ISO timestamp formatting, schema facet creation, event payload compliance, mock HTTP emission (201 Created), and safe failure on connection timeout.
  5. **Governance Documentation**: Updated `project_docs/04_technical_and_infrastructure_architecture/02_data_governance_and_security.md` with lineage topology, service port references, and the incremental governance roadmap.
- **Verification**: Executed `python -m unittest discover -s tests` (17/17 tests passing in 3.3s) and verified Docker Compose service definitions.

## 2026-12-16 - Docs: Complete Enterprise Architecture & Repository Documentation Alignment
- **Type**: Docs
- **Scope**: `README.md`, `project_docs/README.md`, `AUDIT_LOG.md`.
- **Summary**: Comprehensive review and alignment of all repository and project documentation:
  1. **Directory Tree Synchronization**: Updated `README.md` directory structure to reflect all current test suites (`FutureMart OLTP Validation Tests.sql`, `run_sql_tests.ps1`, `test_oltp_mvc.py`, `test_seed_data.py`).
  2. **Architecture Documentation Matrix**: Added complete cross-links across all 10 architecture documents in `project_docs/` covering Business, Conceptual/Logical Data Models, Migration, Integration, MVC Workflows, ADR Rationale, Database Topology, and Data Governance.
  3. **Verification**: Checked markdown link validity and verified all test suites.
- **Verification**: Executed `python -m unittest discover -s tests` (11/11 tests pass) and `.\tests\run_sql_tests.ps1` (10/10 tests pass).

## 2026-12-16 - Refactor/Test: Consolidated Single-File SQL Integration & Validation Suite
- **Type**: Refactor / Test
- **Scope**: `tests/FutureMart OLTP Validation Tests.sql` (retained & verified); removed `tests/01_verify_schema_and_tables.sql` and `tests/02_verify_data_and_constraints.sql`; updated `tests/run_sql_tests.ps1` and `README.md`.
- **Summary**: Consolidated database integration and constraint tests into a single, unified transactional validation script (`tests/FutureMart OLTP Validation Tests.sql`):
  1. **Consolidated Test Scope**: Runs prerequisite row checks, multi-payment guest order creation, duplicate inventory protection, negative inventory check, excess stock reservation rejection, duplicate product-supplier pair rejection, optional loyalty accounts, duplicate loyalty account rejection, invalid order item quantity check, and foreign key integrity checks.
  2. **Non-Persistent Execution**: Executes inside an isolated transaction ending in `ROLLBACK`, leaving zero residual data artifacts in the database.
  3. **Runner & Docs Sync**: Updated `tests/run_sql_tests.ps1` and `README.md` to execute the single validation file directly against Podman or Docker.
- **Verification**: Executed `.\tests\run_sql_tests.ps1` (10/10 tests PASS, 0 failures) and `python -m unittest discover -s tests` (11/11 tests passing).

## 2026-12-16 - Docs: MVC Design Pattern Production Rationale & ADR Documentation
- **Type**: Documentation
- **Scope**: `project_docs/03_application_and_integration_architecture/03_mvc_design_pattern_rationale.md` (new); `project_docs/README.md`.
- **Summary**: Authored comprehensive architectural rationale and Architectural Decision Record (ADR) analyzing why the Model-View-Controller (MVC) + Repository pattern was chosen for FutureMart's production OLTP core:
  1. **Core Architectural Pillars**: Detailed breakdown of Separation of Concerns, isolated ACID transaction boundaries, sub-millisecond mock testing, multi-channel client reusability (POS/Web/Mobile/CLI), and cross-functional engineering velocity.
  2. **Pattern Comparison Matrix**: Comparative analysis contrasting MVC + Repository pattern against Monolithic Procedural scripts and coupled Active Record ORMs.
  3. **Codebase Component Mapping**: Explicit architectural tracing from Domain Models (`models/`), Repositories (`repositories/`), Controllers (`controllers/`), to Views/Runners (`main.py`).
- **Verification**: Verified markdown formatting and cross-document links.

## 2026-12-16 - Docs: MVC Operational Workflows Architecture & Visual Design Diagrams
- **Type**: Documentation
- **Scope**: `project_docs/03_application_and_integration_architecture/02_mvc_operational_workflows_architecture.md` (new); `project_docs/README.md`.
- **Summary**: Created comprehensive architectural documentation containing detailed Mermaid diagrams for the MVC application layer and key operational workflows:
  1. **Component Topology**: End-to-end mapping from client interfaces through Controllers, Repositories, Domain Models, and PostgreSQL domain schemas (`party`, `catalog`, `inventory`, `sales`, `finance`).
  2. **Customer Onboarding Sequence**: Sequence diagram for registration, case-insensitive email validation, and loyalty account setup.
  3. **Catalog & Stock Allocation Flow**: Visual flow for category/product creation, supplier linking, and multi-location stock level upserting.
  4. **Atomic Checkout Sequence**: Full sequence diagram illustrating pessimistic row locking (`SELECT ... FOR UPDATE`), stock reservation, order/item creation, payment capture, fulfillment deduction, shipment dispatch, and loyalty point accrual with rollback safety.
  5. **Concurrency & Rollback State Machine**: State diagram for inventory overdraft prevention and transactional consistency.
- **Verification**: Verified markdown rendering and Mermaid syntax.

## 2026-12-16 - Test: Added Guest Checkout Transaction & Payment Column Verification
- **Type**: Test
- **Scope**: `tests/01_verify_schema_and_tables.sql`, `tests/02_verify_data_and_constraints.sql`, `tests/test_seed_data.py`.
- **Summary**: Integrated additional test queries for column specifications and guest order transactions:
  1. **Payment Schema Inspection**: Added `information_schema.columns` verification for `finance.payment` validating column names, types (`numeric`, `bigint`, `timestamptz`), nullability, and defaults in both SQL and Python test suites.
  2. **Anonymous / Guest Checkout**: Added atomic transaction test in `tests/02_verify_data_and_constraints.sql` and `tests/test_seed_data.py` inserting a guest order with `customer_id = NULL` on the `'WEB'` channel and verifying safe rollback.
  3. **Store Order Location Guard**: Added check constraint validation confirming `purchase_channel = 'STORE'` requires a non-null `origin_location_id`.
- **Verification**: Executed `.\tests\run_sql_tests.ps1` and `python -m unittest discover -s tests` (11/11 tests passing).

## 2026-12-16 - Feature/Test: Standalone SQL Database Verification Scripts and Runner
- **Type**: Feature / Test
- **Scope**: `tests/01_verify_schema_and_tables.sql`, `tests/02_verify_data_and_constraints.sql`, `tests/run_sql_tests.ps1`, `README.md`.
- **Summary**: Created standalone, reproducible SQL test scripts and a runner under `tests/` so users can run direct database verification tests from their terminals:
  1. **Schema & Object Integrity (`tests/01_verify_schema_and_tables.sql`)**: Validates the 6 domain schemas, asserts exactly 13 base tables exist, and verifies foreign keys and `trg_set_updated_at` triggers.
  2. **Data & Constraint Verification (`tests/02_verify_data_and_constraints.sql`)**: Asserts minimum seeded row counts, validates multi-location inventory invariants, and actively tests constraint exceptions (case-insensitive email uniqueness, negative price check, stock overdraft guard, line discount guard).
  3. **SQL Test Runner (`tests/run_sql_tests.ps1`)**: Automated cross-platform runner supporting Podman and Docker for zero-friction test execution.
  4. **Documentation**: Updated `README.md` with instructions on running the SQL test suites.
- **Verification**: Executed `.\tests\run_sql_tests.ps1` with 100% passing database assertions.

## 2026-12-16 - Test: Pre-flight Database Schema & Seeder Test Suite
- **Type**: Test
- **Scope**: `tests/test_seed_data.py` (new)
- **Summary**: Implemented pre-flight and seeding test coverage to validate database prerequisites before application data-access tests run:
  1. **Unit Test (`TestSeedDatabaseUnit`)**: Validates SQL execution order, mapping queries, and transaction commit using mock connection and cursor.
  2. **Schema Pre-flight (`TestDatabasePreflightAndSeeding.test_01_schema_tables_exist`)**: Verifies the presence of all 13 required relational tables across `party`, `catalog`, `inventory`, `sales`, and `finance`.
  3. **Data Seeding & Verification (`test_02_idempotent_seeding_and_row_counts`)**: Verifies baseline row counts for customer, loyalty, category, supplier, product, location, and multi-location inventory records.
  4. **Idempotency Guard (`test_03_seeding_idempotency`)**: Verifies that re-executing the seeder executes cleanly without duplicate constraint violations.
- **Verification**: Executed `python -m unittest discover -s tests` with 9/9 passing tests.

## 2026-12-16 - Docs: Add Useful Container & DB Management Commands to README
- **Type**: Docs
- **Scope**: `README.md`
- **Summary**: Added detailed container and database management commands for both Docker and Podman environments, including interactive psql shell access, schema table verification, live log streaming, health check commands, and container teardown.
- **Verification**: Verified commands against active Podman container `futuremart-postgres`.

## 2026-12-15 - Refactor: Project Structure Cleanup & Configuration Hardening
- **Type**: Refactor
- **Scope**: Removed `SQL_Scripts/`, `Repository/`, `Postgres_SetUp.py`, `.vscode/*.json`; Added `.env.example`; Hardened `utils/config.py`, `utils/DB_SetUp.py`, and `README.md`.
- **Summary**: Cleaned up legacy prototype files and consolidated the project layout around the approved multi-schema MVC architecture:
  1. **Purged Legacy Code**: Removed deprecated prototype SQL scripts (`SQL_Scripts/`), duplicate prototype directory (`Repository/`), and standalone test scripts (`Postgres_SetUp.py`).
  2. **Configuration Hardening**: Added fallback defaults in `utils/config.py` matching `docker-compose.yml` (`futuremart_db`, `futuremart_admin`, port 5432) and added `.env.example`.
  3. **Documentation Upgrade**: Rewrote `README.md` to reflect the multi-schema architecture, directory layout, Docker Compose startup, and test suite execution.
- **Verification**: Executed `python -m unittest discover -s tests` with 5/5 passing unit tests.

## 2026-12-15 - Feature: FutureMart OLTP Domain Models, Repositories, Controllers & Seeder
- **Type**: Feature
- **Scope**: `models/` (`party.py`, `catalog.py`, `inventory.py`, `sales.py`, `finance.py`, `__init__.py`); `repositories/` (`party_repo.py`, `catalog_repo.py`, `inventory_repo.py`, `sales_repo.py`, `finance_repo.py`, `__init__.py`); `controllers/` (`customer_controller.py`, `catalog_controller.py`, `inventory_controller.py`, `order_controller.py`, `__init__.py`); `seed/seed_data.py`; `main.py`; `tests/test_oltp_mvc.py`.
- **Summary**: Implemented the complete FutureMart OLTP application layer adhering to the Repository pattern and MVC architecture across all five domain schemas (`party`, `catalog`, `inventory`, `sales`, `finance`):
  1. **Domain Models**: Typed Python dataclasses representing all 13 schema entities with calculated domain properties (`available_quantity`, `line_total`, `total_amount`).
  2. **Repository Layer**: Parameterized SQL data-access classes supporting CRUD operations, composite key lookups, and pessimistic row locking (`SELECT ... FOR UPDATE` via `get_inventory_for_update`).
  3. **Controller Layer**: Encapsulated business logic including customer registration with automatic loyalty account creation, catalog and stock management, and atomic checkout transactions (locking stock $\rightarrow$ creating order $\rightarrow$ capturing payment $\rightarrow$ fulfilling inventory $\rightarrow$ generating shipment $\rightarrow$ awarding loyalty points).
  4. **Idempotent Seeder**: `seed/seed_data.py` populates baseline customers, categories, suppliers, active products, DC/store locations, and multi-location inventory levels using `ON CONFLICT DO NOTHING / UPDATE`.
  5. **Runner & Test Suite**: `main.py` entrypoint and comprehensive unit test suite in `tests/test_oltp_mvc.py` validating domain calculations, controller orchestration, and rollback upon insufficient stock.
- **Verification**: Executed `python -m unittest discover -s tests` with 5/5 passing unit tests.

## 2026-12-14 - Feature: FutureMart OLTP DDL (Phase 2 Task 3.4)
- **Type**: Feature
- **Scope**: `sql/migrations/001_futuremart_oltp_schema.sql` (new); `project_docs/02_information_and_data_architecture/{02_logical_data_model,03_source_to_target_and_data_migration}.md`; `project_docs/04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md`; `project_docs/01_business_architecture_and_requirements/02_business_process_and_data_flow_requirements.md`
- **Summary**: Implemented the approved 13-entity schema across six domain schemas (`party`, `catalog`, `inventory`, `sales`, `finance`, `audit`). Kept BIGINT identity keys. Added `updated_at` columns with an `audit.set_updated_at()` trigger, status `CHECK` constraints, a case-insensitive unique email index, and a partial index on active orders. Docs updated to match (UUID/variant model replaced). Picked up automatically by the `./sql/migrations` mount in `docker-compose.yml`.
- **Verification**: Parsed with the PostgreSQL parser (`pglast`): 37 statements, 13 `CREATE TABLE`. **Not executed against a live database** (Docker and PostgreSQL are not installed on this machine). Run the validation queries at the bottom of the SQL file once the container is up.
