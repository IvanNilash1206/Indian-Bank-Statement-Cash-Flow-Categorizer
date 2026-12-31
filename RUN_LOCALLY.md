# Run locally with Neon (Windows PowerShell)

Use synthetic statements only. The app runs locally; Neon is the existing development PostgreSQL database. Docker is optional.

## Prerequisites

Install Python 3.11–3.15, Node.js/npm (Vite 7 requires Node 20.19+ or 22.12+), and uv. This workspace was verified with Python 3.11 and Node 26. The commands below use uv, which is already available on this machine.

## 1. Connection configuration

Open PowerShell at the repository root:

```powershell
Set-Location 'C:\Users\ADMIN\OneDrive\Documents\Fintech'
```

The ignored root `.env.local` already contains a working Neon `DATABASE_URL`; keep it. If setting up a fresh checkout, create `.env.local` and paste the Neon connection URL into `DATABASE_URL`. Keep its TLS query parameters (such as `sslmode=require`). Do not put the URL in frontend files or a `VITE_` variable. Do not print or commit it. `.env.example` contains placeholders only.

Backend settings load root `.env.local`, then working-directory `.env`. Process environment variables override both. If the wrong database is selected, check for an old DATABASE_URL environment override without printing its contents.

Optional: set `LOW_BALANCE_THRESHOLD=1000.00` in `.env.local` for an explicitly chosen synthetic test threshold. Unconfigured thresholds return unavailable; no lender policy is inferred.

## 2. Install and run the backend (Terminal 1)

From the root:

```powershell
uv venv --python 3.11 backend/.venv
uv pip install --python backend/.venv/Scripts/python.exe -r backend/requirements.lock -e 'backend[test]'
.\backend\.venv\Scripts\python.exe -m alembic -c backend/migrations/alembic.ini upgrade head
.\backend\.venv\Scripts\python.exe -m alembic -c backend/migrations/alembic.ini current
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

On later runs, keep the environment, run migrations if code changed, and run the last command. The expected current migration is `0003_classification_audit (head)`. No virtual-environment activation or PowerShell execution-policy change is needed.

In another terminal, verify database readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/ready
```

Expected fields: `status: ready`, `database: ok`. API documentation is http://127.0.0.1:8000/docs.

## 3. Install and run the UI (Terminal 2)

```powershell
Set-Location 'C:\Users\ADMIN\OneDrive\Documents\Fintech\frontend'
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Import `backend/tests/fixtures/clean_statement.csv` or download the synthetic CSV from the UI. The issue-bearing fixture demonstrates invalid rows and reconciliation issues. Inspect Indicators for formulas/evidence, Issues for raw rows, and transaction Interpretation details for category corrections and append-only history.

The browser only calls the local API proxy; Neon credentials remain in the backend. `npm run build` checks TypeScript and creates a frontend build. The supported local workflow uses the Vite dev proxy; preview alone is not an API deployment.

## Port already in use

Stop the old server with Ctrl+C in its terminal, or choose alternative loopback ports:

```powershell
# Backend from repository root
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
# Frontend from frontend/
$env:API_TARGET = 'http://127.0.0.1:8002'
npm run dev -- --port 5176
```

Open the URL Vite prints. Final review used UI 5176 and API 8002 because earlier local servers were still running. Both remain loopback-only. Ctrl+C stops a server without deleting Neon data.

## Verification

With both services running, from `backend/`:

```powershell
$env:API_BASE_URL = 'http://127.0.0.1:8000'
$env:RUN_DB_TESTS = '1'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The repository rollback test also requires DATABASE_URL in the process; the normal runtime loads it privately from the ignored file. It can be run without copying the URL into shell history:

```powershell
.\.venv\Scripts\python.exe -c 'import os,unittest; from app.config.settings import get_settings; os.environ["DATABASE_URL"]=get_settings().database_url; result=unittest.TextTestRunner().run(unittest.defaultTestLoader.discover("tests")); raise SystemExit(not result.wasSuccessful())'
```

From `frontend/`, with installed Microsoft Edge:

```powershell
$env:UI_BASE_URL = 'http://127.0.0.1:5173'
npm run test:e2e
npm run build
```

Tests create retained synthetic imports and correction history in Neon. They do not delete data. Screenshots and traces are under ignored `frontend/test-results/`.

## Troubleshooting

- Readiness 503: verify the Neon project is active, the URL is current, DNS/network access works, and TLS parameters are intact. Do not paste the URL into chat or logs.
- UI API/proxy error: start the backend and ensure API_TARGET matches its port, then restart Vite.
- Python not found: select an installed supported interpreter for uv venv. The Windows `py` launcher on this machine does not list the available managed interpreter; uv was verified.
- Native startup needs no Docker Desktop. The alternative Docker API command is `docker compose --env-file .env.local up --build --no-deps api`; the Dockerfile README packaging issue was fixed, but Docker itself could not be built here because its engine was unavailable.
- No low-balance estimate: configure a threshold and provide complete, ordered, reconciled balances. Loan-app subtype attribution remains unavailable without a validated catalogue.

Production identity, retention/deletion, recovery, and lender/privacy reviews remain gated. Local synthetic acceptance is not authorization for real customer data or public hosting.
