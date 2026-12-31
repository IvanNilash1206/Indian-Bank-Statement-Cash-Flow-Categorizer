# Indian Bank Statement & Cash-Flow Categorizer

An explainable cash-flow analysis system for **thin-file underwriting** in the Indian fintech ecosystem. It turns consented bank statement data into validated transaction records, recurring cash-flow patterns, and evidence-backed indicators that help a lender assess repayment capacity when a traditional credit bureau file is limited.

> **Project status:** Phases 1–4 are implemented and verified for local synthetic use, including analyst review and auditable candidate-category corrections. Edge end-to-end tests, backend checks, and frontend build pass. Production controls and real-data/hosted use remain gated.

## Why this project exists

Credit bureau scores are useful, but they can provide little evidence for freelancers, gig workers, first-time earners, and micro-merchants who have active financial lives and little formal borrowing history. Under India's Account Aggregator (AA) framework, a customer can consent to sharing financial information with a lender. A bank statement, however, is only a ledger. It does not directly say which credits are reliable income, which debits are ongoing obligations, or whether a borrower has enough stable surplus to repay.

Today, analysts may need to inspect hundreds or thousands of statement rows manually. This is slow, costly, and difficult to apply consistently. The project aims to make that work faster and more reproducible while keeping the evidence visible to a human reviewer.

## Who it is for

- **Credit analysts** who need a concise, traceable view of a borrower's cash flow.
- **Lenders and fintech teams** evaluating thin-file customers using consented financial data.
- **Engineers and data scientists** building and validating statement ingestion and underwriting analytics.

The system is decision support. It should not silently convert uncertain transaction interpretations into definitive facts or make an opaque automated lending decision.

## What the system should do

Given an authorized statement export, the system should:

1. Ingest and parse statement rows from supported formats.
2. Normalize dates, amounts, debit/credit direction, balances, and narration while preserving the source row.
3. Validate statement integrity and flag missing or inconsistent data.
4. Categorize transactions and identify likely recurring income and obligations.
5. Calculate cash-flow and behavioral indicators over explicit time windows.
6. Present each result with its calculation, supporting transactions, confidence, and data-quality caveats.

## Indian banking and payment context

Statement narrations vary across banks and rails. The parser and categorizer should account for **UPI, NEFT, IMPS, ACH/NACH, ATM cash withdrawals, and cheque transactions**, including bank-specific abbreviations and truncated counterparty names. Example narration shapes include:

```text
UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food
NEFT CR-SBIN0001234-ACME TECH PVT LTD-SAL OCT 26
ACH D- BAJAJ FINSERV-883719283
IMPS/P2A/40991234/RAMESH K/XX8821
NACH RETURN-INSUFFICIENT FUNDS
```

Narration processing should identify useful signals such as rail, direction, merchant/counterparty clues, and return or bounce wording. It should separate noisy tokens—UTR/reference numbers, IFSC codes, timestamps, account fragments, and UPI handles—from the readable narration. The raw narration must remain available for audit. Normalization must not discard a meaningful lender or merchant name just because it appears beside an identifier.

## Proposed processing pipeline

```text
Consented statement file
        ↓
Format detection and parsing
        ↓
Canonical transaction normalization
        ↓
Statement and balance validation
        ↓
Narration cleanup and rail/counterparty extraction
        ↓
Rules + contextual categorization + recurring-flow analysis
        ↓
Metrics and evidence-backed risk indicators
        ↓
Analyst-facing assessment with caveats
```

### 1. Ingestion and parsing

The MVP should begin with clearly defined CSV input and a documented column mapping. PDF support can follow once the canonical data model and validation behavior are stable, because PDF layouts and extraction errors vary widely. Each imported statement needs a source identifier, account/period metadata when available, and an ingestion status. AA consent and data access remain part of the lender's authorized integration; this project analyzes provided data and does not imply access to AA networks by itself.

### 2. Canonical transaction model

Each parsed row should map to a normalized record with fields such as:

| Field | Meaning |
| --- | --- |
| `transaction_id` | Stable identifier within the imported statement |
| `statement_id` | Source statement reference |
| `transaction_date` | Parsed transaction date, with original value retained if needed |
| `value_date` | Optional bank-provided value date |
| `amount` | Positive absolute amount in INR, stored with adequate decimal precision |
| `direction` | `credit` or `debit` |
| `balance` | Reported running balance, if present |
| `raw_narration` | Original narration exactly as supplied |
| `normalized_narration` | Cleaned text used for matching and review |
| `payment_rail` | Known rail such as UPI, NEFT, IMPS, ACH/NACH, cheque, ATM, or unknown |
| `counterparty` | Extracted merchant/person/lender clue, possibly unknown |
| `category` | Income, transfer, obligation, spending, cash, return/bounce, or other taxonomy label |
| `classification_method` | Rule, contextual inference, or human review |
| `confidence` | Calibrated confidence or an explicit unknown state |
| `flags` | Validation and interpretation warnings linked to the row |

Store the original data alongside normalized values. This makes corrections reproducible and lets an analyst inspect what the system actually received.

### 3. Data quality and reconciliation

Before computing underwriting metrics, validate required fields, date parsing, duplicate-looking rows, amount signs, currency assumptions, missing balances, and transaction ordering. Where a running balance exists, compare adjacent rows against the transaction amount and direction, allowing for documented bank-specific conventions and rounding. Report discrepancies as issues with affected rows and expected versus observed values. Do not silently repair a statement or use a failed reconciliation as if it were clean.

Every derived metric should indicate its coverage period, number of usable rows, and material data-quality warnings. If the statement is too incomplete to support a metric, return unavailable with a reason instead of inventing a value.

### 4. Categorization and recurring-flow inference

Use a layered strategy:

1. **Deterministic parsing rules** recognize common rail markers and strong narration patterns, including NACH returns and known transaction types.
2. **Merchant and counterparty matching** uses normalized text and curated aliases, while retaining the original text and match reason.
3. **Context across transactions** helps distinguish likely salary or client income from refunds, borrowed funds, and transfers. Repeated timing, similar amounts, counterparty consistency, and paired debits/credits can support an inference.
4. **Unknown or review-needed outcomes** are valid results when evidence is weak or conflicting.

For example, a single IMPS credit should not automatically count as income. Repeated credits from an apparent employer or client may support recurring income; a matching outgoing transfer between the borrower's accounts may instead suggest a self-transfer. The system should state “likely” where the evidence is inferential and show which transactions drove that conclusion.

Suggested top-level categories include recurring income, irregular income, internal/self-transfer, refund/reversal, loan proceeds, existing debt repayment, rent/housing, utilities, business/supplier payment, everyday spending, ATM/cash withdrawal, investment/savings transfer, cheque/NACH return, and unknown. Categories can be refined as real evaluation evidence becomes available.

## Underwriting indicators

All formulas, exclusions, windows, and thresholds should be versioned and visible. Metrics below are proposed MVP definitions; lender-specific policy should configure thresholds rather than treating these examples as universal credit rules.

### Income reality and stability

- Estimate **monthly recurring income** from credits classified as likely recurring earned income, excluding likely self-transfers, loan proceeds, and refunds.
- Show **income by month**, count of contributing credits, counterparties, and classification confidence.
- Measure **income variability** using an explicitly chosen method, such as coefficient of variation across months with sufficient observations. State when the observation count is too small.
- Report irregular earned credits separately rather than mixing them into stable recurring income.

### Fixed obligations and FOIR

Estimate recurring mandatory outflows such as EMIs, rent, and core utilities. A simple monthly FOIR definition is:

```text
FOIR (%) = estimated monthly fixed debt obligations / estimated monthly income × 100
```

Because lenders may define FOIR differently, label exactly which obligations and income denominator were used. Show non-debt fixed costs separately so policy can decide whether they belong in its FOIR definition.

### Surplus and liquidity

- **Net monthly cash flow:** total credits minus total debits for each statement month, with transfer treatment disclosed.
- **Estimated monthly surplus:** eligible income minus recurring obligations and selected essential outflows; provide the component breakdown.
- **EOD balance buffer:** end-of-day balance distribution and low/near-zero balance days when transaction balances support reliable reconstruction.
- **Burn rate:** average daily or monthly outflows, with the chosen definition and treatment of transfers stated.
- **Liquidity pressure:** frequency and duration of low-balance periods, with configurable thresholds and evidence dates.

Do not count transfers between a borrower's accounts as new income or as consumption when the evidence supports a matched transfer. If account linkage is unavailable, mark this limitation.

### Behavioral stress and risk signals

- **NACH/ACH and cheque returns:** counts, dates, narration evidence, and windows such as the last 90 days and full observed period.
- **Short-term loan-app outflows:** likely lender/loan-app payments by counterparty and recurring pattern, with uncertain merchant matches flagged for review.
- **Betting/gambling outflows:** likely identified debits, monthly totals, and spikes relative to the borrower's own history. A narration match is an indicator for review, not proof of behavior or a standalone adverse decision.
- **Cash withdrawal ratio:** ATM/cash withdrawals divided by total debits over the same period, with numerator, denominator, and period shown. Do not infer the use of withdrawn cash.
- **Other stress patterns:** unusually frequent overdraft-like events or sharp changes in outflow patterns, if supported by the source data and defined policy.

### Explainable assessment and scoring

The first MVP should emphasize a transparent profile and flags over a single opaque score. If a configurable score is added, each factor needs a documented formula, direction, weight, missing-data treatment, and version. The result should include a human-readable evidence trail, for example:

```text
Recurring income: likely monthly credits observed in 5 of 6 months.
NACH returns: 2 observed in the last 90 days; see linked transactions.
Cash withdrawal ratio: 18% of debits over the 6-month observation period.
Data quality: 3 running-balance mismatches; liquidity metrics may be affected.
```

This output supports analyst review. It is not a guarantee of repayment and should not be presented as a definitive creditworthiness judgment.

## Privacy and synthetic data

Development and evaluation should use **synthetic statements**, not real customer statements. Generate realistic but fictional narrations, amounts, dates, balances, and payment-rail patterns for profiles such as:

- Salaried borrower with regular payroll and stable obligations.
- Gig worker with frequent, variable platform credits.
- Freelancer with irregular client payments.
- Micro-merchant or small business with mixed personal and business flows.
- Over-leveraged borrower with multiple recurring debt payments.
- Borrower with low balances, NACH returns, or concentrated cash withdrawals.
- Healthy borrower with transfers, refunds, and noisy but reconcilable statements.

Include edge cases: missing fields, duplicate rows, truncated narrations, malformed dates, balance mismatches, reversals, self-transfers, and ambiguous credits. Synthetic generation should preserve a known ground truth so pipeline outputs can be compared with intended categories and metrics. Synthetic data is for engineering evaluation and does not establish real-world underwriting performance.

## Evaluation approach

Evaluate each stage separately so errors can be located:

| Area | Example evaluation |
| --- | --- |
| Parsing | Row-level correctness for dates, directions, amounts, balances, and raw narration preservation |
| Validation | Detection rate and false-positive rate for seeded balance and formatting issues |
| Rail and narration extraction | Precision/recall for UPI, NEFT, IMPS, ACH/NACH, ATM, cheque, and identifier cleanup |
| Categorization | Per-category precision, recall, and confusion matrix; track unknown/review rates |
| Recurring-flow inference | Correctness of recurring income/obligation detection and self-transfer exclusion |
| Metrics | Exact or tolerance-based comparison against independently computed expected totals and ratios |
| Explainability | Every displayed metric and flag links to rows, time period, formula, and caveats |
| Robustness | Performance on noisy, incomplete, and out-of-order synthetic statements |

Arithmetic should use deterministic decimal handling and independently reproducible calculations. A passing average classification score must not conceal errors in high-impact categories such as income, loan repayment, or bounce detection.

## MVP roadmap

### Phase 1: Reliable ledger foundation

- Define the canonical transaction schema and category vocabulary.
- Support a documented CSV format and column mapping.
- Normalize values and dates, preserve source rows, and produce validation issues.
- Implement deterministic monthly sums and running-balance checks.

### Phase 2: Indian narration and categorization

- Add UPI, NEFT, IMPS, ACH/NACH, cheque, and ATM narration rules.
- Extract useful counterparty clues while isolating UTR/IFSC/reference noise.
- Add explainable categories, confidence, and unknown/review handling.
- Create synthetic labeled examples and evaluate per category.

### Phase 3: Cash-flow patterns and indicators

- Infer recurring credits and obligations over multiple months.
- Add income stability, FOIR, net cash flow, surplus, balance buffer, and cash withdrawal ratio.
- Add NACH/cheque bounce, likely loan-app, and betting/gambling indicators with evidence links.
- Surface data-quality limits alongside every affected metric.

### Phase 4: Analyst experience and hardening

- Present a statement summary, transaction search/filtering, and metric evidence.
- Support corrections or overrides with an audit trail.
- Expand input formats (including PDF where justified), monitor performance, and validate policy configuration.
- Conduct privacy, security, and operational reviews before handling real customer data.

## Repository layout

```text
.
├── backend/    # Phase 1 API, ingestion pipeline, persistence, and ledger summaries
├── frontend/   # Analyst interface (planned)
├── docs/       # Schemas, metric definitions, and design notes
└── README.md   # Project overview and design
```

The backend runtime and local setup process are documented in [backend/README.md](backend/README.md). The frontend and later analysis phases remain unimplemented.

## Design principles

- **Evidence first:** show the rows, formulas, period, and caveats behind every signal.
- **Conservative inference:** unknown is better than an unsupported label.
- **Auditable transformations:** retain raw inputs and version normalization and metric logic.
- **Correct arithmetic:** deterministic, reproducible calculations with validation before use.
- **Privacy by design:** build and evaluate with synthetic data; use real data only through authorized, appropriately protected workflows.
- **Human review:** provide useful underwriting evidence without presenting uncertain patterns as facts.

## Scope boundaries

This project analyzes statement-derived cash flow. It does not itself provide AA connectivity, guarantee statement authenticity, replace bureau data, prove the purpose of a transaction, or guarantee loan repayment. Any production use needs lender-approved policy, appropriate consent and security controls, and validation on suitable data before influencing credit decisions.


## Local setup and verified scope

See [Run locally with Neon](RUN_LOCALLY.md) for install, migrations, API/UI startup, readiness checks and troubleshooting. Phases 1–4 are verified for local synthetic evaluation, including append-only candidate-category corrections. Final review passed 36 backend tests, 4 Edge end-to-end tests and the frontend build. Production gate remains closed.
