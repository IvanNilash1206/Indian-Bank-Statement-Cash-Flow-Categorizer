# Architecture

## Status and scope

This document locks the v1 architecture direction for the proposed project. It was reviewed against the product requirements in [`SPEC.md`](SPEC.md), whose full current content is maintained at the repository root in [`../SPEC.md`](../SPEC.md). The repository is still a scaffold: this is a design decision, not an implementation claim.

V1 is a local, single-tenant, synthetic-data analyst tool built as one modular monolith. It provides a bounded synchronous CSV ingestion API and deterministic ledger summaries. It does not handle real customer statements, connect to Account Aggregator (AA), call external services, use an LLM, or make lending decisions. Production use is blocked on the controls in [Production gate](#production-gate).

## Architecture decisions

| Area | V1 decision | Why |
| --- | --- | --- |
| Backend runtime | Python 3.15 | Exact decimal parsing and calculation are first-class; one runtime supports the API and pipeline. Pin dependencies in a lockfile when implementation begins. |
| API framework/contracts | FastAPI with Pydantic request/response models; generated OpenAPI is the contract source | Typed boundary, validation, and a machine-readable frontend contract without maintaining a second API schema. |
| Persistence | PostgreSQL 18, SQLAlchemy, Alembic | Relational foreign keys protect provenance links; numeric columns support exact stored money; migrations make schema changes reviewable. |
| Money | `NUMERIC(18,2)` in PostgreSQL; decimal strings on JSON boundaries; Python `Decimal` in calculations | Prevents binary float drift. Inputs with more than two fractional digits are row errors, never rounded. |
| Frontend | No UI required for Phase 1. Phase 4 uses React + TypeScript + Vite and consumes generated OpenAPI types. | Keeps the ledger contract ahead of the review experience and avoids duplicate business rules. |
| Authentication | No auth provider in v1. API is local-only and synthetic-data-only. | An auth bypass is acceptable only because the v1 deployment is not network-accessible and cannot accept real customer data. This is not a production control. |
| External APIs | None | No AA, bureau, bank, identity, or model provider is needed to parse supplied synthetic CSV files. |
| LLM/ML | None in v1 | Phase 1 is deterministic. Later inference must remain isolated and may fall back to unknown/review-needed. |
| Background jobs | None in v1 | Imports are bounded and processed synchronously. A queue would add operational failure modes without a demonstrated workload need. |
| Hosting | Local Docker Compose for development: API and PostgreSQL bound to local interfaces. No public or hosted deployment in v1. | Makes the runtime reproducible while enforcing the synthetic-only boundary. |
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
6. The import service writes the statement, all raw source rows, valid canonical transactions, and all issues in a single database transaction.
7. Monthly summaries are calculated deterministically from persisted transactions. They link included/excluded transaction IDs and issue IDs and state that Phase 1 does not remove self-transfers.
8. API responses serialize money as decimal strings and expose the schema/metric versions used.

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
| `normalized_narration` | Text, nullable until Phase 2 |
| `payment_rail`, `counterparty`, `category`, `classification_method`, `confidence` | Nullable until later phases; unknown states remain explicit when computed |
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
| `GET /statements/{statement_id}/transactions` | Paginated transaction list; optional date and direction filters | `200`; `404` unknown statement; `422` invalid filter |
| `GET /statements/{statement_id}/issues` | Issues, optionally filtered by severity/code | `200`; `404` unknown statement; `422` invalid filter |
| `GET /statements/{statement_id}/monthly-summary` | Phase 1 monthly credits, debits, and net cash flow with caveats/evidence | `200`; `404` unknown statement |

Pagination uses `limit` (default 100, maximum 500) and `offset` (default 0). Transaction response order is `transaction_date ASC NULLS LAST, source_row_number ASC`; source row order is always available and used for reconciliation. Lists report total count and returned range. Filtering never changes stored source order.

There is no public API, auth endpoint, account endpoint, correction endpoint, or deletion endpoint in v1. The API is local-only and the only supported principal is the local developer. Any move beyond local synthetic use requires replacing that boundary before enabling data access.

## Deterministic and probabilistic logic

V1 has no probabilistic or LLM behavior. Authentication, CSV parsing, normalization, validation, persistence, balance math, and monthly totals are deterministic application code. No module can call a model provider.

Later narration/categorization rules belong in a dedicated interpretation module and must return a candidate label, rule/model version, evidence IDs, confidence/unknown state, and explanation. If a probabilistic model is ever added, isolate it behind that module; it cannot write to repositories or change transaction amounts/directions. Timeout, unavailable model, or low confidence must yield unknown/review-needed while deterministic ledger outputs remain usable.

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

The identity provider, hosting platform, and production database operations are deliberately not selected in this local-only architecture. They depend on the lender environment and cannot be safely inferred from the scaffold.

## Risks and accepted trade-offs

- Synchronous import can occupy the API worker; strict upload/row/time limits keep v1 bounded. Add a job queue only after measured import sizes or latency require it.
- Local PostgreSQL has no HA or backups; acceptable only with synthetic development data.
- No auth provider means no remote use; this is an explicit boundary, not a production posture.
- Two-decimal `NUMERIC(18,2)` rejects inputs with extra precision instead of rounding. If supported bank exports need a different scale, update the mapping and schema contract deliberately.
- Repeated upload creates another statement. A future authenticated multi-user workflow may add idempotency keys after defining tenant scope and retry semantics.

## Related documents

See [data model](data-model.md), [CSV input contract](csv-input-contract.md), [validation](validation-and-reconciliation.md), [metrics](metrics-and-evidence.md), and [open decisions](decisions.md).
