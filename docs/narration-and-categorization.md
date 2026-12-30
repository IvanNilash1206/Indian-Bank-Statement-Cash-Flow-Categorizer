# Narration and Categorization

## Phase and status

Narration extraction and contextual categorization are proposed Phase 2 work. Phase 1 preserves raw narration and may leave derived fields unknown. No narration match by itself proves a transaction's purpose or customer behavior.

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

Potential categories are defined in [data model](data-model.md). Each classification must expose method, confidence or unknown state, supporting transaction IDs, rule/alias version, and caveats.

## Recurring flows and transfer handling

Repeated timing, similar amounts, counterparty consistency, and transaction context may support likely recurring income or obligations. Distinguish likely earned income from refunds, loan proceeds, and internal transfers only where evidence allows. A single IMPS credit is not sufficient evidence of income. Account linkage limits must be surfaced when assessing self-transfers.

## Sensitive indicators

Likely loan-app payments and betting/gambling matches are review indicators, not definitive facts. Expose candidate transactions and uncertainty. They must not independently trigger a lending decision. See [metrics and evidence](metrics-and-evidence.md).

## Evaluation

Measure rail extraction and categorization separately by category with precision, recall, confusion matrix, unknown/review rates, and examples of high-impact errors. Use synthetic labeled fixtures only; see [evaluation](evaluation.md).
