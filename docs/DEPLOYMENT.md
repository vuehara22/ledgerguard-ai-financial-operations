# Deployment guide

## Local containers

Run `docker compose up --build` from the repository root using Compose v2.24 or newer. The frontend image runs Next.js standalone output as a non-root user. The frontend is available at `http://localhost:3000` and FastAPI docs are at `http://localhost:8008/docs`. The Compose backend stores demo data in its named volume. To stop the services, run `docker compose down`. The volume is retained across ordinary restarts. In a corporate network, configure the Docker build environment to trust the organization’s approved proxy CA and keep TLS verification enabled for image and dependency downloads.

| Variable | Purpose |
| --- | --- |
| `BACKEND_URL` | Next.js server-side upstream, default `http://127.0.0.1:8008` |
| `DATABASE_URL` | Backend SQLAlchemy URL. Local default is `sqlite:///./ledgerguard.db`. Compose points to its data volume. |
| `LEDGERGUARD_ALLOWED_ORIGINS` | Comma-separated origins for allowed direct browser requests |
| `LEDGERGUARD_SECURE_COOKIES` | Enable for HTTPS deployments |
| `PRICE_TOLERANCE_PERCENT` | Allowed price variance percentage |
| `QUANTITY_TOLERANCE` | Allowed quantity difference |
| `LEDGERGUARD_ENABLE_LLM_EXTRACTION` | Optional opt-in for a trusted sandbox. Default is `0`. |
| `OPENAI_API_KEY` | Server-only credential for optional LLM evidence selection |
| `LEDGERGUARD_LLM_MODEL` | Optional extraction model override. Default is `gpt-4.1-mini`. |
| `NEXT_PUBLIC_REPOSITORY_URL` | Optional published repository URL for the landing page |
| `NEXT_PUBLIC_CONTACT_URL` | Optional contact URL for the landing page |

For native backend development, set environment variables in the shell before starting Uvicorn. Docker Compose can read a root `.env` file. Next.js loads environment files from `frontend/` in native development. The optional public links are build-time settings.

The optional model adapter must be explicitly enabled and selected through `POST /api/v1/invoices/upload?strategy=llm`. The default browser upload uses deterministic extraction. Use only approved synthetic documents and keep provider credentials in the backend environment.

## Public demo options

Obtain approval for the intended hosting account, budget, access level, and publication. A split deployment can use a managed Next.js host such as Vercel and a compatible Python container host, or both services can run on one container platform behind an HTTPS gateway. Confirm platform limits, persistent storage, and cost with vendors during discovery. For SQLite, provision durable storage and a single backend replica. PostgreSQL requires migration and concurrency verification.

Set `BACKEND_URL` to the reachable Python service address, configure allowed origins and HTTPS cookie settings, and prefer a private backend network when supported. Enforce file size and request rate limits at ingress, restrict demo access where appropriate, and budget for sandbox record expiration. Verify `/health`, the production frontend build, the complete sample audit, policy retrieval, and isolated reset before sharing a link. Rotate environment-managed secrets and monitor health and bounded storage after launch.
