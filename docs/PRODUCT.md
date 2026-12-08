# Product brief

## Problem and audience

Accounts payable teams reconcile supplier invoices, purchase orders, and receipts while managing turnaround targets. Fragmented records and manual checks can miss duplicates, incorrect quantities, undocumented approvals, and unverified account changes. The product prioritizes evidence review before a payment authorization decision.

The intended U.S. customers include manufacturers, industrial and wholesale distributors, construction and logistics businesses, oilfield services providers, accounting advisory firms, and private equity portfolio companies. Buyers include CFOs responsible for controllership, controllers who own policy and close, AP managers who own throughput, COOs who connect finance with receiving, and technology directors who own integration and security.

## Jobs and workflow

| Role | Job | Observable outcome |
| --- | --- | --- |
| AP analyst | Identify invoices that require investigation and find the supporting evidence | Median handling time and false-positive rate |
| Controller | Preserve who decided, why, and which controls applied | Review reason and policy evidence completeness |
| CFO | Quantify review workload and categorize potential exposure | Confirmed issues and separately modeled benefits |
| Technology director | Integrate ERP records and support a controlled rollout | Data mapping quality and integration reliability |

The current workflow often spans an inbox, an ERP lookup, receiving records, shared policy files, and manual review. The proposed workflow extracts invoice data, validates fields, compares source records, runs deterministic controls, retrieves policy excerpts, then captures a sandbox review decision and its history.

## MVP and hypotheses

The MVP supports deterministic synthetic demonstrations of document review, matching, risk checks, policy retrieval, and review decisions. Payments, production ERP connectivity, identity provisioning, and comprehensive invoice-layout coverage are outside the scope.

The product hypothesis is that placing discrepancies, source records, and policy evidence together will reduce analyst search time. A second hypothesis is that recurring risk evidence will help controllers identify gaps in invoice intake and vendor master controls. Review these against the existing ERP and specialist AP tools during discovery. Compare setup effort, policy traceability, and false-positive handling on the same cases.

## Customer validation plan

Recruit representative AP analysts and finance sponsors through discovery, map the baseline workflow, and agree on a read-only pilot. Observe users completing the same cases with and without the prototype. Measure reviewed invoices per hour, exception precision and recall by category, high-risk case detection, resolution time, evidence completeness, and reviewer satisfaction. Record sample size and distinguish baseline measurements from projections.

## Trade-offs and roadmap

Deterministic extraction makes supported layouts reproducible and limits universal document coverage. Lexical evidence retrieval runs offline and may miss unfamiliar wording. A synchronous, local demo is simple to review and has a practical workload ceiling. Production priorities are identity and segregation of duties, ERP and receipt feeds, tenant-specific policies, queued processing, access governance, evaluation on approved labeled data, and operational recovery testing.
