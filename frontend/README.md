# Analyst workspace

See [Run locally with Neon](../RUN_LOCALLY.md) for the verified full-stack setup.

From `frontend/`, run `npm ci` then `npm run dev`. Open http://127.0.0.1:5173. Start the API separately on 127.0.0.1:8000. Vite proxies API requests; Neon credentials stay on the backend.

The UI supports synthetic CSV upload, paginated statement selection, monthly ledger and income tables, recurring candidates, transaction direction filtering and page-local narration search, issue severity filtering, raw source rows, and metric evidence. Decimal amounts are rendered as strings without frontend underwriting math.

`npm run build` checks TypeScript and produces a local build. Preview alone has no API proxy; use the development server for the supported local workflow.

Contracts are generated from `backend/openapi.json` by `npm run generate-api`. Regenerate after changing backend contracts. The OpenAPI snapshot is exported from `app.main.app.openapi()` using the backend environment.

Phase 4 is verified with local Playwright Edge tests and inspected desktop/mobile captures. Candidate category corrections require a reason and retain append-only history; raw ledger remains unchanged. See ../docs/corrections-and-audit.md.

## End-to-end verification

Start the backend on loopback, then `npm run dev`. Run `npm run test:e2e` with `UI_BASE_URL` set to the UI URL (test default http://127.0.0.1:5174). API_TARGET optionally changes Vite's loopback backend proxy target; default http://127.0.0.1:8000. Tests use installed Edge, synthetic fixtures, and create retained synthetic development imports/corrections. Screenshots/traces are ignored under test-results. The final acceptance used UI port 5175 and API port 8001 to avoid existing processes.

## Pages

The workspace at `/` has guided practice uploads, plain-language labels, and preserved source evidence. About Us at `/about` explains the problem, the overall approach, limitations, and usage steps. Navigation preserves the current statement; browser Back/Forward and direct About reload are supported by Vite. No routing library or new service is introduced.

## Fintech design references
The current reference-led dashboard uses ink navigation and violet financial hierarchy. Research and adopted patterns are documented in ../docs/ui-design-references.md. Explore sample analysis imports the fictional six-month CSV on user action. Summary-strip values and chart percentages are backend-provided; the chart opens monthly evidence.
