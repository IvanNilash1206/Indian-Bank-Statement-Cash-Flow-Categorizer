# Project Rules

- Treat [`README.md`](README.md), [`SPEC.md`](SPEC.md), and the detailed documents in [`docs/`](docs/README.md) as the product source of truth. Clearly label planned behavior; do not claim scaffolded functionality is implemented.
- `docs/ARCHITECTURE.md` is the v1 architecture direction. Do not add frameworks, databases, services, external APIs, LLM calls, queues, or hosting targets without updating architecture docs and recording the reason.
- V1 is a local, single-tenant, synthetic-data-only modular monolith. Never request, commit, log, or process real customer statements, account credentials, or copied customer identifiers.
- Preserve raw CSV cell text, header order, and source-row identity. Never silently repair or discard source rows; report issues and keep derived evidence traceable.
- Use exact decimal arithmetic for money. Do not convert monetary values through binary floating point or put financial amounts in JSON as numbers.
- Keep HTTP routes thin. Domain rules belong in backend domain/pipeline modules; persistence belongs in repositories. Frontend code must render backend-provided calculations and must not duplicate underwriting math.
- Keep deterministic parsing, validation, persistence, and metric calculation separate from any future probabilistic categorization. There is no LLM/provider integration in v1.
- Preserve the phase boundaries and unknown/review-needed behavior in `SPEC.md` and docs. A narration clue is not proof of a transaction's purpose or a borrower's behavior.
- Do not handle real data or expose the API beyond local development until the production gate in `docs/ARCHITECTURE.md` is met.
- For assigned agent work, declare exact file ownership, avoid overlapping edits, do not change unassigned files, and report assumptions, commands/checks, outcomes, and blockers. Do not send messages externally, deploy, publish, or push changes unless explicitly authorized.
- Do not introduce dependencies or alter architecture to solve hypothetical future needs. Prefer the smallest implementation that satisfies the current phase and its acceptance criteria.
