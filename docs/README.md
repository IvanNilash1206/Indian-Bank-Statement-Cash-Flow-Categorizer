# Project Documentation

This directory turns the product intent in [`../README.md`](../README.md), canonical requirements in [`SPEC.md`](SPEC.md), and architecture in [`ARCHITECTURE.md`](ARCHITECTURE.md) into implementation references.

## Status

The repository implements and verifies Phases 1–4 for local synthetic evaluation. Analyst UI and append-only category correction history are tested; production controls remain gated. See the Phase 4 review and correction/audit contract.

## Start here

- [Canonical specification](SPEC.md)
- [Architecture and processing flow](ARCHITECTURE.md)
- [Data model and evidence contracts](data-model.md)
- [CSV input contract](csv-input-contract.md)
- [Validation and balance reconciliation](validation-and-reconciliation.md)
- [Metrics and evidence](metrics-and-evidence.md)

## Later-phase design

- [Narration and categorization](narration-and-categorization.md)
- [Evaluation plan](evaluation.md)
- [Privacy and security](privacy-and-security.md)
- [Open decisions](decisions.md)


## Local setup and verified scope

See [Run locally with Neon](../RUN_LOCALLY.md) for install, migrations, API/UI startup, readiness checks and troubleshooting. Phases 1–4 are verified for local synthetic evaluation, including append-only candidate-category corrections. Final review passed 36 backend tests, 4 Edge end-to-end tests and the frontend build. Production gate remains closed.
