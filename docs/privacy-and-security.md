# Privacy and Security Design Notes

## Status

This document states product boundaries and design expectations. It is not a security implementation, privacy certification, or legal/regulatory assessment. Production readiness requires additional review appropriate to the lender's workflow and jurisdiction.

## Data boundary

- The project analyzes a statement export supplied through an authorized lender workflow.
- It does not itself access Account Aggregator networks or obtain customer consent.
- Development and evaluation use synthetic statements only.
- Any real-data processing requires an explicitly authorized and appropriately protected workflow before it is enabled.

## Data handling expectations

Bank statement rows and account metadata are sensitive. Implementations should minimize collection, mask account identifiers where possible, avoid exposing statement contents in ordinary logs or error messages, and restrict access to authorized roles. Raw source retention and deletion periods must be defined before production; no retention period is set by the README or SPEC.

Preserve source data only as needed for traceability and approved review. If persistence is introduced, document storage, access control, encryption, backup, deletion, and audit behavior. Do not place secrets or real customer data in source control, fixtures, screenshots, or demo assets.

## Explainability and human review

Show source facts separately from inferred labels. Do not present candidate narration matches as proof of purpose or behavior. The system is decision support; lender policy and human review govern any credit action. Correction/override history should identify the change and its evidence when that later-phase workflow is implemented.

## Pre-production review topics

Before real data is handled, define and review:

- Authentication, authorization, tenant/account separation, and least privilege.
- File upload limits, parser hardening, malware/content handling, and safe error reporting.
- Encryption in transit and at rest, key/secret management, and backup controls.
- Logging/telemetry redaction and data retention/deletion.
- Audit access and correction history.
- Incident handling and operational ownership.
- Consent and purpose limitations in the lender's authorized integration.
- Applicable policy/legal requirements with qualified reviewers.

These are required design topics, not claims that controls already exist. See [open decisions](decisions.md).
