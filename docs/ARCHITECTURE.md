# Architecture

LedgerGuard AI is a self-contained financial operations demo. The browser connects to Next.js. A server-side API route forwards requests to FastAPI, where the application manages validation, persistence, financial rules, and sandbox state. The PDF and policy features consume synthetic fixtures. The backend returns evidence and structured decisions to the interface.

## System context

```mermaid
flowchart LR
    Analyst[AP analyst or controller] --> Browser[LedgerGuard web interface]
    Browser --> Next[Next.js server]
    Next --> API[FastAPI service]
    API --> Store[(Sandbox database)]
    API --> Fixtures[Synthetic invoices and financial policies]
```

## Components

```mermaid
flowchart TD
    API[Typed REST API] --> Orchestration[Audit workflow]
    API --> PDF[PDF extraction and document validation]
    API --> Review[Approval decisions]
    Orchestration --> Match[Three-way matching]
    Orchestration --> Rules[Financial risk rules]
    Orchestration --> Retrieve[Lexical policy retrieval]
    Review --> Events[Audit history]
    Orchestration --> Events
    Rules --> Store[(Relational storage)]
    Events --> Store
```

## Invoice processing sequence

```mermaid
sequenceDiagram
    actor Analyst
    participant UI as LedgerGuard interface
    participant API as FastAPI
    participant DB as Sandbox database
    Analyst->>UI: Select or upload an invoice
    UI->>API: Extract supported fields
    API-->>UI: Structured fields or extraction error
    Analyst->>UI: Review fields and run audit
    UI->>API: Start audit
    API->>DB: Read invoice, supplier, order, receipt and review state
    API->>API: Reconcile, detect risks and retrieve policy
    API->>DB: Store results and audit history
    API-->>UI: Findings, evidence and execution stages
    Analyst->>UI: Submit review decision
    UI->>API: Validate state transition and reason
    API->>DB: Update review and record event
```

## Production design proposal

```mermaid
flowchart LR
    Users[Finance teams] --> Edge[Managed edge and identity provider]
    Edge --> Web[Web service]
    Web --> API[Stateless API replicas]
    API --> Postgres[(Managed PostgreSQL)]
    API --> Objects[(Encrypted document storage)]
    API --> Queue[Job queue]
    Queue --> Workers[Isolated document workers]
    Workers --> Postgres
    Workers --> Objects
    ERP[ERP and receipt adapters] --> API
    API --> Logs[Operational telemetry and security monitoring]
```

The production proposal calls for managed identity, queues, object storage, telemetry, backup validation, and tenant-aware storage access. The demo uses synchronous execution and local persistence. See [System design](SYSTEM_DESIGN.md) and [Security](SECURITY.md).
