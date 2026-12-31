# Narration and Categorization

## Phase and status

Phase 2 implements deterministic narration extraction and conservative row-level category candidates. It preserves raw narration, assigns a rule version and explanation, and uses `unknown_review_needed` when no supported rule matches. Contextual recurrence and underwriting indicators remain later work. No narration match by itself proves a transaction's purpose or customer behavior.

## Narration processing

Process narration while retaining the exact raw source string. A normalized form may isolate useful clues from UTR/reference numbers, IFSC codes, timestamps, account fragments, or UPI handles. Cleanup must not remove a meaningful merchant, lender, employer, or person name merely because it is adjacent to identifiers. Preserve a reason/evidence trail for extracted clues.

Useful signals can include rail, direction marker, counterparty clue, return/bounce wording, and transaction-type terms. Bank-specific abbreviations and truncated names require versioned rules and evaluation.

Example synthetic shapes for rule design:

```text
UPI/DR/412398712345/SWIGGY-BLR/YESB/swiggy@ybl/Food
NEFT CR-SBIN0001234-ACME TECH PVT LTD-SAL OCT 26
ACH D- BAJAJ FINSERV-883719283
IMPS/P2A/40991234/RAMESH K/XX8821
NACH RETURN-INSUFFICIENT FUNDS
```

These are illustrative patterns, not a complete bank grammar or real customer records.

## Layered interpretation

1. Deterministic patterns identify strong rail and return markers.
2. Curated aliases match candidate counterparties while retaining match reason and source text.
3. Context across transactions supports cautious categorization and recurring-flow inference.
4. Unknown/review-needed is a valid outcome when evidence is weak or contradictory.

Potential categories are defined in [data model](data-model.md). Each classification exposes method, heuristic confidence (`high`, `medium`, or `unknown`), the transaction ID and raw source row as evidence, rule/alias version, a reason, and a caveat. Confidence describes rule strength; it is not a calibrated probability.

## Implemented Phase 2 rules

The rule set is `narration-rules-1.0.0+aliases-1.0.0`. It recognizes UPI, NEFT, IMPS, ACH/NACH, ATM/cash withdrawal, and cheque markers. It removes UPI handles, IFSC codes, long numeric references, masked account fragments, timestamps, direction markers, and known bank codes from normalized narration while leaving stored raw narration unchanged.

Curated counterparty aliases are versioned with the rule set. Alias matches return a candidate display name; otherwise a conservative rail-aware segment parser may return a text clue. Identifiers and generic transaction words are not returned as counterparties.

Categories are candidate labels for income, transfers, refunds/reversals, loan proceeds, debt repayment, housing, utilities, supplier payments, everyday spending, investment/savings transfers, and betting/gambling clues. ATM withdrawals and cheque/NACH returns have dedicated labels. Candidate labels do not establish purpose. One salary-like credit is `earned_income_candidate`, never recurring income; recurrence belongs to later contextual analysis.

`confidence=high` is reserved for explicit ATM or return markers. `medium` means a matching keyword or curated alias. `unknown` means no supported category rule matched. Unknown transactions use `classification_method=none` and `unknown_review_needed`. All matched rules return a reason and category-specific caveat. Betting/gambling wording is a review signal only.

## Recurring flows and transfer handling

Repeated timing, similar amounts, counterparty consistency, and transaction context may support likely recurring income or obligations. Distinguish likely earned income from refunds, loan proceeds, and internal transfers only where evidence allows. A single IMPS credit is not sufficient evidence of income. Account linkage limits must be surfaced when assessing self-transfers.

## Sensitive indicators

Likely loan-app payments and betting/gambling matches are review indicators, not definitive facts. Expose candidate transactions and uncertainty. They must not independently trigger a lending decision. See [metrics and evidence](metrics-and-evidence.md).

## Evaluation

Measure rail extraction and categorization separately by category with precision, recall, confusion matrix, unknown/review rates, and examples of high-impact errors. Use synthetic labeled fixtures only; see [evaluation](evaluation.md).
