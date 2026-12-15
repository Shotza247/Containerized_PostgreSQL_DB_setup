# Audit Log

## 2026-12-14 - Feature: FutureMart OLTP DDL (Phase 2 Task 3.4)
- **Type**: Feature
- **Scope**: `sql/migrations/001_futuremart_oltp_schema.sql` (new); `project_docs/02_information_and_data_architecture/{02_logical_data_model,03_source_to_target_and_data_migration}.md`; `project_docs/04_technical_and_infrastructure_architecture/01_oltp_database_architecture.md`; `project_docs/01_business_architecture_and_requirements/02_business_process_and_data_flow_requirements.md`
- **Summary**: Implemented the approved 13-entity schema across six domain schemas (`party`, `catalog`, `inventory`, `sales`, `finance`, `audit`). Kept BIGINT identity keys. Added `updated_at` columns with an `audit.set_updated_at()` trigger, status `CHECK` constraints, a case-insensitive unique email index, and a partial index on active orders. Docs updated to match (UUID/variant model replaced). Picked up automatically by the `./sql/migrations` mount in `docker-compose.yml`.
- **Verification**: Parsed with the PostgreSQL parser (`pglast`): 37 statements, 13 `CREATE TABLE`. **Not executed against a live database** (Docker and PostgreSQL are not installed on this machine). Run the validation queries at the bottom of the SQL file once the container is up.
