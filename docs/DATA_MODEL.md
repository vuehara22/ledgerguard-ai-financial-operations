# Data model

The domain relates vendor, invoice, purchase-order, receipt, risk, and approval records. Monetary APIs carry decimal values as strings where exact serialization is required.

```mermaid
erDiagram
    SANDBOX ||--o{ RECONCILIATION_RESULT : scopes
    SANDBOX ||--o{ AUDIT_EVENT : scopes
    VENDOR ||--|| ACCOUNT_REFERENCE : has
    VENDOR ||--o{ PURCHASE_ORDER : receives
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_ITEM : contains
    PURCHASE_ORDER ||--o| GOODS_RECEIPT : supports
    GOODS_RECEIPT ||--|{ GOODS_RECEIPT_ITEM : contains
    VENDOR ||--o{ INVOICE : submits
    PURCHASE_ORDER ||--o{ INVOICE : referenced_by
    INVOICE ||--|{ INVOICE_ITEM : contains
    INVOICE ||--o{ RECONCILIATION_RESULT : audited_as
    RECONCILIATION_RESULT ||--o{ RISK_FINDING : raises
    RECONCILIATION_RESULT ||--o| APPROVAL_REQUEST : reviewed_in
    RECONCILIATION_RESULT ||--o{ AUDIT_RUN : captured_as
    INVOICE ||--o{ AUDIT_EVENT : referenced_by
    POLICY_DOCUMENT ||--o{ POLICY_CHUNK : indexed_as
```

The diagram shows logical relations. See the SQLAlchemy models for exact table names, persisted fields, key constraints, and embedded data. Monetary values are stored as integer cents and quantities as integers scaled to four decimal places. Policy fixtures carry document identity, heading, version, and chunk metadata. Policy sections, individual audit-run snapshots, and discrepancy evidence use JSON columns. Seeded reference records are reproducible. Sandbox mutations must use scoped identities and preserve uniqueness, particularly for finding rules and approvals.

For PostgreSQL production, provision a database with least-privilege roles, install the appropriate SQLAlchemy driver, add migrations, verify precision and constraints, and test concurrent decisions and audit reruns. Add tenant identifiers and access checks at every persistence boundary before serving customers from shared infrastructure.
