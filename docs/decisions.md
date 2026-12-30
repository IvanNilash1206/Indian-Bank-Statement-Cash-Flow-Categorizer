# Decision Register

This register separates architecture choices that are now locked for local v1 from product and production decisions that remain open. A later change requires updating the affected contract and this register.

## Locked for local v1

| ID | Decision | Status / rationale |
| --- | --- | --- |
| D-001 | Backend runtime and exact-decimal arithmetic | **Locked:** Python 3.15 and `Decimal`; dependency versions will be pinned at implementation. |
| D-002 | Frontend | **Locked:** no UI requirement for Phase 1; React + TypeScript + Vite for the Phase 4 analyst UI. |
| D-003 | Interface | **Locked:** FastAPI REST API under `/api/v1`; generated OpenAPI is the HTTP contract source. |
| D-004 | Persistence | **Locked:** PostgreSQL 18, SQLAlchemy, and Alembic for local v1; no uploaded file blob retention. |
| D-005 | CSV amount variants | **Partly open:** each immutable versioned mapping declares supported layout; exact bank profiles remain to be added. |
| D-006 | Date format and locale | **Partly open:** explicit per mapping, ambiguous values are never guessed; supported formats remain mapping-specific. |
| D-007 | Decimal scale and money boundary | **Locked:** INR, two fractional digits, `NUMERIC(18,2)` storage, `Decimal` calculation, decimal-string JSON; extra precision is rejected and never rounded. Zero is retained and flagged informationally. |
| D-008 | CSV encoding/structure | **Partly open:** raw decoded headers/cells preserve original column order; exact encodings, delimiter, BOM, preamble, and footer support remain mapping decisions. |
| D-009 | Source order | **Locked:** preserve physical source row order. **Partly open:** a mapping must declare the reconciliation order; exact same-day balance convention is mapping-specific. |
| D-010 | Balance convention/tolerance | **Partly open:** no reconciliation unless a mapping declares the convention and tolerance. Bank-specific values remain open. |
| D-011 | File/row error policy | **Locked:** structurally readable file with bad rows is `accepted_with_issues`; preserve raw rows and issues, persist only normalized transactions. Unusable file/mapping returns 422 with no raw content persisted. |
| D-012 | Currency | **Locked:** INR only. A non-INR file declaration is rejected; row-level currency conflicts are issued and excluded. No FX conversion. |
| D-013 | IDs and duplicate imports | **Locked:** UUID IDs; repeat upload creates a separate statement; no checksum deduplication or silent merge. Duplicate-looking rows are flagged. |
| D-014 | Issue codes/severity | **Partly open:** stable codes and explicit severities are required; final code catalog is completed with implemented validations. |
| D-015 | Upload limits | **Locked for local v1:** 10 MiB, 50,000 data rows, 30-second processing deadline; values are local guardrails, not production SLOs. |
| D-016 | Pagination | **Locked:** default 100, maximum 500, bounded offset; stable transaction order is date ascending/null last, then source row. |
| D-017 | Auth and tenant model | **Locked for local v1:** no auth provider; localhost and synthetic-only. **Open before real data:** lender-approved OIDC, authorization, and tenant isolation. |
| D-018 | External services, jobs, hosting | **Locked for local v1:** no external API, queue, or hosted deployment; local Docker Compose only. |
| D-019 | Income recurrence/variability | **Open:** Phase 3 method and minimum observations. |
| D-020 | FOIR denominator and obligation inclusion | **Open/configurable:** lender-specific; must be disclosed per metric. |
| D-021 | Liquidity and behavioral thresholds | **Open/configurable:** no universal values established. |
| D-022 | Transfer matching/account linkage | **Open:** disclose possible double-counting if linkage is unavailable. |
| D-023 | Confidence calibration and review threshold | **Open:** no confidence scale established. |
| D-024 | Category/alias governance | **Open:** taxonomy and alias versions must be tracked. |
| D-025 | Human correction/override roles and audit | **Later phase:** define before implementing analyst corrections. |
| D-026 | Production security, retention, and deletion | **Open and blocking for real data:** see [privacy and security](privacy-and-security.md) and [architecture production gate](ARCHITECTURE.md#production-gate). |
| D-027 | Production hosting, availability, recovery, and observability | **Open and blocking for hosted use:** local v1 makes no HA/backup promise. |
| D-028 | PDF input and configurable score | **Later decision:** neither is in local v1. |

## Decision record template

```text
ID:
Decision:
Status: proposed | approved | rejected | superseded
Owner:
Date:
Rationale:
Alternatives considered:
Affected documents/schema versions:
Follow-up work:
```

See [architecture](ARCHITECTURE.md), [CSV input contract](csv-input-contract.md), and [privacy and security](privacy-and-security.md) for details.
