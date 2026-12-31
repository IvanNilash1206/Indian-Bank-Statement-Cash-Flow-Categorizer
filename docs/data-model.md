# Data Model and Evidence Contracts

## Status

These are logical contracts for the proposed product, independent of serialization format or programming language. Exact schema encoding and persistence are TBD. See [open decisions](decisions.md).

## General rules

- Identifiers must be stable within their documented scope and must not contain sensitive account data.
- Keep source values distinct from parsed or normalized values.
- Amounts use exact decimal representations; avoid binary floating-point arithmetic.
- Missing, invalid, unknown, and not-applicable values must be distinguishable in outputs.
- Derived records link to the transaction IDs and issue IDs that support or constrain them.
- Schema and transformation versions must be available for reproducibility.

## Statement

A statement represents one supplied file or explicitly mapped statement unit.

| Field | Required | Meaning |
| --- | --- | --- |
| `statement_id` | Yes | Stable identifier for this imported statement. ID-generation policy is TBD. |
| `source_reference` | Yes | Opaque source/file reference; do not expose account secrets in it. |
| `source_filename` | If available | Supplied filename. |
| `input_format` | Yes | For MVP, `csv`; unsupported input must be reported. |
| `mapping_id`, `mapping_version` | Yes | Mapping used to interpret source columns and conventions. |
| `schema_version` | Yes | Canonical output schema version. |
| `ingestion_status` | Yes for a persisted statement | `accepted` or `accepted_with_issues`. A file-level 422 is an ingestion response and does not create a persisted statement. |
| `currency` | If known | Currency declared or established by mapping; do not assume an absent currency without an explicit configured rule. |
| `account_metadata` | Optional | Available non-secret metadata; mask account identifiers. |
| `observed_period` | Optional | Earliest/latest usable transaction date and derivation status. |
| `row_counts` | Yes | Raw, parsed, invalid, and excluded row counts with meanings documented. |
| `reconciliation_status` | Yes | `reconciled`, `mismatch_detected`, or `unavailable`. |
| `issue_ids` | Yes | Issues applying to the statement. |
| `ingested_at` | When persisted | UTC timestamp; exclude from deterministic-output comparisons. |

## Canonical transaction

| Field | Required | Meaning |
| --- | --- | --- |
| `transaction_id` | Yes | Stable within statement; may be based on statement ID and source row identity. |
| `statement_id` | Yes | Parent statement. |
| `source_row` | Yes | Original physical row number and ordered original header/cell values, or a lossless reference to the `source_rows` record. |
| `transaction_date` | Parsed when valid | Normalized date. |
| `raw_transaction_date` | When source provided | Exact source representation. |
| `value_date` | Optional | Parsed bank-provided value date. |
| `raw_value_date` | When source provided | Exact source representation. |
| `amount` | When valid | Non-negative absolute INR decimal with two fractional digits; direction is separate. More precision is an issue and is not rounded. Zero is retained with an informational flag. |
| `direction` | Yes | `credit`, `debit`, or `unknown`. Unknown direction must not be guessed. |
| `balance` | Optional | Reported running balance, exact decimal; negative balances may be valid if the mapping supports overdraft conventions. |
| `currency` | Optional | Source or configured currency, if known. |
| `raw_narration` | When source provided | Exact original narration string. |
| `normalized_narration` | Phase 2 | Identifier-cleaned narration for matching; never replaces raw narration. |
| `payment_rail` | Phase 2 | `upi`, `neft`, `imps`, `ach_nach`, `cheque`, `atm`, or `unknown`. |
| `counterparty` | Phase 2 | Candidate merchant/person/lender text clue or unknown. |
| `category` | Phase 2 | Candidate category or `unknown_review_needed`; a clue is not proof of purpose. |
| `classification_method` | Phase 2 | `rule` or `none`; later methods require a separately approved phase. |
| `confidence` | Phase 2 | `high`, `medium`, or `unknown` rule-strength label, not a probability. |
| `classification_reason` | Phase 2 | Safe explanation of the matched rule or why review is needed. |
| `classification_caveat` | Phase 2 | Limit on the interpretation, including sensitive-indicator cautions. |
| `classification_rule_version` | Phase 2 | Combined narration and alias rule-set version. |
| `issue_ids` | Yes | Validation/interpretation issues linked to this row. |
| `transform_version` | Yes | Normalizer/rule version applied. |

## Validation issue

An issue is an immutable observation produced by a processing stage. Later processing may add context but must not remove or rewrite the original finding.

| Field | Meaning |
| --- | --- |
| `issue_id` | Stable identifier within statement. |
| `statement_id` | Parent statement. |
| `transaction_id` | Optional affected transaction. |
| `source_row_number` | Optional source row, including rows that could not become transactions. |
| `stage` | `ingestion`, `parsing`, `normalization`, `validation`, `reconciliation`, or `aggregation`. |
| `severity` | `info`, `warning`, or `error`, under a documented policy. |
| `code` | Stable machine-readable issue code. Initial examples are listed in [validation](validation-and-reconciliation.md). |
| `message` | Human-readable explanation without sensitive data. |
| `field` | Optional affected semantic/source field. |
| `expected`, `observed` | Optional values or descriptions useful for diagnosis. |
| `rule_version` | Version of the rule that produced the issue. |

## Metric result

Every metric result must carry:

- Stable `metric_id` and `metric_version`.
- Status: `available` or `unavailable`.
- Value and unit when available; otherwise a reason.
- Observation window and coverage period.
- Formula/definition and relevant configuration values.
- Usable and excluded row counts.
- Contributing transaction IDs and issue IDs.
- Caveats, including transfer treatment and known linkage limitations.

The metric-specific definitions are in [metrics and evidence](metrics-and-evidence.md).

## Monthly summary

The Phase 1 summary is grouped by calendar month using the configured transaction-date convention. Each month reports total credits, total debits, net cash flow, usable/excluded row counts, evidence transaction IDs, issue IDs, calculation version, and caveats. The initial summary does not infer categories or remove self-transfers; the limitation must be explicit.

## Category vocabulary

Phase 2 row-level categories are candidate labels: `earned_income_candidate`, `internal_self_transfer_candidate`, `refund_reversal_candidate`, `loan_proceeds_candidate`, `existing_debt_repayment_candidate`, `rent_housing_candidate`, `utilities_candidate`, `business_supplier_candidate`, `everyday_spending_candidate`, `investment_savings_transfer_candidate`, `betting_gambling_candidate`, `atm_cash_withdrawal`, `cheque_nach_return`, and `unknown_review_needed`. These labels are narration-based and do not establish purpose or recurrence. Taxonomy changes require a version and evaluation notes.

## Related documents

See [CSV input](csv-input-contract.md), [validation](validation-and-reconciliation.md), [metrics](metrics-and-evidence.md), and [narration and categorization](narration-and-categorization.md).
