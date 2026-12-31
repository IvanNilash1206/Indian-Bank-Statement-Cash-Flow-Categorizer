# Phase 4 local synthetic acceptance review

## Scope and evidence

The analyst workspace uses loopback FastAPI and Vite, Neon development persistence, generated OpenAPI contracts, and fictional CSV fixtures. Edge Playwright tests cover successful import, issue severity filtering, invalid source-row inspection, transaction filters/page search, candidate correction and visible history, metric evidence, source focus restoration, mobile overflow, malformed upload recovery, and failed/empty statement-list states. Screenshots are stored under ignored frontend/test-results. Test imports remain synthetic development records; no deletion is performed.

Local corrections are specified in corrections-and-audit.md. The principal is fixed local_developer, not an authenticated user. Only derived candidate category fields can change. Database triggers reject audit update/delete, and stale expected labels return 409. Original source rows, financial amounts, and validation issues are immutable through the correction API. A synthetic API check confirms gross summaries remain unchanged.

## Privacy and security gate review

- API and UI are loopback-only; there is no public deployment or real-data authorization.
- DATABASE_URL is loaded by the backend from ignored local configuration. Vite does not inject it into the browser bundle. UI proxy uses only a loopback API address.
- Upload bounds, strict CSV parsing, exact money strings, generic errors and issue evidence remain in force. Synthetic invalid uploads and recoverable errors were tested.
- Candidate purposes and confidence remain uncertain; correction by a local developer does not verify purpose. No lending decision or adverse outcome is produced.
- Audit history is append-only, with fixed actor, before snapshot, new category, reason and time. Production identity and access auditing are not implemented.
- Retention/deletion policy, OIDC roles/tenant isolation, encryption operations, recovery ownership, monitoring, and lender/privacy review are still required before real data or hosted use. Neon transport settings are retained from the existing URL; this review does not certify cloud operations.

Phase 4 local synthetic acceptance can close after the browser and API checks pass. The production gate remains closed; this is an engineering review, not a production or policy approval.
