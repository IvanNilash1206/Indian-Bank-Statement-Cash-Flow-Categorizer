# Validation and Balance Reconciliation

## Principles

Validation reports the condition of supplied data; it does not quietly rewrite the ledger. Keep each issue linked to its source row and, where possible, transaction. Preserve all earlier-stage issues. A failed or incomplete check must never appear as a clean check.

## Validation stages

### File and mapping checks

Check supported format, readable CSV structure, mapping presence/version, required semantic columns, and usable header mapping. An unsupported format, unusable CSV structure, or invalid mapping returns a file-level error with no persisted raw content. Structurally readable files may continue with row-level issues.

### Row checks

Check required transaction date, amount, and direction; date/decimal parseability; currency consistency; narration availability if required by the selected mapping; and duplicate-looking rows. Preserve invalid rows with raw values and issue links. Missing optional fields should be distinguished from malformed required fields.

V1 accepts INR only. A file-level declaration of another currency is rejected. A row-level conflict in an otherwise INR file is retained with a `CURRENCY_MISMATCH` issue and excluded from cash totals. Amounts with more than two fractional digits are invalid; never round them into the ledger.

### Ordering checks

Compare parsed transaction dates and source order. Out-of-order input is a warning unless the mapping explicitly defines an expected order and policy. Do not reorder source rows as a repair. Reconciliation order and same-day tie policy are TBD and must be stated by the mapping/configuration.

### Balance reconciliation

When enough adjacent running balances and transaction data exist, verify the configured relationship. For a chronological statement where the balance is post-transaction:

```text
expected_current_balance = previous_balance + credit_amount - debit_amount
mismatch = reported_current_balance - expected_current_balance
```

This formula is an example only; source banks may report balances before/after transactions or use other conventions. The actual convention, direction/order handling, and rounding tolerance must be explicit per supported mapping. Do not run this example formula where its assumptions are not established.

A reconciliation issue should include the row, prior and current balance evidence, signed transaction effect, expected value, observed value, delta, convention/config version, and tolerance applied. A mismatch is not auto-corrected.

If an intermediate balance is missing, identify the break and mark affected checks unavailable or partial according to the configured policy. Do not invent a balance or produce a cascade of false mismatches.

## Duplicate-looking rows

Use a documented heuristic based on available attributes such as date, amount, direction, narration, and balance. A duplicate match is only a review flag: legitimate identical transactions can occur. Do not deduplicate or discard rows automatically.

## Issue codes

Stable codes should be added as checks are implemented. Initial suggested names:

- `MISSING_REQUIRED_FIELD`
- `INVALID_DATE`
- `INVALID_AMOUNT`
- `ZERO_AMOUNT` (informational)
- `AMBIGUOUS_DIRECTION`
- `CURRENCY_MISMATCH`
- `DUPLICATE_LOOKING_ROW`
- `OUT_OF_ORDER_ROW`
- `MISSING_BALANCE`
- `BALANCE_MISMATCH`
- `UNSUPPORTED_FORMAT`
- `MAPPING_ERROR`

Each issue has a stage, severity, source row/transaction link when applicable, field, explanation, rule version, and expected/observed values where meaningful. Final code catalog and severity policy are TBD.

## Metric readiness

Validation should provide enough structured information for downstream metrics to decide whether a result is usable. The metric must identify excluded rows and relevant issue IDs. If coverage is insufficient, the result is unavailable with a reason, not zero.

## Related documents

See [data model](data-model.md), [CSV input](csv-input-contract.md), and [metrics and evidence](metrics-and-evidence.md).
