# Evaluation Plan

## Purpose and limits

Evaluation locates engineering errors by pipeline stage and checks reproducibility against known synthetic ground truth. Synthetic performance does not establish real-world underwriting performance, fairness, or repayment outcomes.

## Data policy

Use fictional statements generated for development/evaluation. Do not use real customer files, copied customer narrations, real identifiers, or credentials. Keep fixtures clearly labeled synthetic. Ground-truth labels must record intended categories, recurrence, quality defects, and expected metric values independently of pipeline output.

## Scenario coverage

Include representative synthetic profiles:

- Salaried borrower with regular payroll and stable obligations.
- Gig worker with frequent, variable platform credits.
- Freelancer with irregular client payments.
- Micro-merchant with mixed personal/business flows.
- Multiple recurring debt payments.
- Low/near-zero balances, returns, or concentrated cash withdrawals.
- Reconcilable but noisy flows with transfers and refunds.

Seed edge cases: missing required fields, duplicate-looking rows, malformed dates/amounts, truncated narrations, inconsistent signs, missing balances, balance mismatches, out-of-order rows, reversals, self-transfers, ambiguous credits, and unknown counterparties.

## Stage-specific evaluation

| Stage | Evaluation |
| --- | --- |
| Parsing | Row-level date, amount, direction, balance correctness; raw field and narration preservation. |
| Validation | Detection and false-positive rates for seeded issues; correct affected rows and expected/observed evidence. |
| Rail/narration | Precision/recall for UPI, NEFT, IMPS, ACH/NACH, ATM, cheque, return wording, and identifier cleanup. |
| Categorization | Per-category precision/recall, confusion matrix, unknown/review rate; separate high-impact categories. |
| Recurring-flow inference | Ground-truth correctness for recurring income/obligations and exclusion of transfers, refunds, and loan proceeds. |
| Metrics | Exact/tolerance-based comparison with independently computed expected values and explicit tolerances. |
| Explainability | Every result links to transactions, period, formula/rule, confidence, and caveats. |
| Robustness | Incomplete, noisy, and out-of-order inputs yield explicit issues or unavailable results. |
| Reproducibility | Same input and same config/version produce the same result, excluding intentionally variable metadata such as ingestion time. |

## Acceptance principles

- Do not let a strong aggregate classification score hide failures in income, loan repayment, or return detection.
- Preserve unknown/review cases in reporting instead of counting them as correct certainty.
- Keep expected values independent from the code under evaluation.
- Record fixture/config/schema versions and test tolerances.
- Report unsupported coverage as unavailable rather than treating missing data as zero.

## Phase 2 synthetic rule-set smoke evaluation

The initial labeled fixture `backend/tests/fixtures/narration_labeled.json` contains eleven fictional cases across rail extraction, counterparty clues, candidate categories, returns, ATM withdrawals, reference cleanup, sensitive indicators, and ambiguous credits. Rule set `narration-rules-1.0.0+aliases-1.0.0` matched all 11 expected fixture labels; per-category precision and recall are 1.0 on this fixture, and 2 of 11 cases remain `unknown_review_needed`. This is a small deterministic regression fixture, not a performance or real-world accuracy claim. Expand it when new rules are added.

The concrete fixture format, minimum dataset sizes, target thresholds, and CI setup are implementation decisions tracked in [open decisions](decisions.md).
