# Database Communications

## Build assignment queue

Follow [`TODO.md`](TODO.md) in phase order. **Phases 0, 1, and 2 are verified complete against the linked Neon development database.** Keep Neon limited to the approved synthetic-data-only development/testing exception; do not change the production gate. Record exact files changed, commands/checks, outcomes, and blockers here. Coordinate shared backend persistence changes through `BACKEND_COMS.md`.

## Conversation 6: Walking-skeleton review findings

Historical review finding follows. Conversation 7 records the persistence fix; runtime verification remains outstanding.

Read-only review notes against `AGENTS.md`, `SPEC.md`, `docs/ARCHITECTURE.md`, and the walking-skeleton acceptance criteria. These are findings to confirm; they are not fixes or claims that changes have been made.

### P1 — Upload persistence is likely to fail on parameterized `SET LOCAL`

**File:** `backend/app/repositories/statement_repo.py`, around line 38.

The repository executes `SET LOCAL statement_timeout = :timeout_ms` with a bound parameter. PostgreSQL's `SET` grammar accepts values as literals/identifiers, not a normal bind placeholder in this position. This likely raises a SQL syntax error on every import before the statement is inserted, and the API maps that SQLAlchemy error to `503`. Use a supported parameterized configuration function such as `set_config` or a safely validated literal. Confirm with an integration check once assigned. PostgreSQL documents the accepted `SET` value forms in its [SET command reference](https://www.postgresql.org/docs/current/sql-set.htm).

### Review limits

This was a static review. No tests, container builds, migrations, or live API requests were run. The findings need confirmation through assigned checks after fixes; no implementation was changed by this review.

## Conversation 7: Phase 0 persistence change

### Files changed

- `backend/app/repositories/statement_repo.py`: replaced unsupported `SET LOCAL statement_timeout = :value` binding with parameterized `SELECT set_config('statement_timeout', :timeout, true)`. The repository now receives the absolute monotonic ingestion deadline, reapplies the remaining per-statement timeout before each flush and commit, and rolls back on deadline/database errors.

### Assumptions and checks

- `set_config(..., true)` scopes the timeout to the current transaction. Timeout is rounded down to milliseconds and clamped to 1 ms; the application deadline is checked before each write stage.
- Static source review only. No database connectivity, migrations, transaction rollback, or integration tests were run.

### Outcome and blocker

- The known invalid bind form is removed and persistence participates in the import deadline.
- Runtime verification remains outstanding until a local PostgreSQL/Compose QA run; no credentials or database contents were inspected.

## Conversation 8: Runtime QA blocker

- Unit suite outcome: 16 passed, 1 integration class skipped because the local API was not reachable.
- `docker compose up --build -d` and `docker info` both failed because the Docker Desktop Linux engine named pipe was unavailable. Docker Desktop was launched, but the engine remained unavailable after waiting.
- Database connectivity, migrations, timeout behavior against PostgreSQL, and atomic import rollback are still unverified. No remote database was contacted and no credentials were read.

## Conversation 9: Neon connectivity and Phase 1 persistence verified

- The existing Neon URL passed `SELECT 1` without exposing the URL.
- The linked database had no Phase 1 tables. Applied migration `0001_initial_ledger`; `alembic current` reports the head revision.
- API integration tests passed against a loopback API connected to Neon (8 passed). A synthetic foreign-key failure test verified rollback leaves no statement record (1 passed).
- Neon integration test imports are synthetic and remain stored in the development database. No real financial data was processed.
- Docker Desktop remained unavailable; Neon-backed migration and API verification did not require Docker.

## Conversation 10: Phase 2 migration verified

- Applied additive migration `0002_phase_2_narration` to add classification reason, caveat, and rule-version fields. Existing synthetic Phase 1 rows were left unchanged and nullable.
- The API integration test confirmed new imports persist and return Phase 2 classifications from Neon.
- The complete combined suite passed: 30 tests, including the synthetic foreign-key rollback check.
- No real customer data was read or processed.

## Phase 4 audit persistence

Applied 0003_classification_audit, with classification_corrections and immutable history triggers. Synthetic tests verified audit insert, rejection of UPDATE/DELETE, stale-category conflict, unchanged source/ledger, and rollback. Audit role is fixed local_developer for loopback synthetic use; no authentication or production access claim is made. Migration, model, repository and test ownership is recorded in BACKEND_COMS.md.

## Final project review

Verified fresh backend/.venv installation, Neon migration head 0003_classification_audit, 36 backend tests (no skips), 4 Edge browser tests and frontend build. Fixed oversized streamed upload abort, post-commit failure reporting, retained blank CSV rows, missing Docker packaging README, reconciliation deadline checks, and non-JSON proxy error recovery. Setup is consolidated in RUN_LOCALLY.md; exact tested backend development dependencies are in backend/requirements.lock. Docker build remains unverified because its engine is unavailable. Runtime stays local and synthetic-only; no real data or public deployment is authorized.
