# Ledger Backend (Phases 1–4)

Local, single-tenant, **synthetic-data-only** FastAPI + PostgreSQL backend implementing ledger ingestion, narration candidates, cash-flow indicators, and audited local category corrections described in [`../docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md).

> **Warning:** This service has no authentication, no encryption-at-rest layer, no retention/deletion controls, and is bound to loopback (`127.0.0.1`) for local development only. Do **not** submit real customer bank statements, credentials, or account identifiers.

See [Run locally with Neon](../RUN_LOCALLY.md) for the verified Windows setup. Docker is optional.

## Stack

- **Runtime:** Python 3.11–3.15 (verified locally on 3.11)
- **API:** FastAPI + Pydantic v2 (OpenAPI generated at `/openapi.json`)
- **Database:** PostgreSQL 18 + SQLAlchemy 2.x + Alembic
- **Money:** Python `Decimal`, PostgreSQL `NUMERIC(18,2)`, JSON decimal strings (`"1250.00"`). Excess precision (>2 fractional digits) is rejected as a row error and never rounded.
- **Narration rules:** deterministic rule set `narration-rules-1.0.0+aliases-1.0.0`; candidate labels include reasons and caveats, and unsupported cases remain review-needed.

## Start locally with Docker Compose

For the local PostgreSQL container, run from the repository root:

```bash
docker compose up --build
```

Services bind strictly to loopback:

- API: `http://127.0.0.1:8000`
- OpenAPI docs: `http://127.0.0.1:8000/docs`
- PostgreSQL: `127.0.0.1:5432`

To use the linked Neon project from the ignored root `.env.local`, pass that file for Compose interpolation and start only the API service. The file contains other local integration variables, but Compose passes only the explicitly listed variables to the API container:

```bash
docker compose --env-file .env.local up --build --no-deps api
```

The API converts standard `postgresql://` or `postgres://` URLs to the installed psycopg 3 SQLAlchemy dialect. Neon remains synthetic-data-only and the API remains loopback-bound.

Optional local environment overrides (never commit real secrets):

| Variable | Local dev default |
| --- | --- |
| `POSTGRES_DB` | `fintech_ledger` |
| `POSTGRES_USER` | `ledger` |
| `POSTGRES_PASSWORD` | `ledger_local_dev_only` |
| `MAX_UPLOAD_BYTES` | `10485760` (10 MiB) |
| `MAX_DATA_ROWS` | `50000` |
| `INGESTION_TIMEOUT_SECONDS` | `30` |
| `LOG_LEVEL` | `INFO` |

On container start, the API runs `alembic -c migrations/alembic.ini upgrade head` and then launches Uvicorn. Compose reports the API healthy only after `GET /ready` confirms PostgreSQL connectivity.

## Database migrations

```bash
# Run from backend/
alembic -c migrations/alembic.ini upgrade head
alembic -c migrations/alembic.ini current
```

Migration head is `0003_classification_audit`. Ledger and classification fields are extended by append-only `classification_corrections` history.

- `statements`
- `source_rows` (composite PK: `statement_id`, `row_number`; preserves ordered `raw_cells`)
- `transactions` (composite FK + unique constraint on `statement_id`, `source_row_number`)
- `transactions` narration fields (normalized text, rail, candidate counterparty/category, rule confidence, reason, caveat, and rule version)
- `validation_issues` (append-only issues linked to statement, optional source row, optional transaction)

## Synthetic QA

From `backend/`, install the declared test extras and run the focused test suite:

```bash
python -m pip install -e ".[test]"
python -m pytest
```

The API integration tests target the local Compose stack and use synthetic fixtures only. They can also be run directly with `python tests/test_api_integration.py -v` after starting Compose.

## Supported CSV mapping

- **`mapping_id`:** `synthetic_in_standard`
- **`mapping_version`:** `1.0.0`
- **`schema_version`:** `1.1.0` (adds Phase 2 classification explanations; existing statements retain their original version)
- **`transform_version`:** `1.0.0`
- **`rule_version`:** `1.0.0`
- **`metric_version`:** `1.0.0`
- **Currency:** `INR` only (non-INR row values are retained with `CURRENCY_MISMATCH` and excluded from cash totals)
- **Encoding & delimiter:** `utf-8-sig` (UTF-8 with optional BOM), `,` (RFC 4180 CSV)
- **Header policy:** exact header names (whitespace trimmed for matching only; raw header strings preserved verbatim in `raw_cells`). Duplicate or unnamed headers are rejected with HTTP `422`.
- **Physical row numbering:** header row is physical row `1`; first data row is `2`.

### Columns

| Column | Required | Format / rules |
| --- | --- | --- |
| `transaction_date` | Yes | Strict ISO-8601 `YYYY-MM-DD` |
| `amount` | Yes | Unsigned decimal, non-negative, max 2 fractional digits (no rounding, no currency symbols/commas/signs/scientific notation) |
| `direction` | Yes | Case-insensitive `CR`/`CREDIT` -> `credit`, `DR`/`DEBIT` -> `debit`. Unrecognized non-empty token -> `unknown` with `AMBIGUOUS_DIRECTION` issue (excluded from totals) |
| `narration` | Yes (header) | Preserved verbatim in `raw_narration`; empty cell emits warning `MISSING_REQUIRED_FIELD` |
| `value_date` | No | Strict ISO-8601 `YYYY-MM-DD` when present |
| `balance` | No | Signed decimal (negative overdraft allowed), max 2 fractional digits; missing emits `MISSING_BALANCE` warning |
| `currency` | No | Defaults to `INR`; non-`INR` value emits `CURRENCY_MISMATCH` error and excludes row from totals |

### Ordering & reconciliation convention

- **Ordering:** `chronological` (expected ascending `transaction_date` in physical CSV order). Out-of-order rows emit `OUT_OF_ORDER_ROW` warnings; source order is never rewritten.
- **Reconciliation convention:** `post_transaction_chronological`
- **Formula:** `expected_current_balance = previous_balance + credit_amount - debit_amount`
- **Tolerance:** `0.00` (exact decimal match)
- **Breaks:** invalid rows, missing/invalid balances, `unknown` direction, or `CURRENCY_MISMATCH` break the chain so no cascading false mismatches are emitted. Statement `reconciliation_status` is `mismatch_detected`, `reconciled` (at least one checked pair and no breaks), or `unavailable`.

## API endpoints

| Method & Path | Purpose | Main Status Codes |
| --- | --- | --- |
| `GET /health` | Process liveness | `200` |
| `GET /ready` | Database readiness (`SELECT 1`) | `200`, `503` |
| `POST /api/v1/statements` | Multipart CSV upload (`file`, `mapping_id`, `mapping_version`) | `201`, `413`, `415`, `422`, `503` |
| `GET /api/v1/statements/{statement_id}` | Statement metadata, row counts, reconciliation status, issue counts | `200`, `404`, `503` |
| `GET /api/v1/statements/{statement_id}/transactions` | Paginated transactions (`limit` 1..500 default 100, `offset` >= 0, `date_from`, `date_to`, `direction`) | `200`, `404`, `422`, `503` |
| `GET /api/v1/statements/{statement_id}/issues` | Paginated issues (`limit` 1..500 default 100, `offset` >= 0, `severity`, `code`) | `200`, `404`, `422`, `503` |
| `GET /api/v1/statements/{statement_id}/monthly-summary` | Deterministic monthly credits, debits, net cash flow, evidence IDs, issue IDs, and Phase 1 transfer caveat | `200`, `404`, `503` |
| `GET /api/v1/statements/{statement_id}/cash-flow-analysis` | Phase 3 recurring flows and evidence-backed cash-flow indicators | `200`, `404`, `503` |

All error responses use the stable problem shape: `code`, `message`, `field`, `source_row_number`, `request_id`.

## Native local runtime with Neon

From `backend/`, create a virtual environment, install `python -m pip install -e ".[test]"`, run `alembic -c migrations/alembic.ini upgrade head`, then `uvicorn app.main:app --host 127.0.0.1 --port 8000`.

Settings load the ignored root `.env.local`, then a working-directory `.env`; process variables take precedence. Keep DATABASE_URL on the backend only. To enable low-balance counts and longest runs, set `LOW_BALANCE_THRESHOLD` to a nonnegative decimal string, such as a synthetic policy test threshold. Without it those results remain unavailable. Reconciled complete balances are required. Balance reconstruction is bounded to 3,660 days.

Phase 3 uses `cash-flow-indicators-1.1.0`. Short-term loan-app identification remains unavailable because no validated alias catalogue exists. Returned candidate totals do not establish absence of unrecognized activity.
