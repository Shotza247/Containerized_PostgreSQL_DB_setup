# 02. Data Governance, Security & Quality

## 1. Security Architecture & Access Control (RBAC)

FutureMart enforces the Principle of Least Privilege across all database users and applications:

```mermaid
graph TD
    ADMIN[Role: db_admin<br/>DDL, Schema Migration, User Management]
    SVC_RW[Role: app_service_rw<br/>DML: SELECT, INSERT, UPDATE, DELETE on domain schemas]
    REPORT_RO[Role: analytics_ro<br/>DML: SELECT only, filtered / masked views]
    AUDIT_APP[Role: audit_writer<br/>INSERT-only on audit.audit_log_entries]

    ADMIN --> SCHEMAS[(All FutureMart Schemas)]
    SVC_RW --> DOMAIN_SCHEMAS[(party, catalog, inventory, sales, finance)]
    REPORT_RO --> DOMAIN_SCHEMAS
    AUDIT_APP --> AUDIT_SCHEMA[(audit schema)]
```

---

## 2. Regulatory Compliance & PII Protection
1. **PII Classification**: Customer personal identifying details (SSN/ID, exact birth dates, plaintext credit cards) are strictly prohibited from raw table storage.
2. **Payment Tokenization**: Credit card data is handled exclusively via PCI-DSS Level 1 compliant gateway tokens (`gateway_reference`).
3. **Column-Level Encryption**: Sensitive contact details (e.g., customer mobile numbers, unlisted addresses) are encrypted at rest using `pgcrypto` or application-level AES-256.
4. **Data Retention & Right-to-be-Forgotten**: Soft-deletes and anonymization stored procedures sanitize customer records upon GDPR/POPIA deletion requests without breaking historical financial integrity.
