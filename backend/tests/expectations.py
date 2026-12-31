"""Independently hand-calculated expectations for synthetic QA fixtures.

This module intentionally does NOT import any backend aggregation, validation,
or normalization code. All totals and issue lists are derived by hand from the
static synthetic CSV fixtures under ``backend/tests/fixtures/``.
"""

from __future__ import annotations

from decimal import Decimal

MAPPING_ID = "synthetic_in_standard"
MAPPING_VERSION = "1.0.0"
EXPECTED_HEADERS = (
    "transaction_date",
    "value_date",
    "amount",
    "direction",
    "balance",
    "currency",
    "narration",
)
EXPECTED_FORMULA = "net_cash_flow = total_credits - total_debits"
EXPECTED_TRANSFER_CAVEAT = (
    "Phase 1 summary does not infer categories or exclude internal/self-transfers; "
    "credits and debits include all usable INR transactions."
)

# ---------------------------------------------------------------------------
# clean_statement.csv (physical rows 2..7)
# ---------------------------------------------------------------------------
# Row 2: 2026-01-05 | 15000.00 | CREDIT -> credit | bal 15000.00
# Row 3: 2026-01-08 |  2500.50 | DR     -> debit  | bal 12499.50 (15000.00 - 2500.50)
# Row 4: 2026-01-20 |     0.10 | CR     -> credit | bal 12499.60 (12499.50 + 0.10)
# Row 5: 2026-01-25 |     0.20 | credit -> credit | bal 12499.80 (12499.60 + 0.20)
# Row 6: 2026-02-02 |  1200.75 | DEBIT  -> debit  | bal 11299.05 (12499.80 - 1200.75)
# Row 7: 2026-02-15 |   300.25 | CR     -> credit | bal 11599.30 (11299.05 + 300.25)
CLEAN_STATEMENT_EXPECTATION = {
    "status": "accepted",
    "reconciliation_status": "reconciled",
    "currency": "INR",
    "observed_start": "2026-01-05",
    "observed_end": "2026-02-15",
    "raw_row_count": 6,
    "parsed_row_count": 6,
    "invalid_row_count": 0,
    "issue_counts": {"total": 0, "info": 0, "warning": 0, "error": 0},
    "months": {
        "2026-01": {
            "status": "available",
            "total_credits": "15000.30",  # 15000.00 + 0.10 + 0.20
            "total_debits": "2500.50",
            "net_cash_flow": "12499.80",  # 15000.30 - 2500.50
            "usable_row_count": 4,
            "excluded_row_count": 0,
            "coverage_start": "2026-01-05",
            "coverage_end": "2026-01-25",
            "evidence_source_rows": (2, 3, 4, 5),
        },
        "2026-02": {
            "status": "available",
            "total_credits": "300.25",
            "total_debits": "1200.75",
            "net_cash_flow": "-900.50",  # 300.25 - 1200.75
            "usable_row_count": 2,
            "excluded_row_count": 0,
            "coverage_start": "2026-02-02",
            "coverage_end": "2026-02-15",
            "evidence_source_rows": (6, 7),
        },
    },
    "quoted_comma_narration_row": 3,
    "quoted_comma_narration": "SYNTH/UPI/TXN0002/MERCHANT, A",
}

# ---------------------------------------------------------------------------
# issue_bearing_statement.csv (physical rows 2..13)
# ---------------------------------------------------------------------------
# Row  2: valid opening credit 10000.00 (bal 10000.00)
# Row  3: missing transaction_date -> invalid, ERROR MISSING_REQUIRED_FIELD
# Row  4: malformed transaction_date 01-02-2026 -> invalid, ERROR INVALID_DATE
# Row  5: excess precision amount 12.345 -> invalid, ERROR INVALID_AMOUNT
# Row  6: valid credit 500.00 (bal 10500.00) [re-anchor after invalid rows]
# Row  7: duplicate-looking row matching Row 6 (bal 10500.00) ->
#         WARNING DUPLICATE_LOOKING_ROW + ERROR BALANCE_MISMATCH (exp 11000.00, delta -500.00)
# Row  8: out-of-order date 2026-01-08, debit 100.00 (bal 10400.00) ->
#         WARNING OUT_OF_ORDER_ROW
# Row  9: ambiguous direction HOLD, 250.00 -> parsed(unknown), ERROR AMBIGUOUS_DIRECTION (excluded)
# Row 10: currency USD, debit 75.00 -> parsed(USD), ERROR CURRENCY_MISMATCH (excluded)
# Row 11: missing balance, debit 300.00 -> parsed(bal=None), WARNING MISSING_BALANCE
# Row 12: empty narration, debit 50.00 (bal 10000.00) -> parsed, WARNING MISSING_REQUIRED_FIELD
# Row 13: debit 100.00 (bal 9850.00, expected 9900.00, delta -50.00) -> ERROR BALANCE_MISMATCH
ISSUE_BEARING_EXPECTATION = {
    "status": "accepted_with_issues",
    "reconciliation_status": "mismatch_detected",
    "currency": "INR",
    "observed_start": "2026-01-01",
    "observed_end": "2026-01-22",
    "raw_row_count": 12,
    "parsed_row_count": 9,
    "invalid_row_count": 3,
    "invalid_source_rows": (3, 4, 5),
    "issue_counts": {"total": 11, "info": 0, "warning": 4, "error": 7},
    # (source_row_number, severity, code, field)
    "expected_issues": (
        (3, "error", "MISSING_REQUIRED_FIELD", "transaction_date"),
        (4, "error", "INVALID_DATE", "transaction_date"),
        (5, "error", "INVALID_AMOUNT", "amount"),
        (7, "warning", "DUPLICATE_LOOKING_ROW", None),
        (7, "error", "BALANCE_MISMATCH", "balance"),
        (8, "warning", "OUT_OF_ORDER_ROW", "transaction_date"),
        (9, "error", "AMBIGUOUS_DIRECTION", "direction"),
        (10, "error", "CURRENCY_MISMATCH", "currency"),
        (11, "warning", "MISSING_BALANCE", "balance"),
        (12, "warning", "MISSING_REQUIRED_FIELD", "narration"),
        (13, "error", "BALANCE_MISMATCH", "balance"),
    ),
    "months": {
        "2026-01": {
            "status": "available",
            # Credits: Row 2 (10000.00) + Row 6 (500.00) + Row 7 (500.00) = 11000.00
            "total_credits": "11000.00",
            # Debits: Row 8 (100.00) + Row 11 (300.00) + Row 12 (50.00) + Row 13 (100.00) = 550.00
            "total_debits": "550.00",
            # Net: 11000.00 - 550.00 = 10450.00
            "net_cash_flow": "10450.00",
            "usable_row_count": 7,
            "excluded_row_count": 2,  # Row 9 (unknown direction), Row 10 (USD)
            "coverage_start": "2026-01-01",
            "coverage_end": "2026-01-22",
            "excluded_source_rows": (9, 10),
        }
    },
    "balance_mismatch_deltas": {
        7: (Decimal("11000.00"), Decimal("10500.00"), Decimal("-500.00")),
        13: (Decimal("9900.00"), Decimal("9850.00"), Decimal("-50.00")),
    },
}
