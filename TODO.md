# Application Build TODO

This is the planned delivery order, based on [`SPEC.md`](SPEC.md) and [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Items are plans until implemented and verified. Each phase is assigned through the component communications file shown below; the assigned agent should update that file with progress, files changed, commands/checks, outcomes, and blockers.

## Phase 0 — Stabilize the walking skeleton

- [x] Confirm the Neon development database or local PostgreSQL can be reached without exposing credentials; keep synthetic data only.
- [x] Fix the `SET LOCAL statement_timeout` persistence issue and verify import persistence/rollback on Neon.
- [x] Enforce upload limits before multipart parsing can spool an oversized body; chunked-body unit coverage passes.
- [x] Apply the ingestion deadline through normalization, validation, persistence, and success-response preparation.
- [x] Correct physical source row numbering for quoted multiline CSV cells (and blank physical lines).
- [x] Reject malformed CSV quoting and cover the behavior with synthetic input.
- [x] Update status/setup docs to distinguish implemented behavior from planned behavior.
- [x] Declare QA dependencies and ignore generated artifacts; run the API against Neon without Docker.

**Phase 0 gate:** complete. Neon `SELECT 1`, migration, API readiness, synthetic import/API tests, and rollback verification passed. The available interpreter was Python 3.11; the backend project declares Python 3.15.

**Assignments:** `DATABASE_COMS.md` for database connectivity, migrations, and persistence; `BACKEND_COMS.md` for ingestion/API and backend hygiene. Do not put real financial data or credentials in repository files or communication notes.

## Phase 1 — Reliable ledger foundation

- [x] Review implementation against Phase 1 contracts in `SPEC.md` and `docs/`.
- [x] Complete deterministic CSV mapping, source preservation, normalization, validation, and reconciliation behavior.
- [x] Complete transaction, issue, statement, and monthly summary API contracts and evidence links.
- [x] Verify error handling, transaction atomicity, exact decimal boundaries, and local-only behavior with synthetic fixtures.

**Phase 1 gate:** complete against the linked Neon development database. The API remains bound to loopback and tests used synthetic fixtures only.

**Assignments:** backend work in `BACKEND_COMS.md`; schema, migration, and persistence work in `DATABASE_COMS.md`. Phase 1 has no required UI.

## Phase 2 — Indian narration and categorization

- [x] Add deterministic rail and narration parsing while preserving raw narration.
- [x] Add counterparty clues and explainable categories with explicit unknown/review-needed outcomes.
- [x] Add labeled synthetic examples and category evaluation per `docs/narration-and-categorization.md` and `docs/evaluation.md`.
- [x] Keep narration clues as evidence, not proof of transaction purpose or borrower behavior.

**Phase 2 gate:** complete. The 11-case synthetic fixture is 11/11 against its expected rule labels; the full unit, API, and Neon rollback suite passed (30 tests).

**Assignments:** backend/domain behavior in `BACKEND_COMS.md`; database changes only when the approved data model requires them in `DATABASE_COMS.md`.

## Phase 3 — Cash-flow patterns and indicators

- [x] Define and implement recurring credit and obligation inference with evidence and caveats.
- [x] Implement the specified cash-flow indicators using exact decimal arithmetic and versioned formulas.
- [x] Return unavailable or review-needed results when evidence is insufficient; preserve metric provenance.
- [x] Evaluate calculations with synthetic cases and document coverage and limitations.

**Assignments:** calculations and API contracts in `BACKEND_COMS.md`; persisted schema changes, if required, in `DATABASE_COMS.md`.

## Phase 4 — Analyst experience and hardening

- [x] Build the React/TypeScript/Vite analyst experience against generated OpenAPI contracts.
- [x] Add statement browsing, transaction search/filtering, issue review, and evidence-backed summaries.
- [x] Keep frontend calculations presentational; render backend-provided results.
- [x] Define and implement auditable corrections only after roles and audit behavior are specified.
- [x] Review privacy, security, operations, and policy gates before any real-data or hosted use.

**Assignments:** UI work in `FRONTEND_COMS.md`; API support in `BACKEND_COMS.md`; any persistence/audit schema work in `DATABASE_COMS.md`.

## Working rule

Finish and record one phase's acceptance evidence before starting dependent work in the next phase. Update the relevant communications file when assigning work and when reporting its outcome. Update product source-of-truth docs when an approved requirement or architecture decision changes. Do not add providers, services, dependencies, or deployment targets without the required architecture update and reason.

Phase 3 acceptance: 34 synthetic tests passed against Neon; final focused run passed 4 tests including statement list/raw-row routes and low-balance threshold behavior. Metric version cash-flow-indicators-1.1.0. Loan-app subtype inference is explicitly unavailable due to absent validated catalogue. Monthly candidate comparisons remain analyst review without a fabricated spike threshold.

Phase 4 implementation is built and TypeScript checked. Browser visual/keyboard verification is blocked by connector 429 and unavailable local browser access. Corrections remain gated on role/audit specification; real-data/hosting production gate stays closed.

## Final Phase 4 acceptance

Local synthetic analyst workflow is complete. Defined and implemented derived category corrections with required reasons, fixed developer actor, stale-label protection, original snapshots, and database-enforced append-only history. Raw ledger stays immutable. Privacy/security/operations/policy gate review is recorded in docs/phase-4-review.md; real-data and public-hosting gate remains closed.

Playwright Edge E2E covers upload, filters, invalid source evidence, correction/history, metric evidence, focus restoration, desktop/mobile layout, malformed-upload recovery and failed/empty list recovery. Three browser tests pass; screenshots were inspected. Backend audit/immutability and regression tests pass; build passes. Historical blocked-browser notes above are superseded by this acceptance run.
