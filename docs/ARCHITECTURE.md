# Architecture

## Status and scope

This document locks the v1 architecture direction for the project. It was reviewed against the product requirements in [`SPEC.md`](../SPEC.md). The repository implements Phase 1 ledger foundations and Phase 2 deterministic narration interpretation in a local synthetic-data-only backend; later phases and production controls remain design direction, not implementation claims.

V1 is a local, single-tenant, synthetic-data analyst tool built as one modular monolith. It provides a bounded synchronous CSV ingestion API and deterministic ledger summaries. It does not handle real customer statements, connect to Account Aggregator (AA), call external services, use an LLM, or make lending decisions. Production use is blocked on the controls in [Production gate](#production-gate).

## Architecture decisions

| Area | V1 decision | Why |
| --- | --- | --- |
| Backend runtime | Python 3.11–3.15 (local QA on 3.11) | Exact decimal parsing and calculation are first-class; one runtime supports the API and pipeline. Pin dependencies in a lockfile when implementation begins. |
| API framework/contracts | FastAPI with Pydantic request/response models; generated OpenAPI is the contract source | Typed boundary, validation, and a machine-readable frontend contract without maintaining a second API schema. |
| Persistence | PostgreSQL 18, SQLAlchemy, Alembic | Relational foreign keys protect provenance links; numeric columns support exact stored money; migrations make schema changes reviewable. |
| Money | `NUMERIC(18,2)` in PostgreSQL; decimal strings on JSON boundaries; Python `Decimal` in calculations | Prevents binary float drift. Inputs with more than two fractional digits are row errors, never rounded. |
| Frontend | No UI required for Phase 1. Phase 4 uses React + TypeScript + Vite and consumes generated OpenAPI types. | Keeps the ledger contract ahead of the review experience and avoids duplicate business rules. |
| Authentication | No auth provider in v1. API is local-only and synthetic-data-only. | An auth bypass is acceptable only because the v1 deployment is not network-accessible and cannot accept real customer data. This is not a production control. |
| External APIs | None | No AA, bureau, bank, identity, or model provider is needed to parse supplied synthetic CSV files. |
| LLM/ML | None in v1 | Phase 1 is deterministic. Later inference must remain isolated and may fall back to unknown/review-needed. |
| Background jobs | None in v1 | Imports are bounded and processed synchronously. A queue would add operational failure modes without a demonstrated workload need. |
| Hosting | Local Docker Compose for development: API bound to loopback; PostgreSQL may be the local container or the already-linked Neon development database. **Dev/test exception (approved 2026-12-30):** Neon is for synthetic-data-only development/testing. Its URL is supplied from ignored `.env.local`; only `DATABASE_URL` is passed into the API container. No public API deployment in v1. | Keeps the API local and synthetic-only while enabling PostgreSQL integration testing without local Docker. |
| File/object storage | None | The app does not retain uploaded file blobs. It stores ordered source cell values needed to explain parsed rows. |

The major runtime versions above are architecture targets, not dependency lock entries. Before implementation, confirm compatible releases and pin exact versions. FastAPI's release notes record Python 3.15 support, and PostgreSQL 18 is currently supported by the PostgreSQL project: [FastAPI release notes](https://fastapi.tiangolo.com/release-notes/), [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/).

## Component map

```text
Browser/client (later analyst UI)
          |
          | versioned JSON / multipart CSV, OpenAPI contract
          v
FastAPI routes -> application services -> domain pipeline
                          |                   |
                          +---- repositories -+
                                  |
                            PostgreSQL 18
```

There is one backend process and one relational database. The API layer handles transport, request limits, and response shaping. Application services coordinate the import/read use cases. Domain modules own deterministic parsing, normalization, validation, and aggregation rules. Repositories own SQL only. Domain code does not import FastAPI or SQLAlchemy.

## Folder structure

```text
backend/
  app/
    api/v1/              HTTP routes and API error mapping only
    contracts/           Pydantic request/response contracts; money as decimal strings
    domain/              Canonical types, enums, and pure business rules
    ingestion/           CSV decoding, mapping application, and raw-row capture
    normalization/       Dates, exact amounts, direction, balances, and canonical rows
    validation/          Row checks, duplicate flags, ordering checks, reconciliation
    interpretation/      Deterministic narration and rail rules with explanations
    metrics/             Deterministic monthly ledger summaries and evidence assembly
    services/            Use-case orchestration and transaction boundaries
    repositories/        SQLAlchemy queries and persistence mapping only
    config/              Runtime settings and immutable versioned CSV mapping profiles
  migrations/            Alembic schema migrations
  tests/                 Synthetic fixtures and focused tests, when implementation is assigned
frontend/                Phase 4 React/TypeScript/Vite analyst UI; no business calculations
  src/api/               Generated OpenAPI client and transport configuration
  src/features/          Statement, transaction, issue, and summary screens
  src/components/        Shared presentational components
  src/                    App shell and routing
  tests/                 UI tests, when implementation is assigned
docs/                    Product, architecture, contract, evaluation, and decision docs
```

Directories are introduced only when their phase is implemented. Do not create empty layers or abstract interfaces for hypothetical storage backends. In particular, routes must not contain metric or reconciliation logic, and frontend components must not recalculate financial metrics.

## Data flow

1. Client sends one CSV file and a versioned `mapping_id` to the upload endpoint.
2. API streams the body and enforces configured byte and row caps before unbounded buffering. No upload is written to logs or durable blob storage.
3. Ingestion checks the mapping and CSV structure. It preserves each header and cell as an ordered list of strings with its physical row number.
4. Normalization parses date and amount values using explicit mapping rules. Money is `Decimal`; amount scale is exactly two places. Ambiguous dates, amounts, or directions become issues, not guesses.
5. Validation checks required fields, currency, ordering, duplicate-looking rows, and running balances only when the mapping declares the convention and order needed for that check.
6. Deterministic Phase 2 interpretation derives cleaned narration, rail, counterparty clues, candidate category, rule strength, reason, and caveat. It cannot change raw narration, amount, direction, or source identity.
7. The import service writes the statement, all raw source rows, valid canonical transactions, and all issues in a single database transaction.
8. Monthly summaries are calculated deterministically from persisted transactions. They link included/excluded transaction IDs and issue IDs and state that Phase 1 does not remove self-transfers.
9. API responses serialize money as decimal strings and expose the schema/metric versions used.

### Import persistence policy

- A file that is structurally readable but contains row-level errors is stored as `accepted_with_issues`. Store every raw row and issue; store canonical transactions only for rows that normalize successfully.
- A file with invalid structure, missing required mapping, unsupported format, or unusable headers returns a file-level `422` without retaining the uploaded bytes or row content. Do not write a partial statement.
- V1 supports INR only. A file-level currency declaration other than INR returns `422`; a row-level currency conflict in an otherwise valid INR file is retained with `CURRENCY_MISMATCH` and excluded from metrics.
- An infrastructure/database failure rolls back every write for that import and returns a generic `503` with a request ID. Do not leave half an import.
- Re-uploading the same file creates a separate statement. V1 does not deduplicate imports or silently merge them. Duplicate-looking transaction rows within a statement are flagged, never removed.

## Database schema

All primary keys are UUIDs. Timestamps are UTC. Foreign keys are enforced by PostgreSQL. Raw row values are strings; no source cell is converted in the raw copy. Uploaded file bytes are not retained.

### `statements`

| Column | Type / rule |
| --- | --- |
| `statement_id` | UUID primary key |
| `source_filename` | Text, nullable |
| `input_format` | Text, currently `csv` |
| `mapping_id`, `mapping_version` | Text, required; refers to immutable versioned config in `backend/app/config/` |
| `schema_version` | Text, required |
| `status` | Check: `accepted`, `accepted_with_issues` |
| `currency` | `CHAR(3)`, nullable if not established by mapping |
| `observed_start`, `observed_end` | Date, nullable |
| `raw_row_count`, `parsed_row_count`, `invalid_row_count` | Non-negative integers |
| `created_at` | UTC timestamp |

No filename uniqueness constraint. No raw file checksum-based deduplication.

### `source_rows`

| Column | Type / rule |
| --- | --- |
| `statement_id` | UUID FK to `statements`, cascade on statement deletion |
| `row_number` | Positive integer; physical CSV row number |
| `raw_cells` | JSONB ordered array of `{column_index, header, value}`; values remain strings or null |
| `row_status` | Check: `parsed`, `invalid` |
| `created_at` | UTC timestamp |

Primary key is (`statement_id`, `row_number`). This preserves source column order and handles duplicate headers. Preservation means exact decoded header/cell text and order, not byte-for-byte CSV quoting or line endings.

### `transactions`

| Column | Type / rule |
| --- | --- |
| `transaction_id` | UUID primary key |
| `statement_id`, `source_row_number` | Composite FK to `source_rows`; unique pair |
| `transaction_date` | Date, required for a persisted transaction |
| `value_date` | Date, nullable |
| `amount` | `NUMERIC(18,2)`, non-negative; zero allowed and flagged as informational. The application rejects more than two fractional digits before database insertion so PostgreSQL cannot round them silently. |
| `direction` | Check: `credit`, `debit`, `unknown`; unknown rows are excluded from cash totals and linked to an issue |
| `balance` | `NUMERIC(18,2)`, nullable |
| `currency` | `CHAR(3)`, nullable |
| `raw_narration` | Text, nullable; exact decoded CSV cell text |
| `normalized_narration` | Text, nullable; raw narration remains authoritative |
| `payment_rail`, `counterparty`, `category`, `classification_method`, `confidence` | Nullable for legacy rows; Phase 2 stores explicit unknown outcomes when computed |
| `classification_reason`, `classification_caveat`, `classification_rule_version` | Text, nullable for legacy rows; explain every Phase 2 rule result |
| `transform_version` | Text, required |

Indexes: (`statement_id`, `transaction_date`, `source_row_number`) for stable browsing and summaries. Source order remains defined by `source_row_number`; metric ordering does not rewrite source order.

### `validation_issues`

| Column | Type / rule |
| --- | --- |
| `issue_id` | UUID primary key |
| `statement_id` | UUID FK to `statements` |
| `source_row_number` | Optional composite FK to `source_rows` |
| `transaction_id` | Optional FK to `transactions` |
| `stage` | Text/check: ingestion, parsing, normalization, validation, reconciliation, aggregation |
| `severity` | Text/check: info, warning, error |
| `code` | Stable text code |
| `field` | Nullable text |
| `message` | Human-readable, redacted explanation |
| `expected`, `observed` | JSONB nullable; do not include raw narration or account identifiers |
| `rule_version` | Text, required |
| `created_at` | UTC timestamp |

Indexes: (`statement_id`, `severity`, `code`) and (`statement_id`, `source_row_number`). Issues are append-only for an import; later context may add another issue but does not erase the original observation.

No monthly-summary table in v1. Summary values are cheap to recompute from the authoritative transaction ledger and are returned with metric version and evidence links. Add persistence/caching only after measured need.

## API contract

Base path: `/api/v1`. FastAPI-generated OpenAPI is the single source for HTTP schemas. All error responses use a stable problem shape: `code`, safe `message`, optional `field`, optional `source_row_number`, and `request_id`. Never include raw statement contents in errors. All monetary JSON values are decimal strings, never JSON floating-point numbers.

| Method and path | Purpose | Success / main errors |
| --- | --- | --- |
| `POST /statements` | Multipart CSV upload; required `mapping_id` and `mapping_version` | `201` with statement summary for accepted or accepted-with-issues; `413` over configured cap; `415` unsupported media type; `422` file/mapping invalid; `503` database unavailable |
| `GET /statements/{statement_id}` | Statement status, metadata, and issue counts | `200`; `404` unknown ID |
| `GET /statements/{statement_id}/transactions` | Paginated ledger rows and Phase 2 narration clues/reasons/caveats; optional date and direction filters | `200`; `404` unknown statement; `422` invalid filter |
| `GET /statements/{statement_id}/issues` | Issues, optionally filtered by severity/code | `200`; `404` unknown statement; `422` invalid filter |
| `GET /statements/{statement_id}/monthly-summary` | Phase 1 monthly credits, debits, and net cash flow with caveats/evidence | `200`; `404` unknown statement |
| `GET /statements/{statement_id}/cash-flow-analysis` | Phase 3 recurring-flow estimates, FOIR/surplus, burn, cash ratio, return and review indicators, with evidence and unavailable reasons | `200`; `404` unknown statement |

Pagination uses `limit` (default 100, maximum 500) and `offset` (default 0). Transaction response order is `transaction_date ASC NULLS LAST, source_row_number ASC`; source row order is always available and used for reconciliation. Lists report total count and returned range. Filtering never changes stored source order.

There is no public API, auth endpoint, account endpoint, or deletion endpoint in v1. Phase 4 adds local-only category corrections and append-only audit history as specified in corrections-and-audit.md. The API is local-only and the only supported principal is the local developer. Any move beyond local synthetic use requires replacing that boundary before enabling data access.

## Deterministic and probabilistic logic

V1 has no probabilistic or LLM behavior. Authentication, CSV parsing, normalization, validation, persistence, balance math, and monthly totals are deterministic application code. No module can call a model provider.

Phase 2 narration/categorization rules live in the dedicated interpretation module and return a candidate label, rule version, transaction/source-row evidence, confidence/unknown state, reason, and caveat. They cannot write to repositories or change transaction amounts/directions. If a probabilistic model is ever considered later, isolate it behind that module; timeout, unavailable model, or low confidence must yield unknown/review-needed while deterministic ledger outputs remain usable.

## Failure modes and handling

| Failure | Handling |
| --- | --- |
| Wrong media type | `415`; no statement created. |
| Upload exceeds byte cap | Stop while streaming; `413`; delete temporary upload; no raw data logged. |
| Row count exceeds cap | Stop parsing; `413`; no partial statement written. |
| Invalid CSV structure or mapping | `422` with safe, row/field-level explanation where possible; no partial statement. |
| Invalid individual rows | Persist raw row plus issue; valid rows may be stored; statement is `accepted_with_issues`. |
| Ambiguous date, amount, or direction | Preserve source row; emit issue; do not guess or normalize that field. |
| Balance convention missing | Mark reconciliation unavailable; do not apply an assumed formula. |
| PostgreSQL unavailable/timeout | `503`; rollback; no partial import; client may retry as a new import. |
| Unexpected internal error | Roll back; return generic `500` and request ID; keep financial values out of logs. |
| Read query fails | Generic `503`; no raw SQL or data in error response. |
| Repeated upload | Create a separate statement; no silent deduplication. |

Initial caps: 10 MiB per upload and 50,000 data rows. These are local-v1 guardrails and must be measured against the intended development hardware before implementation. A 30-second processing deadline applies to synchronous ingestion; timeout rolls back the import. These values are not production service-level objectives.

The single PostgreSQL instance is a known single point of failure. V1 makes no high availability, backup, or recovery promise because it is local and synthetic-only. Production requires a recovery design.

## Production gate

Do not process real customer statements or expose the service beyond local development until all of the following have an approved design and implementation:

- Lender-approved OIDC authentication, authorization, and tenant/account isolation.
- Encryption in transit and at rest, secrets/key management, and protected backups.
- Retention/deletion policy and auditable data access/correction records.
- Secure upload/parser controls, privacy-safe logs, monitoring, and incident handling.
- Availability, recovery, and operational ownership.
- Appropriate privacy, security, and lender-policy review.

The identity provider, hosting platform, and production database operations are deliberately not selected in this local-only architecture. They depend on the lender environment and cannot be safely inferred from the current Phase 1 implementation.

## Risks and accepted trade-offs

- Synchronous import can occupy the API worker; strict upload/row/time limits keep v1 bounded. Add a job queue only after measured import sizes or latency require it.
- Local PostgreSQL has no HA or backups; acceptable only with synthetic development data.
- No auth provider means no remote use; this is an explicit boundary, not a production posture.
- Two-decimal `NUMERIC(18,2)` rejects inputs with extra precision instead of rounding. If supported bank exports need a different scale, update the mapping and schema contract deliberately.
- Repeated upload creates another statement. A future authenticated multi-user workflow may add idempotency keys after defining tenant scope and retry semantics.

## Related documents

See [data model](data-model.md), [CSV input contract](csv-input-contract.md), [validation](validation-and-reconciliation.md), [metrics](metrics-and-evidence.md), and [open decisions](decisions.md).

## Analyst UI implementation

The local React/TypeScript/Vite workspace proxies `/api` to the loopback FastAPI service. It uses generated OpenAPI TypeScript contracts and renders decimal amounts directly. No credentials are exposed to frontend environment variables. Added read-only endpoints `GET /api/v1/statements` (limit 20 default, max 100, offset pagination, newest first) and `GET /api/v1/statements/{id}/source-rows/{row_number}` allow browsing and inspection of invalid source rows. No new service or persistence table is needed.

Python support now includes 3.11 through 3.15 so the verified native runtime is installable on the development machine; the existing container target is retained. Settings can load the ignored root `.env.local` for Neon without shell credential copying.

Phase 3 exposes versioned on-demand cash-flow indicators with Decimal calculations and no new persisted summary table. Phase 4 implements CSV upload, saved-statement browsing, page-local narration search, direction/severity filters, and source/metric evidence inspection. Auditable corrections and production controls remain deferred; browser visual verification remains outstanding.

## Phase 4 local correction implementation

The user requested completion of Phase 4. Added classification_corrections via Alembic 0003_classification_audit to retain the original derived classification snapshot, old/new labels, required reason, fixed local_developer actor and UTC timestamp. Triggers forbid update/delete of history. POST/GET transaction-scoped correction routes use a row lock and expected-category check. Corrections change derived category fields only; raw source and ledger values remain unchanged. This local development principal provides no production authentication or authorization. See corrections-and-audit.md and phase-4-review.md.

Statement-list summaries now use grouped database queries to avoid per-statement network round trips. Playwright is a development-only test dependency using installed Edge; it adds no runtime service or provider.

## Final review fixes and runtime evidence

Final review verified native packaging from declared dependencies and recorded exact Windows/Python 3.11 development versions in backend/requirements.lock. RUN_LOCALLY.md is the canonical setup runbook. Docker packaging now copies its required README; Docker engine/build verification remains unavailable here.

Request size enforcement raises a multipart parsing exception on overflow so no truncated upload can reach ingestion; parser exception cleanup closes spooled files. Import persistence flushes and checks remaining budget before commit. A completed commit is returned as success without another deadline check or database refresh that could incorrectly report a failed import after persistence. Commit latency is subject to PostgreSQL transaction semantics; the local processing guard is not a strict network SLA. Blank physical CSV records are retained and flagged invalid, not silently dropped.

The user-facing UI now includes a high-level About Us route at `/about`. Lightweight browser-history navigation preserves the workspace state without another framework or service. The UI refresh changes presentation and wording only; all financial calculations and candidate evidence remain backend-provided. Synthetic-only and production-gate boundaries remain in force.

The reference-led dashboard adds monthly chart percentage fields to the summary contract. Scaling is calculated in the metrics module with Decimal and returned as strings; the frontend renders these projections and existing financial values without duplicating calculations. No service, runtime dependency, or provider is added.
