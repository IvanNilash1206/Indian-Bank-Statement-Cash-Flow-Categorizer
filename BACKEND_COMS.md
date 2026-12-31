# Backend Communications

## Build assignment queue

Current progress: Phase 3 implementation is in progress. The last combined Neon regression run passed 33 tests. A subsequent focused run passed 3 cash-flow tests after adding income variability and calendar-day balance carry-forward. Phase 3 is not yet closed: policy configuration, broader indicator coverage, and final contract review remain outstanding.

Files changed in this continuation: `backend/app/metrics/cash_flow_analysis.py`, `backend/tests/test_cash_flow_analysis.py`, `docs/metrics-and-evidence.md`, and this progress log. Changes add Decimal variability, correct balance averages across dates without transactions, reject ordering/currency gaps for balance reconstruction, and explicitly return unavailable for unsupported loan-app attribution. No migration or customer data access was needed.

Follow [`TODO.md`](TODO.md) in phase order. **Phases 0, 1, and 2 are verified complete against Neon.** The next backend assignment is Phase 3 cash-flow patterns and indicators. Preserve synthetic-data-only behavior and source-row/raw-cell traceability. For each assignment, record exact files changed, assumptions, commands/checks, outcomes, and blockers here. Coordinate database-owned changes through `DATABASE_COMS.md`.

## Conversation 6: Walking-skeleton review findings

Historical review findings follow. Conversation 7 records the implementation that addresses them; runtime verification remains outstanding.

Read-only review notes against `AGENTS.md`, `SPEC.md`, `docs/ARCHITECTURE.md`, and the walking-skeleton acceptance criteria. These are findings to confirm; they are not fixes or claims that changes have been made.

### P2 — Upload byte cap is applied after multipart parsing

**File:** `backend/app/api/v1/statements.py`, around lines 35–60 and 74–83.

FastAPI/Starlette creates `UploadFile` through multipart parsing before `_read_bounded_csv` reads chunks and enforces `max_upload_bytes`. The route caps the bytes copied into its own buffer, but does not cap the incoming multipart body before the parser spools it. Large or concurrent requests can consume temporary disk/resources beyond the declared cap. Enforce a body limit at the ASGI/server boundary or use another bounded upload path; a `Content-Length` check alone must also handle missing/chunked lengths.

### P2 — The 30-second deadline does not cover the whole ingestion path

**Files:** `backend/app/services/statement_service.py`, around lines 79–165; `backend/app/ingestion/csv_reader.py`, around lines 113–119; `backend/app/repositories/statement_repo.py`, around lines 34–39.

The deadline is checked only while iterating CSV records. Normalization, statement validation, response preparation, and database persistence have no remaining-deadline checks. The SQL statement timeout is per database statement and does not enforce a single end-to-end 30-second import deadline. Even after the `SET LOCAL` issue is fixed, a request may exceed the documented deadline and still commit. Carry the remaining budget through each stage and ensure expiration rolls back the transaction.

### P2 — CSV source row numbers diverge for quoted multiline cells

**File:** `backend/app/ingestion/csv_reader.py`, around lines 109–154.

`physical_row_number` increments once per parsed CSV record. A valid quoted cell containing a newline spans multiple physical lines, so later source row numbers will be lower than their actual physical line numbers. The architecture requires physical source-row identity. Use the reader's line position to record each record's starting physical line (or redefine and document the contract as logical record numbering before relying on it).

### P2 — Malformed CSV quoting may be accepted instead of rejected

**File:** `backend/app/ingestion/csv_reader.py`, around line 56.

`csv.reader` is created without `strict=True`, so Python's default parser can accept malformed quote sequences instead of raising `csv.Error`. That can bypass the documented file-level invalid-structure behavior and turn broken input into misleading normalized rows. Enable strict parsing and add a synthetic malformed-quoting case.

### P2 — Product status documentation still says no pipeline is implemented

**Files:** `README.md` around line 5 and line 236; root `SPEC.md` around line 11; `docs/README.md` around line 7; `docs/ARCHITECTURE.md` around line 5 and line 25.

The walking skeleton now implements CSV ingestion, persistence, validation, and monthly summaries, but these documents still say the repository is only a scaffold and that no runtime/setup exists. Update the status wording to distinguish the implemented Phase 1 slice from planned categorization, later metrics, UI, and production controls.

### P2 — Build/test hygiene is incomplete

**Files:** `backend/pyproject.toml`, repository root.

The working tree contains generated `backend/**/__pycache__/*.pyc` files and there is no `.gitignore`, so bytecode artifacts can be committed accidentally. Also, the test code imports `httpx` and documents pytest commands, but neither `httpx` nor `pytest` is declared in a test/development dependency group. Add ignore rules and make the documented QA commands reproducible from declared dependencies.

### Review limits

This was a static review. No tests, container builds, migrations, or live API requests were run. The findings need confirmation through assigned checks after fixes; no implementation was changed by this review.

## Conversation 7: Phase 0 backend implementation

### Files changed

- `backend/app/main.py`: added an ASGI request-body cap for statement uploads before multipart parsing. The cap includes 64 KiB for multipart fields and boundaries and handles known `Content-Length` and streamed/chunked bodies.
- `backend/app/services/statement_service.py`: sends the absolute ingestion deadline to persistence and checks it after persistence before preparing the success response.
- `backend/app/validation/validator.py`: checks the shared deadline while iterating validation rows.
- `backend/app/repositories/statement_repo.py`: coordinated timeout fix recorded in `DATABASE_COMS.md`.
- `backend/pyproject.toml`: declared optional `test` dependencies (`httpx`, `pytest`) used by documented QA.
- `README.md`, `SPEC.md`, `docs/README.md`, `docs/ARCHITECTURE.md`: corrected implemented-versus-planned status.

### Assumptions and checks

- The request body limit is configured file bytes plus a fixed 64 KiB multipart allowance; the existing file reader still enforces the exact file-byte cap.
- Strict CSV parsing and physical starting-line tracking were already present in `csv_reader.py`; no duplicate implementation was needed.
- Static source review only. Tests, migrations, container startup, and live database/API checks were not run in this assignment.

### Outcome and blocker

- The previously identified backend code and status-documentation gaps are addressed in the working tree.
- Phase 0 remains unverified until documented synthetic QA commands and upload-limit cases are run against the local stack. Database reachability is recorded separately in `DATABASE_COMS.md`.

## Conversation 8: Synthetic QA results

### Files changed

- `backend/app/api/upload_limit.py`: extracted the ASGI upload limiter from the application entry point so it can be tested independently of database dependencies.
- `backend/tests/test_pipeline_unit.py`: corrected the stale blank-line test description and added malformed CSV quoting coverage.
- `backend/tests/test_upload_middleware.py`: added a chunked-request body-cap test.

### Commands and outcomes

- `python -m unittest discover -s tests -v` from `backend/`: **16 tests passed; 1 API integration test class skipped** because `127.0.0.1:8000` was unavailable.
- `python -m pytest`: unavailable because `pytest` is not installed in the provided Python 3.11 environment. The project declares Python 3.15 and the current test extra is installable with a supported interpreter.
- `docker compose up --build -d` and subsequent `docker info`: blocked because the Docker Desktop Linux engine pipe is unavailable. Docker Desktop was launched but its engine did not become available.

### Outcome and blocker

- Parser and request-body limiter unit coverage passes.
- Persistence, migration, and HTTP integration behavior remain unverified until Docker Desktop’s engine is available. No database credentials or customer data were used.

## Conversation 9: Neon-backed Phase 1 verification

### Files changed

- `backend/app/config/settings.py`: normalize standard Neon `postgresql://` and `postgres://` URLs to SQLAlchemy’s psycopg 3 dialect.
- `compose.yaml`: allow `DATABASE_URL` from Compose interpolation while keeping the local PostgreSQL fallback.
- `backend/README.md`: document `docker compose --env-file .env.local up --build --no-deps api` for Neon; only the URL is passed into the API.
- `docs/ARCHITECTURE.md`, `docs/decisions.md`: clarify the existing Neon synthetic-data development/testing exception and `.env.local` setup.
- `backend/tests/test_repository_atomicity.py`: verify database rollback after a synthetic foreign-key failure.

### Commands/checks and outcomes

- Read-only Neon connectivity: `SELECT 1` passed using the existing ignored `.env.local` URL. No connection string was printed.
- Alembic upgrade applied `0001_initial_ledger` to the previously empty linked Neon database. `alembic current` reports `0001_initial_ledger (head)`.
- API ran on `127.0.0.1:8000` with Neon. The synthetic HTTP integration suite passed (8 tests), including upload caps, validation, persistence, reads, and summaries.
- PostgreSQL rollback test passed (1 test); the intentionally failed synthetic transaction left no statement record.
- Local unit suite passed (16 tests; the API class skipped when the server was unavailable).
- `docker compose --env-file .env.local config --quiet` passed.

### Assumptions and limits

- `.neon` has linked project/branch context and `.env.local` has the Neon URL. Neon CLI status could not create its user-profile lock under sandbox restrictions; the database was independently verified with `SELECT 1`, migration, and API checks.
- Runtime checks used available Python 3.11 with temporary dependencies because Python 3.15 is not installed. Dependencies and credentials were not written into the repository.
- API integration tests created synthetic fixture statements in Neon; those remain as synthetic development data because the API has no deletion endpoint.

## Conversation 10: Phase 2 narration interpretation

### Files changed

- `backend/app/interpretation/narration.py`, `evaluation.py`: added versioned deterministic rail/narration parsing, curated aliases, candidate categories, heuristic confidence labels, reasons, and caveats; added per-category precision/recall and confusion reporting for labeled fixtures.
- `backend/app/domain/models.py`, `backend/app/repositories/models.py`, `backend/app/repositories/statement_repo.py`, `backend/app/contracts/transactions.py`, `backend/app/services/statement_service.py`: carry explanation and rule version through ingestion, persistence, and transaction responses.
- `backend/migrations/versions/0002_phase_2_narration.py`: additive nullable explanation fields for transactions.
- `backend/app/config/mappings.py`: bumped canonical schema version to `1.1.0`.
- `backend/tests/fixtures/narration_labeled.json`, `backend/tests/test_narration_rules.py`, `backend/tests/test_api_integration.py`: added synthetic rule evaluation and API persistence coverage.
- `README.md`, `SPEC.md`, `backend/README.md`, `docs/ARCHITECTURE.md`, `docs/data-model.md`, `docs/decisions.md`, `docs/evaluation.md`, `docs/narration-and-categorization.md`, `docs/README.md`, `TODO.md`: updated status, contracts, and Phase 2 results.

### Checks and outcomes

- Applied `0002_phase_2_narration` to Neon.
- `python -m unittest discover -s tests -v` against the loopback API and Neon: **30 tests passed**, including the API integration and rollback tests.
- Labeled narration fixture: 11/11 expected outputs; 2/11 remain unknown/review-needed by design.
- Runtime used Python 3.11 because Python 3.15 is not installed; test dependencies were temporary and not written into the repository.

### Caveat

- These rules describe textual evidence, not transaction purpose or borrower behavior. Contextual recurrence and underwriting metrics remain Phase 3 work.

## Phase 3 completion and analyst support

Owned changes: app/metrics/cash_flow_analysis.py, contracts/cash_flow.py, config/settings.py, services/statement_service.py, api/v1/statements.py, repositories/statement_repo.py, contracts/statements.py, tests/test_cash_flow_analysis.py and test_api_integration.py, plus architecture/metric/setup/status docs.

Completed recurrence, Decimal income variability, FOIR/surplus, return counts, cash numerator/denominator, monthly betting candidate totals, reconstructed EOD balances, configurable low-balance counts and longest runs. Version 1.1.0 exposes unknown/unavailable reasons and coverage caveats. Loan-app attribution is explicitly unavailable without a validated catalogue. Native Python 3.11–3.15 is now installable to reflect tested runtime; settings load ignored root .env.local for Neon.

Added read-only paginated statement listing and individual raw source-row lookup, including invalid rows, for analyst review. Full suite: 34 passed against loopback API/Neon. Final focused route and low-threshold checks: 4 passed. No customer data or external messages were used. No new migration was needed for Phase 3 or UI support.

## Phase 4 correction/audit and hardening completion

Owned contracts/corrections.py, domain/corrections.py, services/correction_service.py, repositories/correction_repo.py, models.py, migration 0003_classification_audit, transaction correction/history routes, batched list-summary queries, test_api_integration.py and test_correction_audit_db.py. User requested completion of remaining Phase 4; correction scope/actor/immutability are defined in docs/corrections-and-audit.md before implementation.

Migration applied to synthetic Neon database. Category corrections lock rows, check expected category, persist previous snapshot/reason/actor/time, and update derived fields atomically. Database triggers reject history update/delete. Tests confirm stale 409, cross-statement 404, unchanged raw cells/money/direction and gross summaries. Full backend run: 35 passed, 1 conditional rollback test skipped due to missing process flag; that rollback test then passed separately with the same ignored Neon URL loaded privately.

Privacy/security/operations/policy review recorded in docs/phase-4-review.md. Local synthetic acceptance complete; real-data/public-hosting gate remains closed. No data was deleted, no credentials printed, no external messages sent.

## Final project review

Verified fresh backend/.venv installation, Neon migration head 0003_classification_audit, 36 backend tests (no skips), 4 Edge browser tests and frontend build. Fixed oversized streamed upload abort, post-commit failure reporting, retained blank CSV rows, missing Docker packaging README, reconciliation deadline checks, and non-JSON proxy error recovery. Setup is consolidated in RUN_LOCALLY.md; exact tested backend development dependencies are in backend/requirements.lock. Docker build remains unverified because its engine is unavailable. Runtime stays local and synthetic-only; no real data or public deployment is authorized.

Reference-led UI support: owned metrics/monthly_summary.py, contracts/summary.py, services/statement_service.py and tests/test_chart_projection.py. Added common-scale Decimal chart projection strings; ledger formulas and values unchanged. Regenerated OpenAPI. No database migration or new dependency.

Final chart projection regression run: 38 synthetic backend tests passed against Neon, including exact Decimal chart scaling, existing ledger arithmetic, corrections, and immutable audit history.
