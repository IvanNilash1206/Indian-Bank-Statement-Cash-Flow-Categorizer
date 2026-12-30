# Metrics and Evidence

## Contract for all metrics

Every result must state its metric/version, status, value and unit (when available), formula, coverage period, usable/excluded row counts, evidence transaction IDs, relevant issue IDs, and caveats. An unsupported result is `unavailable` with a reason, never a fabricated zero. Arithmetic must be deterministic and exact where money is involved. Formulas, category rules, windows, exclusions, and policy thresholds must be versioned.

Thresholds are lender policy settings, not universal credit rules. This document describes proposed measures, not validated underwriting policy.

## Phase 1: ledger summaries

### Monthly credits and debits

For calendar month `m`, sum amounts whose normalized direction is respectively credit or debit and whose dates meet the configured inclusion policy. Include only usable rows. Report separately the source row counts, included transaction IDs, excluded rows, and issues. Unknown-direction or invalid-amount rows are excluded and disclosed.

### Net monthly cash flow

```text
net_cash_flow_m = total_credits_m - total_debits_m
```

Phase 1 does not infer or exclude internal transfers. Every monthly summary must say that no self-transfer exclusion was applied. Month boundary/timezone policy follows date-only statement data; exact date convention remains a CSV mapping decision.

A month with no usable rows is unavailable rather than zero. Whether partially usable months remain available with caveats is controlled by a documented quality policy, still TBD.

## Later-phase income and stability

- **Recurring earned income:** monthly total of credits classified as likely recurring earned income; exclude likely self-transfers, loan proceeds, and refunds where evidence supports those labels.
- **Irregular earned income:** show separately from recurring income.
- **Income by month:** include counts, counterparties/clues, confidence, and supporting rows.
- **Variability:** choose and disclose a method (such as coefficient of variation) and minimum observation count. Method and minimum are TBD.

Do not count a lone ambiguous credit as recurring earned income. Show uncertainty and evidence.

## Obligations and FOIR

Estimate recurring mandatory outflows such as likely EMIs, rent, and core utilities. Debt obligations and non-debt fixed costs must be separately visible.

Proposed measure:

```text
FOIR (%) = estimated monthly fixed debt obligations / estimated monthly income * 100
```

Each result must state the exact income denominator, included debt categories, observation window, and excluded costs. If income is zero, missing, or inadequate, return unavailable with a reason. Thresholds are lender-configurable and not defined here.

## Surplus and liquidity

- **Net monthly cash flow:** credits minus debits, with transfer treatment stated.
- **Estimated monthly surplus:** eligible income minus recurring obligations and selected essential outflows; expose every component and category inclusion.
- **End-of-day balance buffer:** distribution and low/near-zero balance days only when balances and ordering allow reliable reconstruction.
- **Burn rate:** define as daily or monthly outflows; disclose method, period, and transfer treatment.
- **Liquidity pressure:** frequency/duration below configured thresholds, with dates, evidence, and threshold version.

Matched transfers between linked borrower accounts should not be counted as new income or consumption where evidence supports the match. Without account linkage, disclose possible double counting. Definitions and thresholds remain TBD.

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
