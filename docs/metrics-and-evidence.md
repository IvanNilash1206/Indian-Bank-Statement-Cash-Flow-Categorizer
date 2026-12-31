# Metrics and Evidence

## Contract for all metrics

Every result must state its metric/version, status, value and unit (when available), formula, coverage period, usable/excluded row counts, evidence transaction IDs, relevant issue IDs, and caveats. An unsupported result is `unavailable` with a reason, never a fabricated zero. Arithmetic must be deterministic and exact where money is involved. Formulas, category rules, windows, exclusions, and policy thresholds must be versioned.

Thresholds are lender policy settings, not universal credit rules. These deterministic engineering measures are not validated underwriting policy.

## Phase 1: ledger summaries

### Monthly credits and debits

For calendar month `m`, sum amounts whose normalized direction is respectively credit or debit and whose dates meet the configured inclusion policy. Include only usable rows. Report separately the source row counts, included transaction IDs, excluded rows, and issues. Unknown-direction or invalid-amount rows are excluded and disclosed.

### Net monthly cash flow

```text
net_cash_flow_m = total_credits_m - total_debits_m
```

Phase 1 does not infer or exclude internal transfers. Every monthly summary must say that no self-transfer exclusion was applied. Month boundary/timezone policy follows date-only statement data; exact date convention remains a CSV mapping decision.

A month with no usable rows is unavailable rather than zero. Whether partially usable months remain available with caveats is controlled by a documented quality policy, still TBD.

## Phase 3 recurrence rules and income

The current deterministic recurrence rule is versioned as part of `cash-flow-indicators-1.1.0`:

- A candidate must have a non-empty counterparty, the same candidate category and direction, and rows in at least **3 consecutive calendar months**.
- Monthly amounts are summed per counterparty/category. The recurrence is stable when `max(monthly sums) - min(monthly sums) <= max(20% of the median monthly sum, INR 1.00)`.
- Estimated monthly amount is the exact-decimal average of the observed month sums, rounded half-up to paise.
- Only `earned_income_candidate` credits can contribute to recurring earned income. Internal transfers, loan proceeds, refunds, unknown categories, and ambiguous credits do not qualify.
- Non-recurring earned-income candidates are reported separately by month and as an observed-period total.

These thresholds are engineering heuristics for synthetic-data evaluation, not lender policy or calibrated predictions. Evidence transaction IDs, counterparties, rule, quality issues, and caveats accompany each flow. A lone credit cannot qualify as recurring income.

## Obligations and FOIR

Recurring-income variability uses Decimal population standard deviation divided by mean monthly recurring income, as a percentage. It requires at least three positive observed monthly totals. Short-term loan-app attribution remains unavailable until a validated alias catalogue is configured.

Estimate recurring mandatory outflows such as likely EMIs, rent, and core utilities using the same recurrence rule. Debt obligations and non-debt fixed costs remain separately visible by category.

Proposed measure:

```text
FOIR (%) = estimated monthly fixed debt obligations / estimated monthly income * 100
```

The current denominator is estimated recurring earned income per month. The numerator is estimated recurring `existing_debt_repayment_candidate` only; rent and utilities do not enter FOIR. If recurring income is missing or zero, return unavailable with a reason. This definition is explicit for v1 and is not a universal lender policy.

## Surplus and liquidity

- **Net monthly cash flow:** credits minus debits, with transfer treatment stated.
- **Estimated monthly surplus:** recurring earned-income estimate minus recurring debt, rent, and utility candidate estimates. Irregular income and unclassified/one-off costs are excluded and disclosed.
- **End-of-day balance buffer:** min, mean, and max of the last source-order balance per calendar date, carried forward through dates without transactions within the observed period. Requires complete balances, successful reconciliation, no excluded currency rows, and no source ordering issues.
- **Burn rate:** usable INR debit sum divided by inclusive calendar days between first and last usable debit. Transfers remain included.
- **Liquidity pressure:** low-balance days are unavailable until a policy threshold is configured; the API does not invent a universal threshold.

Phase 3 excludes rows labeled as transfers from earned-income recurrence; the current single-statement API does not match transfers across accounts and does not remove them from ledger cash totals.

## Behavioral indicators

- **ACH/NACH and cheque returns:** counts and dates over the last 90 days and full observed period, with narration evidence and quality caveats.
- **Likely short-term loan-app outflows:** counterparty clues and recurring patterns; uncertain matches require review.
- **Likely betting/gambling outflows:** candidate debits, monthly totals, and changes relative to personal history. This is a review signal, not proof of behavior or a standalone adverse decision.
- **Cash withdrawal ratio:**

```text
cash_withdrawal_ratio = ATM/cash withdrawal debits / total debits
```

Use the same period and disclose numerator, denominator, row IDs, and treatment of unknown rail/category. Never infer what withdrawn cash was used for.
- Other stress signals require a defined rule, evidence, and policy before inclusion.

## Optional score

The first MVP should emphasize a transparent profile and flags. Any later score must document each factor's formula, direction, weight, missing-data treatment, configuration, version, evidence, and limitations. A score does not establish repayment or creditworthiness.

## Related documents

See [data model](data-model.md), [validation](validation-and-reconciliation.md), [categorization](narration-and-categorization.md), and [evaluation](evaluation.md).

## Phase 3 completion and limits

`LOW_BALANCE_THRESHOLD` is an optional nonnegative Decimal setting. Low-balance days use a strict less-than comparison and longest runs count consecutive reconstructed calendar dates. Complete, ordered, reconciled balances are required; reconstruction is bounded to 3,660 days. No threshold yields unavailable.

The API exposes cash numerator and debit denominator amounts, recurring debt component amounts, monthly betting/gambling candidate totals, and population income variability. Source rows excluded from each metric and relevant issues accompany its evidence. Candidate coverage is incomplete: zero detected matches is not evidence of absence. Loan-app subtype attribution remains unavailable until a validated catalogue exists. Monthly candidate totals support analyst comparison; automated spike thresholds are not assumed. Cross-account transfer matching is unavailable.

## UI chart projection
Monthly credit/debit bars share the largest available monthly total as scale maximum. The metrics module calculates Decimal percentages and serializes them as strings; zero/empty totals yield zero heights. These are presentation coordinates, not additional money totals. Exact amounts remain available in the ledger and chart labels.
