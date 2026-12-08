# System design

## Financial controls

Financial checks use decimal arithmetic and currency-aware source comparisons. Differences are assessed according to their category and configured tolerances. An invoice can have multiple findings. Dashboard exposure aggregates by invoice to keep overlapping findings from inflating the total. Exposure is a potential amount under review. Review decisions record a sandbox authorization outcome.

```mermaid
flowchart TD
    Invoice[Validated invoice] --> Supplier{Supplier and purchase order match?}
    Supplier -- Yes --> Lines[Compare identifiers, quantity, price and currency]
    Supplier -- No --> Exception[Record discrepancy and supporting evidence]
    Lines --> Receipt[Compare billed and received quantities]
    Receipt --> Arithmetic[Check expected totals and invoice arithmetic]
    Arithmetic --> Outcome[Set match status and review recommendation]
    Exception --> Outcome
```

## Review state

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Approved: Approval allowed by controls
    Pending --> Rejected: Reject with reason
    Pending --> Escalated: Escalate with reason
    Escalated --> Approved: Approval allowed by controls
    Escalated --> Rejected: Reject with reason
    Escalated --> Resolved: Resolve with reason
```

The API enforces the transition table. Critical findings block a payment-ready outcome. Resolved is a terminal administrative state. See the API and engine tests for the executable state and control definitions.

## Consistency and retries

A sandbox groups invoice data, findings, approvals, and related history. Repeated audits update existing financial records while preserving the history of execution. A state transition and its audit event commit in the same transaction. Writes advance the sandbox revision first, acquiring a database write lock before reading and changing the scoped results. SQLite allows a single local writer at a time. Treat transient write contention as retryable only when the operation is demonstrably idempotent. Human decisions should refresh current state after a conflict to avoid overwriting another decision.

The demo runs audits synchronously. Production should queue expensive extraction and reconciliation jobs, assign idempotency keys by tenant and input version, apply bounded exponential backoff for transient infrastructure errors, and place persistent failures in an operator queue. Use optimistic versions or database row locking for concurrent decisions. Separate inferred anomalies from validated policy breaches in analytics and reporting.

## Production evolution

Use PostgreSQL migrations and tenant-aware access controls before horizontal scaling. Evaluate query plans on invoice identifiers and scoped review status. Put receipt and supplier-feed connectors behind read-only ERP adapters with reconciliation reports. Collect stage timings, extraction validation failures, write contention, review-state errors, and retry outcomes with correlation IDs. Exclude invoice text and payment details from telemetry. Test backup restore against a documented recovery time objective and recovery point objective approved by the buyer.

If model adapters are enabled in a future deployment, set per-tenant usage caps, cache permitted extraction results by document version, validate schemas, and preserve deterministic approval controls. Confirm retention and deletion requirements before storing source documents, search indexes, or model artifacts.
