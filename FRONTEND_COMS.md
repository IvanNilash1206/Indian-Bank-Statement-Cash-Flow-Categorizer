# Frontend Communications

## Current status

Analyst workspace implemented using the approved React/TypeScript/Vite architecture. User confirmed workflow: CSV upload, statement browsing, issues, and metric evidence.

## File ownership and implementation

Owned frontend/package.json and lockfile, tsconfig.json, vite.config.ts, index.html, src/main.tsx, src/App.tsx, src/style.css, src/api/client.ts, generated src/api/schema.ts, public/sample.csv, README.md; PRODUCT.md and DESIGN.md record confirmed scope and design. Supporting API ownership is recorded in BACKEND_COMS.md.

Views cover monthly gross ledger, recurring candidates, monthly income, transaction page search/direction filter, issue severity filter, all metric reasons/caveats, and raw cells including invalid source rows. Evidence is fetched across paginated transactions; request tokens protect newer selections, panels receive focus, close restores the invoking control. Financial amounts remain strings and no underwriting formulas run in the UI.

## Checks and limitations

npm install: no reported vulnerabilities. npm run build passed TypeScript and Vite compilation. Generated contracts come from backend/openapi.json. Supporting API checks passed against Neon. Source finish review prompted request-ordering, loading/error, selection semantics, and focus corrections.

Visual disposition remains RECAPTURE: Playwright connector returned 429 and CUA reports local browser access unavailable. No responsive screenshot or keyboard interaction approval is claimed. API and Vite remain bound to 127.0.0.1 for local review. Corrections/audit behavior awaits the specified role design; production gate remains closed.

## Phase 4 acceptance supersedes blocked-browser notes

Added Playwright Edge runner (development dependency) and three synthetic browser tests. Real UI actions verify upload, issues, invalid source row, filtering/search, correction and history, metric evidence, focus restoration, malformed-upload recovery and failed/empty statement-list recovery. Desktop, mobile, and expanded correction screenshots are saved under ignored test-results and inspected. Final source review accepted local synthetic scope; review refinements added save confirmation/focus and aligned mobile expand markers.

Fixed accessible select names and slow/false-empty statement navigator; backend now batches statement summary queries. Added Correction.tsx and regenerated OpenAPI contracts. npm run build passes; three browser tests pass. Native test servers run on 127.0.0.1:5175 (UI) and :8001 (API), isolating older processes.

## Final project review

Verified fresh backend/.venv installation, Neon migration head 0003_classification_audit, 36 backend tests (no skips), 4 Edge browser tests and frontend build. Fixed oversized streamed upload abort, post-commit failure reporting, retained blank CSV rows, missing Docker packaging README, reconciliation deadline checks, and non-JSON proxy error recovery. Setup is consolidated in RUN_LOCALLY.md; exact tested backend development dependencies are in backend/requirements.lock. Docker build remains unverified because its engine is unavailable. Runtime stays local and synthetic-only; no real data or public deployment is authorized.

## Usability refresh and About Us

User requested a more approachable application UI and high-level project explanation. Owned App.tsx, new About.tsx, style.css and analyst.spec.ts; PRODUCT.md and DESIGN.md document user-facing scope and visual updates. Preserved the existing forest-green identity while adding application navigation, larger text, plain-language category/metric names, practice sample guidance, bounded saved-statement navigation, and responsive reading layout.

About Us at /about explains the problem, overall approach, five usage steps, uncertainty, and practice-only limits. Browser history, direct reload, selected-statement preservation, active nav semantics and route focus are covered. No invented team members or production-readiness claims were introduced. Backend formulas and API contracts were not changed.

Five Edge E2E tests and frontend build passed; desktop/mobile screenshots were inspected. Finish review found one route-focus issue, corrected by focusing the active main region in both directions. Local scope remains synthetic only.

## Web-researched fintech redesign

User explicitly requested web references and a substantive visual redesign. Sources and adopted patterns are recorded in docs/ui-design-references.md. Changed App.tsx, style.css, tests/analyst.spec.ts, generated schema, and DESIGN.md. Ink sidebar, violet financial hierarchy, backend-value summary strip, paired monthly cash-flow bars, and a user-triggered real synthetic sample import replace the prior presentation. About styling follows the new identity.

Backend support is additive: chart percentage strings computed in metrics/monthly_summary.py and exposed by summary contract/service. No frontend money arithmetic. Six Edge tests passed, including actual 60000 income, 27000 surplus, 25% FOIR, six chart months and source-evidence interaction. Desktop/mobile captures inspected; final contrast and settled-list capture refinements applied.

Final reference-led acceptance: 6 Edge tests and frontend build passed. Fixed Dashboard deselection to clear statement/evidence state and invalidate pending requests; darkened small text and recaptured settled saved-list state. User can use Explore sample analysis to see the actual six-month backend dataset in the new overview.
