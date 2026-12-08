# Evaluation protocol

Run the backend tests from `backend/` with `python -m pytest -q`. Run `npm run build` from `frontend/`, install Chromium, and run `npm run test:e2e`. GitHub Actions runs lint, type checking, the production build, backend tests, and browser tests.

## Synthetic controls

| Scenario | Expected outcome |
| --- | --- |
| Repeated normalized identity with identical number | Exact duplicate rule fires |
| Invoice number altered by formatting | Near-duplicate rule fires |
| Invoice amount above committed purchase order | Purchase-order variance is reported |
| Billed quantity differs from source records | Quantity evidence gives expected and actual values |
| Different remittance reference | Bank change requires independent verification |
| Receipt absent | Receipt requirement is flagged |
| Unexpected unit price | Price evidence includes expected unit price and variance |
| Supplier unauthorized | Review is blocked according to severity and policy |
| Incorrect arithmetic | Reported total and computed amount are available for review |
| Missing dual approval above the policy threshold | Policy approval rule fires |
| Valid invoice | Match is recorded with no exceptions |

These cases exercise deterministic behavior on controlled synthetic data. Use real pilot datasets approved for evaluation to estimate precision, recall, extraction coverage, reviewer agreement, and latency under representative load. Record dataset version, case count, stage timings, and segmentation by layout and rule. Results are not generalized to real suppliers.

## Observed evaluation results

The local command `python -m pytest -q tests/test_document_policy.py tests/test_synthetic_evaluation.py` completed with **32 passing tests**. All **11 of 11** invoice scenarios produced the expected matching status and exact rule set. The retrieval evaluation returned the expected top policy and section on **5 of 5** answerable questions and abstained on **1 of 1** unsupported questions. The remaining tests covered PDF parsing, checked-in PDF consistency, validation failures, and policy metadata. An additional suite ran **9 mocked tests** of the optional model adapter, including rejection of invalid evidence and provider errors. No live provider request was made.

Expected outcomes are checked into [invoice cases](../fixtures/evaluations/invoice_cases.json) and [policy queries](../fixtures/evaluations/policy_queries.json). The seeded generator uses the fixed seed `20261207` and currently generates 32 suppliers and 126 invoices. Update the expected cases when rule behavior intentionally changes.

The full local backend suite completed with **48 passing tests** and one upstream test-client deprecation warning. Ruff reported no violations. The Chromium production-mode suite completed with **4 passing tests**, covering dashboard values, the end-to-end guided scenario, a simulated backend failure, and clean invoice matching from the inbox.

The final production build also passed an independent Chromium check for rejected non-PDF uploads and for the complete upload, extraction, field edit, submission, and reconciliation flow. Desktop and mobile checks at 1512 and 390 CSS pixels covered the landing page, workspace overview, and architecture page.

Both Compose services built and ran successfully. A smoke check through the containerized Next.js proxy verified dashboard data, PDF extraction, audit reruns, the critical approval gate, escalation, session isolation, and reset. The managed verification environment supplied its proxy CA as a temporary BuildKit secret while retaining TLS verification.
