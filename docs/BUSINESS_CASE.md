# Business case

**Custom financial automation implementations start at $10,000 USD**, subject to discovery and project scope.

## Discovery and buying triggers

Duplicate payments, changed vendor remittance details, an acquisition, ERP migration, audit findings, a growing invoice backlog, or expansion across sites can trigger a review of AP controls. Discovery should quantify invoice volumes, active suppliers, average handling time, duplicate and credit recovery, cost of disputes, current three-way match coverage, and the availability of goods receipts.

Ask who owns supplier master changes, how account changes are verified out of band, which approval thresholds apply, how exceptions are resolved, and who can sign off on pilot evidence. Ask how ERP and imaging systems identify a document consistently across retries.

## Financial model

Annual invoice count equals monthly count multiplied by 12. Estimated leakage recovered equals annual invoice count multiplied by average invoice amount, estimated exception rate, and estimated recoverable exception percentage. Recovered labor hours equal annual invoice count multiplied by baseline minutes per invoice, divided by 60, multiplied by estimated time reduction. Labor capacity value equals recovered hours multiplied by the loaded hourly finance cost. Annual operating cost equals monthly operating cost multiplied by 12. Net annual modeled benefit equals leakage recovery plus labor capacity value less annual operating cost. Payback in months equals implementation cost divided by positive annual net benefit and multiplied by 12. If modeled net benefit is zero or negative, the modeled scenario has no finite payback.

Model exception rates and recovery independently of labor savings. Treat recovered hours as capacity unless a staffing plan establishes cash savings. Avoid adding gross flagged invoice totals to modeled recovery. Review every assumption with the buyer. These illustrative figures are hypothetical and carry no guarantee.

## Implementation and pilot

Start with approved sample records and a single invoice workflow. Scope source feeds, identifier mapping, validation, approval thresholds, integration and access, exception queues, onboarding, and training. Agree on documented acceptance criteria before pilot start. Example targets for discussion include recall of critical seeded cases, agreed precision by exception class, auditable decisions, zero write access to payment systems, and a measurable change in median handling time.

Risks include poor source data quality, incomplete receipts, layout variability, disputed control ownership, and low adoption. Confirm exception responsibility, rollback practices, and security review during discovery.
