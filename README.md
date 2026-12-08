# LedgerGuard AI

**Stop financial leakage before money leaves your business.**

LedgerGuard AI is a portfolio prototype for U.S. accounts payable teams. It uses synthetic financial records to demonstrate invoice extraction, three-way matching, risk detection, policy retrieval, and human review. It does not execute payments or connect to real financial accounts.

## Business problem

AP teams compare supplier invoices with purchase orders, receipt records, remittance details, and internal policy. A manual review can miss overlapping risks or require time-consuming lookups. LedgerGuard AI brings the discrepancies and their source evidence into a review queue. The intended buyers include controllers, AP leaders, and CFOs in manufacturing, distribution, logistics, construction, and related industries.

## Interactive demo

1. Open the landing page and choose **Launch Interactive Demo**.
2. Choose **Start Guided Demo** and open the sample industrial invoice.
3. Extract the invoice fields, run the financial audit, and compare the invoice with its purchase order and receipt.
4. Inspect the duplicate and bank-account-change evidence and retrieve policy guidance.
5. Escalate the review with a reason, then open the audit trail.
6. Explore the hypothetical business impact and reset the sandbox to repeat the walkthrough.

## Screenshots

Captured from the running local production build using the synthetic sandbox.

![LedgerGuard AI landing page](docs/screenshots/landing.png)

![Financial Operations Overview with computed synthetic invoice metrics](docs/screenshots/dashboard.png)

## Key capabilities

- Dashboard metrics calculated from the seeded dataset and audit records.
- Synthetic invoice PDFs and deterministic field extraction for the supported layout.
- Decimal reconciliation with source evidence and configurable tolerances.
- Duplicate, account-reference, receipt, supplier, pricing, quantity, and arithmetic controls.
- Versioned financial policy excerpts retrieved with lexical search.
- Sandbox review decisions, approval controls, and audit history.
- A calculator that separates potentially recoverable leakage from recovered labor capacity.

## Architecture and stack

Next.js, React, TypeScript, Tailwind CSS, Lucide, and Recharts serve the interface. The Next.js server forwards API requests to a Python FastAPI backend. Backend components use Pydantic, SQLAlchemy, SQLite, and PDF parsing. GitHub Actions runs project verification. See [Architecture](docs/ARCHITECTURE.md), [System design](docs/SYSTEM_DESIGN.md), and [Data model](docs/DATA_MODEL.md).

## Getting started

Use Python 3.11 or newer and Node.js 22 for native development. The backend installs into a virtual environment.

### Windows PowerShell

Run from the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8008
Pop-Location
```

In another PowerShell window:

```powershell
Set-Location frontend
npm ci
npm run dev
```

### macOS and Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8008
```

In another terminal from the repository root:

```sh
cd frontend
npm ci
npm run dev
```

### Docker

```sh
docker compose up --build
```

The UI runs at [http://localhost:3000](http://localhost:3000). SQLite schema and synthetic reference data initialize automatically. See [Deployment](docs/DEPLOYMENT.md) for environment variables, volume behavior, and public hosting options.

## API documentation

The backend health endpoint is [http://localhost:8008/health](http://localhost:8008/health). Interactive OpenAPI documentation is at [http://localhost:8008/docs](http://localhost:8008/docs). The application serves the dashboard, invoices, audits, suppliers, exceptions, approvals, policy retrieval, audit events, and session reset under `/api/v1`.

## Financial risk scenarios

The guided sample includes both a duplicate invoice and a changed synthetic account reference. Additional cases exercise near duplicates, purchase-order variance, incorrect quantities, missing receipts, unexpectedly high prices, unauthorized vendors, incorrect arithmetic, and valid matches. See [Evaluation protocol](docs/EVALUATIONS.md).

## Testing

With the virtual environment active, run from the repository root:

```sh
python -m ruff check backend
cd backend
python -m pytest -q
cd ../frontend
npm ci
npm run lint
npm run typecheck
npm run build
npx playwright install chromium
npm run test:e2e
```

Playwright starts the production build and the local API by default. Set `PLAYWRIGHT_BASE_URL` to reuse running services. Set `LEDGERGUARD_PYTHON` to use a specific Python executable or `LEDGERGUARD_CHROMIUM` to use an installed Chromium executable.

## Security model

The sandbox uses scoped demo state and validates file inputs and review transitions. Critical findings require investigation before approval. Audit history stores decision metadata. See [Security](docs/SECURITY.md) for trust boundaries and requirements for a production deployment.

## Demo limitations

The datasets and estimated savings are synthetic or hypothetical. PDF support is limited to the documented layout. A scanned document needs an OCR-enabled workflow. Default policy retrieval uses lexical matching and may abstain when evidence is insufficient. The optional provider-assisted extraction is disabled by default and was verified with mocked provider responses. The demo uses SQLite and sandbox reviewers. Identity provisioning, advanced segregation of duties, OCR for arbitrary scans, ERP integration, and tamper-evident audit storage belong to production scope.

## Production roadmap

The roadmap includes an approved read-only pilot, labeled invoice evaluations, managed identity and permissions, audited ERP feeds, durable queues, tenant isolation, monitoring, and controlled retention. See [Product brief](docs/PRODUCT.md) and [Business case](docs/BUSINESS_CASE.md).

To publish after approval, use a normal local copy, create the intended repository on GitHub, and replace the remote placeholder with its actual URL:

```sh
git init -b main
git add README.md .gitignore .dockerignore .env.example .github backend frontend fixtures docs docker-compose.yml
git status --short
git commit -m "Add LedgerGuard AI portfolio prototype"
git remote add origin "REPOSITORY_URL"
git push -u origin main
```

## Author

Valeria Uehara — AI Product Engineer. [Portfolio](https://valeriauehara.com/)
