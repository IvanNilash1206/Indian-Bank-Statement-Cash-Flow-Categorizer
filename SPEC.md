# Project Specification

## 1. Purpose

The Indian Bank Statement & Cash-Flow Categorizer is an explainable decision-support system for analyzing customer-authorized Indian bank statement data. It helps credit analysts assess cash-flow capacity for thin-file applicants by turning ledger rows into validated transactions, likely recurring patterns, and evidence-backed indicators.

The product must keep uncertainty visible. It must not silently treat inferred transaction meanings as facts or make an opaque, autonomous lending decision.

## 2. Project status

The repository implements Phases 1–4 for local synthetic evaluation, including a browser-tested analyst UI and append-only category correction history. See docs/corrections-and-audit.md and docs/phase-4-review.md. Real customer data and hosted use remain blocked by the production gate.

## 3. Goals and success criteria

The system should:

- Ingest a documented CSV statement format and preserve the source data.
- Normalize transactions into a stable canonical model.
- Validate statement quality and report issues without silently repairing data.
- Extract Indian payment-rail and counterparty clues from noisy narrations.
- Categorize transactions and infer recurring flows conservatively.
- Calculate cash-flow indicators using explicit, versioned formulas and time windows.
- Present every conclusion with supporting transactions, confidence, calculation details, and material caveats.
- Support reproducible engineering evaluation using synthetic data with known ground truth.

A successful MVP produces repeatable results from the same input and configuration, makes evidence traceable to source rows, and marks unsupported metrics as unavailable with a reason.

## 4. Users

- **Credit analysts:** review concise cash-flow summaries and inspect their evidence.
- **Lenders and fintech teams:** evaluate authorized statement data within lender-approved policy.
- **Engineers and data scientists:** build, validate, and maintain ingestion and analysis components.

## 5. Scope

### 5.1 MVP scope

- CSV ingestion with a documented format and configurable/documented column mapping.
- Canonical transaction normalization and source-row preservation.
- Statement integrity and running-balance validation.
- Narration cleanup, payment-rail extraction, and counterparty clues.
- Rules-based and contextual categorization with confidence and unknown/review states.
- Recurring-flow inference and proposed cash-flow indicators.
- Evidence-linked, analyst-facing assessment output.
- Synthetic statement generation/evaluation fixtures as the engineering data strategy.

### 5.2 Later phases

- Analyst search/filtering and fuller review workflows.
- Human corrections or overrides with audit history.
- PDF and other input formats after the canonical model and validation behavior are stable.
- Production privacy, security, and operational reviews before real customer data is handled.
- Optional configurable scoring only after transparent metric behavior is established.

### 5.3 Out of scope

- Account Aggregator network connectivity or consent acquisition. The system analyzes data supplied through an authorized lender workflow.
- Guaranteeing statement authenticity, transaction purpose, repayment, or creditworthiness.
- Replacing credit-bureau information or lender policy.
- Using narration matches as definitive proof of activity.
- Production underwriting approval or rejection decisions made without human/lender policy oversight.

## 6. Proposed processing flow

```text
Authorized statement file
  -> format detection and CSV parsing
  -> canonical transaction normalization with source preservation
  -> statement and balance validation
  -> narration cleanup and rail/counterparty extraction
  -> transaction categorization and recurring-flow inference
  -> versioned metrics and evidence-backed indicators
  -> analyst-facing profile with caveats and linked evidence
```

Each stage should expose structured outputs and issues so a failure or uncertainty can be traced to the relevant source rows. A later stage must not erase warnings raised by an earlier stage.

## 7. Data requirements

### 7.1 Statement record

Each import should have:

- A stable `statement_id` or source identifier.
- Source filename/reference and ingestion timestamp/status.
- Account and observation-period metadata when available.
- Input format and mapping/configuration version.
- Parse and validation summaries, including issue counts.

The system must not assume metadata is present when it is absent.

### 7.2 Canonical transaction record

Each parsed row should support these fields:

| Field | Requirement |
| --- | --- |
| `transaction_id` | Stable identifier within the imported statement. |
| `statement_id` | Link to the source statement. |
| `source_row` | Original row identity or equivalent provenance reference. |
| `transaction_date` | Parsed date; retain original source value when needed to explain parsing. |
| `value_date` | Optional parsed bank-provided value date and source value. |
| `amount` | Positive absolute INR amount using deterministic decimal precision. |
| `direction` | `credit` or `debit`; sign convention from source must be normalized explicitly. |
| `balance` | Optional reported running balance, in INR. |
| `raw_narration` | Exact narration as supplied. |
| `normalized_narration` | Cleaned text used for matching and review. |
| `payment_rail` | UPI, NEFT, IMPS, ACH/NACH, cheque, ATM, or unknown. |
| `counterparty` | Extracted merchant/person/lender clue, or unknown. |
| `category` | Category from the project taxonomy, or unknown/review-needed. |
| `classification_method` | Rule, contextual inference, or human review/override where supported. |
| `confidence` | Calibrated confidence or explicit unknown state. |
| `flags` | Validation and interpretation warnings associated with the row. |

Store original data beside normalized values. Derived results must retain links to contributing transaction IDs and relevant configuration/version identifiers.

### 7.3 Category vocabulary

The initial taxonomy should include:

- Recurring earned income
- Irregular earned income
- Internal/self-transfer
- Refund/reversal
- Loan proceeds
- Existing debt repayment
- Rent/housing
- Utilities
- Business/supplier payment
- Everyday spending
- ATM/cash withdrawal
- Investment/savings transfer
- Cheque/NACH return
- Other
- Unknown/review needed

Taxonomy refinements must be versioned and should be driven by evaluation evidence.

## 8. Functional requirements

### 8.1 Ingestion and parsing

- **FR-ING-01:** Accept the documented MVP CSV format and use an explicit column mapping.
- **FR-ING-02:** Detect unsupported formats and malformed files and return a clear ingestion status and reason.
- **FR-ING-03:** Preserve source rows and raw field values for audit and correction.
- **FR-ING-04:** Record statement metadata when available without fabricating missing values.
- **FR-ING-05:** Do not imply direct AA access; authorized statement export is the input boundary.

### 8.2 Normalization and validation

- **FR-VAL-01:** Normalize date, amount, direction, balance, and narration into the canonical model.
- **FR-VAL-02:** Validate required fields, date parsing, amount signs, currency assumptions, ordering, missing balances, and duplicate-looking rows.
- **FR-VAL-03:** Where balances exist, compare adjacent rows against amount and direction, allowing only documented bank-specific conventions and rounding.
- **FR-VAL-04:** Report discrepancies with affected rows and expected versus observed values.
- **FR-VAL-05:** Never silently repair data or treat failed reconciliation as clean.
- **FR-VAL-06:** Mark a metric unavailable with a reason when source coverage or quality is insufficient.

### 8.3 Narration processing

- **FR-NAR-01:** Recognize common UPI, NEFT, IMPS, ACH/NACH, ATM, and cheque markers, with unknown as a valid result.
- **FR-NAR-02:** Extract useful direction, rail, counterparty, and return/bounce clues where supported.
- **FR-NAR-03:** Identify noisy UTR/reference numbers, IFSC codes, timestamps, account fragments, and UPI handles while retaining meaningful merchant or lender names.
- **FR-NAR-04:** Preserve the exact raw narration and make normalized text available for review.
- **FR-NAR-05:** Treat ambiguous or conflicting narration as uncertain and surface it for review.

### 8.4 Categorization and recurring flows

- **FR-CAT-01:** Use layered deterministic rules, curated merchant/counterparty aliases, and transaction context.
- **FR-CAT-02:** Retain the match reason, method, confidence, and supporting transactions for each classification.
- **FR-CAT-03:** Distinguish likely earned income from refunds, loan proceeds, and self-transfers when evidence supports the distinction.
- **FR-CAT-04:** Infer likely recurring income or obligations using repeated timing, amount similarity, counterparty consistency, and related transaction patterns.
- **FR-CAT-05:** Do not classify a single ambiguous IMPS credit as income solely because it is a credit.
- **FR-CAT-06:** Allow unknown/review-needed results where evidence is weak or conflicting.
- **FR-CAT-07:** Make human corrections or overrides auditable when that later-phase capability is implemented.

### 8.5 Metric and indicator output

- **FR-MET-01:** Version formulas, exclusions, windows, category definitions, and configurable thresholds.
- **FR-MET-02:** For every metric, report its coverage period, usable-row count, formula/definition, evidence transactions, and material data-quality caveats.
- **FR-MET-03:** Report unavailable values with a reason rather than filling unsupported values.
- **FR-MET-04:** Disclose transfer treatment, income/obligation inclusion rules, and any account-linkage limitations.
- **FR-MET-05:** Prefer a transparent profile and flags in the first MVP over a single opaque score.
- **FR-MET-06:** If scoring is added, document each factor's formula, direction, weight, missing-data treatment, policy configuration, and version.

## 9. Proposed indicators and definitions

These are product requirements for proposed MVP indicators. Lender-specific policy must configure thresholds; example definitions are not universal credit rules.

### 9.1 Income

- Estimate monthly recurring income from credits classified as likely recurring earned income.
- Exclude likely self-transfers, loan proceeds, and refunds from recurring earned income.
- Show monthly totals, contributing credit counts, counterparties, and classification confidence.
- Report irregular earned credits separately.
- Measure income variability using a declared method (for example, coefficient of variation) and state minimum-observation requirements.

### 9.2 Obligations and FOIR

- Estimate recurring mandatory outflows, including likely EMIs, rent, and core utilities, with categories shown separately.
- Use and disclose the proposed formula:

```text
FOIR (%) = estimated monthly fixed debt obligations / estimated monthly income * 100
```

- State exactly which obligations and income denominator are included. Show non-debt fixed costs separately so lender policy can decide whether to include them.
- Return unavailable if the denominator or coverage is inadequate; do not imply that one FOIR definition is universal.

### 9.3 Surplus and liquidity

- Calculate monthly net cash flow as total credits minus total debits, by statement month, with transfer treatment disclosed.
- Calculate estimated monthly surplus from eligible income less recurring obligations and selected essential outflows, with component breakdown.
- Show end-of-day balance distribution and low/near-zero balance days only when balances support reliable reconstruction.
- Define burn rate as average daily or monthly outflows and disclose the selected definition and transfer treatment.
- Report liquidity-pressure frequency/duration using configurable thresholds and evidence dates.
- Exclude matched transfers between the borrower's accounts from new income and consumption when evidence supports the match. If accounts cannot be linked, disclose the limitation.

### 9.4 Behavioral stress signals

- Report ACH/NACH and cheque returns, counts, dates, narration evidence, last-90-day and full-observation windows.
- Report likely short-term loan-app outflows by counterparty and recurring pattern, with uncertain matches flagged.
- Report likely betting/gambling debits, monthly totals, and changes relative to the borrower's history. A match is a review indicator, not proof of behavior or a standalone adverse decision.
- Calculate cash withdrawal ratio as ATM/cash withdrawals divided by total debits over the same period. Show numerator, denominator, and period; do not infer the use of withdrawn cash.
- Include other stress patterns only when source data and a defined policy support them.

### 9.5 Explainable profile

Each displayed finding should be phrased with appropriate uncertainty and link to its evidence. Example:

> Recurring income: likely monthly credits observed in 5 of 6 months. NACH returns: 2 observed in the last 90 days; see linked transactions. Cash withdrawal ratio: 18% of debits over the 6-month observation period. Data quality: 3 running-balance mismatches; liquidity metrics may be affected.

The profile is decision support and must not be presented as a repayment guarantee or definitive creditworthiness judgment.

## 10. Indian banking and narration context

The system should account for bank-specific abbreviations, truncated counterparty names, and narration variation across UPI, NEFT, IMPS, ACH/NACH, ATM, and cheque transactions. Example patterns include:

```text
UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food
NEFT CR-SBIN0001234-ACME TECH PVT LTD-SAL OCT 26
ACH D- BAJAJ FINSERV-883719283
IMPS/P2A/40991234/RAMESH K/XX8821
NACH RETURN-INSUFFICIENT FUNDS
```

Patterns and aliases must be versioned and evaluated. Normalization must not discard a meaningful merchant or lender name merely because it appears next to an identifier.

## 11. Nonfunctional requirements

- **Determinism:** Use deterministic decimal arithmetic and reproducible calculations.
- **Traceability:** Keep source-to-normalized-to-derived links and version the transformations and metric logic.
- **Conservative inference:** Prefer unknown/review-needed over unsupported certainty.
- **Data quality visibility:** Show quality warnings alongside every affected metric.
- **Privacy:** Use synthetic data for development and evaluation. Any real-data workflow requires authorized access and appropriate protection before production use.
- **Explainability:** Every result must expose evidence, formula, time period, confidence where relevant, and caveats.
- **Configurability:** Lender-specific thresholds and policy choices must be explicit and versioned.
- **Runtime and performance:** Not specified in the README; define measurable targets after the initial stack and deployment context are selected.

## 12. Synthetic data requirements

Development and evaluation should use fictional statement data with known ground truth. Scenarios should include:

- Salaried borrower with regular payroll and stable obligations.
- Gig worker with frequent, variable platform credits.
- Freelancer with irregular client payments.
- Micro-merchant/small business with mixed personal and business flows.
- Over-leveraged borrower with multiple recurring debt payments.
- Low balances, NACH returns, or concentrated cash withdrawals.
- Healthy flow with transfers, refunds, and noisy but reconcilable rows.

Include missing fields, duplicate rows, truncated narrations, malformed dates, mismatched balances, reversals, self-transfers, and ambiguous credits. Synthetic data must not be represented as evidence of real-world underwriting performance.

## 13. Evaluation and acceptance criteria

Evaluate each stage separately. The MVP is acceptable when:

1. Parsing correctly maps dates, direction, amount, balance, and raw narration on the documented CSV fixtures.
2. Validation detects seeded formatting and balance issues and reports affected rows, with false positives measured.
3. Rail and narration extraction is evaluated for precision/recall across UPI, NEFT, IMPS, ACH/NACH, ATM, cheque, and identifier cleanup.
4. Categorization is reported per category with precision, recall, confusion matrix, and unknown/review rate.
5. Recurring-flow inference is compared against ground truth, including correct exclusion of seeded self-transfers, refunds, and loan proceeds.
6. Metric outputs match independently calculated expected values exactly or within a documented tolerance.
7. Every displayed metric and flag links to transactions, period, formula, confidence/uncertainty, and applicable caveats.
8. No aggregate score hides high-impact errors in income, debt repayment, or return detection.
9. Noisy, incomplete, and out-of-order fixtures produce explicit quality issues or unavailable metrics rather than unsupported results.
10. Re-running an input with the same versions and configuration produces reproducible outputs.

## 14. Delivery phases and dependencies

### Phase 1: Reliable ledger foundation

Define schema and category vocabulary; support documented CSV input and column mapping; normalize and preserve source rows; emit validation issues; implement deterministic monthly sums and running-balance checks.

### Phase 2: Indian narration and categorization

Add rail and narration rules; extract counterparty clues while isolating identifier noise; implement explainable categories, confidence, and unknown/review handling; create labeled synthetic examples and per-category evaluation.

### Phase 3: Cash-flow patterns and indicators

Infer recurring credits and obligations; implement income stability, FOIR, net cash flow, surplus, balance buffer, cash withdrawal ratio, and behavioral indicators; attach evidence and quality caveats.

### Phase 4: Analyst experience and hardening

Present statement summary, transaction search/filtering, and metric evidence; add auditable correction/override workflow; consider PDF support; conduct privacy, security, operational, and policy validation before real customer data use.

The analyst experience depends on stable canonical schemas and metric/evidence contracts from earlier phases.

## 15. Open decisions

The README does not settle the following. They must be defined during implementation without treating assumptions as existing project commitments:

- Backend/frontend languages, frameworks, storage, and deployment environment.
- Exact CSV schema, column mapping interface, supported date/decimal conventions, and currency handling.
- API contracts, authentication/authorization model, and user roles.
- Statement/account identity and data retention/deletion requirements.
- Confidence calibration method and thresholds for review-needed outcomes.
- Bank-specific balance reconciliation conventions and rounding tolerances.
- Transfer matching and account linkage strategy.
- Minimum observation periods for recurring-flow and variability metrics.
- Lender-specific FOIR, liquidity, and stress thresholds.
- UI behavior and audit requirements for human corrections.
- Performance, availability, accessibility, and observability targets.
- Whether and when any score or PDF support is justified.

## 16. Design principles

- **Evidence first:** show rows, formulas, period, and caveats behind every signal.
- **Conservative inference:** unknown is preferable to an unsupported label.
- **Auditable transformations:** retain source input and version normalization and metric logic.
- **Correct arithmetic:** validate before calculation and make results reproducible.
- **Privacy by design:** develop and evaluate with synthetic statements; use real data only through authorized, protected workflows.
- **Human review:** assist underwriting analysis without presenting uncertain patterns as facts.


## Local setup and verified scope

See [Run locally with Neon](RUN_LOCALLY.md) for install, migrations, API/UI startup, readiness checks and troubleshooting. Phases 1–4 are verified for local synthetic evaluation, including append-only candidate-category corrections. Final review passed 36 backend tests, 4 Edge end-to-end tests and the frontend build. Production gate remains closed.
