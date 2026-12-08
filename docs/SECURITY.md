# Security and financial controls

The supported deployment is a synthetic sandbox. The application models finance review and has no payment execution capability. Cookie-scoped demo state supports separate walkthroughs. The sandbox allows up to 50 reviewed uploads and 250 audit runs per session. It caps active sandboxes at 300 and removes sessions older than 12 hours when a new session is created. Per-client address and process, fixed windows allow 24 session starts, 12 PDF upload attempts, and 12 resets per minute. Behind a gateway, verify client address handling and enforce ingress limits before enabling public access. This is a convenience boundary for demonstrations. Production identity, permission assignment, segregation of duties, and tenant isolation require separate design and verification.

## Current controls

- Restrict uploads to supported PDFs and check file content and enforce a 5 MiB PDF limit. Extract in a bounded request, validate fields, and return errors for unreadable or unsupported documents.
- Treat PDF text as untrusted input. Supported fields come from the deterministic parser. Financial controls use validated records and business rules.
- Keep environment variables on the server. Public Next.js configuration variables are limited to user-facing links. Preserve the upstream API boundary at the server route.
- Apply configured CORS origins when the API is accessed directly. Enable secure cookies for HTTPS and use an authenticated perimeter for public infrastructure review.
- Compare monetary values with decimal arithmetic. Validate decision transitions, record a reason, and block approval when critical exceptions remain unresolved.
- Use synthetic account references throughout. Review events should contain identifiers and decision metadata and exclude document bodies. Before persisting a review reason, the API redacts recognizable email addresses, U.S. Social Security number patterns, and long numeric identifier patterns. Pattern matching is limited, so use synthetic reasons in the demo.

## Optional model boundary

The optional server-side extraction adapter sends only recognized field labels and their line positions to a configured provider. It retrieves field values from local PDF evidence, validates the selected lines and rejects missing or conflicting evidence. The provider has no authority over reconciliation, risk thresholds, or approvals. Keep the adapter disabled in public environments without access controls and an approved cost budget. Provider integration is exercised with mocked responses.

## Production requirements

Add authenticated, role-based authorizations and independent reviewers for high-risk actions. Require out-of-band verification of remittance changes. Apply edge rate limits, per-session quotas, upload limits, an expiration policy for anonymous sandbox data, and operational alerting before allowing public traffic. Isolate parsing workers, scan attachments, enforce CPU and memory budgets, and patch parsing libraries. Set service access policies for the backend, configure HTTPS, and store credentials in a managed secret store. Redact logs and enforce retention and deletion according to customer obligations.

Audit rows are application history in the demo database. For customer use, decide on append-only delivery, role-restricted retention, integrity checks, access monitoring, key management, and disaster recovery. Review repository artifacts and hosted configuration before publishing and keep local databases, environment files, and attachments out of source control.
