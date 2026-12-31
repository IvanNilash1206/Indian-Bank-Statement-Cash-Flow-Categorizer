"""Deterministic pipeline unit tests (no database or SQLAlchemy required).

Runs directly with either ``python -m unittest`` or ``pytest``.
Exercises the real backend ingestion, normalization, validation, and monthly
summary modules against synthetic fixtures and edge cases.
"""

from __future__ import annotations

import sys
import time
import unittest
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config.mappings import SYNTHETIC_IN_STANDARD_V1  # noqa: E402
from app.domain.enums import (  # noqa: E402
    Direction,
    IssueSeverity,
    MetricStatus,
    ReconciliationStatus,
    RowStatus,
)
from app.domain.errors import (  # noqa: E402
    FileValidationError,
    IngestionTimeoutError,
    PayloadTooLargeError,
)
from app.ingestion.csv_reader import parse_csv_bytes  # noqa: E402
from app.metrics.monthly_summary import (  # noqa: E402
    PHASE_1_FORMULA,
    PHASE_1_METRIC_VERSION,
    SummaryIssueInput,
    SummaryTransactionInput,
    compute_monthly_summaries,
)
from app.normalization.normalizer import normalize_row  # noqa: E402
from app.validation.validator import validate_statement_rows  # noqa: E402
from tests.expectations import (  # noqa: E402
    CLEAN_STATEMENT_EXPECTATION,
    EXPECTED_FORMULA,
    EXPECTED_HEADERS,
    EXPECTED_TRANSFER_CAVEAT,
    ISSUE_BEARING_EXPECTATION,
)
from tests.helpers import load_fixture_bytes  # noqa: E402


def _run_pipeline(
    content: bytes,
    *,
    max_data_rows: int = 50_000,
    timeout_seconds: float = 30.0,
):
    """Execute real deterministic pipeline stages without persistence."""
    mapping = SYNTHETIC_IN_STANDARD_V1
    deadline = time.monotonic() + timeout_seconds
    parsed = parse_csv_bytes(
        content,
        mapping,
        max_data_rows=max_data_rows,
        deadline_monotonic=deadline,
    )
    statement_id = uuid4()
    header_count = len(parsed.headers)

    normalized_rows = []
    transactions = []
    all_issues = []

    for src_row in parsed.rows:
        norm = normalize_row(
            statement_id=statement_id,
            source_row=src_row,
            header_count=header_count,
            mapping=mapping,
        )
        normalized_rows.append(norm)
        if norm.transaction is not None:
            transactions.append(norm.transaction)
        all_issues.extend(norm.issues)

    validation = validate_statement_rows(
        statement_id=statement_id,
        rows=tuple(normalized_rows),
        mapping=mapping,
    )
    all_issues.extend(validation.issues)

    invalid_row_count = sum(1 for r in normalized_rows if r.row_status == RowStatus.INVALID)
    months, statement_issue_ids = compute_monthly_summaries(
        transactions=[
            SummaryTransactionInput(
                transaction_id=t.transaction_id,
                source_row_number=t.source_row_number,
                transaction_date=t.transaction_date,
                amount=t.amount,
                direction=t.direction,
                currency=t.currency,
            )
            for t in transactions
        ],
        issues=[
            SummaryIssueInput(
                issue_id=i.issue_id,
                transaction_id=i.transaction_id,
                code=i.code,
            )
            for i in all_issues
        ],
        currency=mapping.currency,
        reconciliation_status=validation.reconciliation_status,
        invalid_row_count=invalid_row_count,
    )
    return parsed, normalized_rows, transactions, all_issues, validation, months, statement_issue_ids


class CleanStatementPipelineTests(unittest.TestCase):
    def test_clean_statement_reconciles_and_matches_hand_calculated_totals(self) -> None:
        raw = load_fixture_bytes("clean_statement.csv")
        parsed, norm_rows, txns, issues, validation, months, stmt_issue_ids = _run_pipeline(raw)
        exp = CLEAN_STATEMENT_EXPECTATION

        # Header order and physical row identity
        self.assertEqual(parsed.headers, EXPECTED_HEADERS)
        self.assertEqual(len(norm_rows), exp["raw_row_count"])
        self.assertEqual(len(txns), exp["parsed_row_count"])
        self.assertEqual([r.source_row.row_number for r in norm_rows], [2, 3, 4, 5, 6, 7])
        self.assertEqual(issues, [])
        self.assertEqual(stmt_issue_ids, [])
        self.assertEqual(validation.reconciliation_status, ReconciliationStatus.RECONCILED)

        # Quoted comma narration preserved verbatim
        row3 = norm_rows[1]
        self.assertEqual(row3.source_row.row_number, exp["quoted_comma_narration_row"])
        self.assertEqual(row3.transaction.raw_narration, exp["quoted_comma_narration"])
        self.assertEqual(
            [cell.header for cell in row3.source_row.raw_cells],
            list(EXPECTED_HEADERS),
        )
        self.assertEqual(
            [cell.column_index for cell in row3.source_row.raw_cells],
            list(range(len(EXPECTED_HEADERS))),
        )

        # Exact Decimal (never float)
        for txn in txns:
            self.assertIsInstance(txn.amount, Decimal)
            self.assertIsInstance(txn.balance, Decimal)

        # Hand-calculated monthly totals & evidence links
        self.assertEqual([m.month for m in months], ["2026-01", "2026-02"])
        row_by_txn_id = {t.transaction_id: t.source_row_number for t in txns}
        for month_result in months:
            exp_m = exp["months"][month_result.month]
            self.assertEqual(month_result.status, MetricStatus.AVAILABLE)
            self.assertEqual(f"{month_result.total_credits:.2f}", exp_m["total_credits"])
            self.assertEqual(f"{month_result.total_debits:.2f}", exp_m["total_debits"])
            self.assertEqual(f"{month_result.net_cash_flow:.2f}", exp_m["net_cash_flow"])
            self.assertEqual(month_result.formula, PHASE_1_FORMULA)
            self.assertEqual(month_result.formula, EXPECTED_FORMULA)
            self.assertEqual(month_result.metric_version, PHASE_1_METRIC_VERSION)
            self.assertEqual(month_result.usable_row_count, exp_m["usable_row_count"])
            self.assertEqual(month_result.excluded_row_count, exp_m["excluded_row_count"])
            self.assertEqual(month_result.coverage_start.isoformat(), exp_m["coverage_start"])
            self.assertEqual(month_result.coverage_end.isoformat(), exp_m["coverage_end"])
            self.assertIn(EXPECTED_TRANSFER_CAVEAT, month_result.caveats)
            self.assertEqual(
                tuple(row_by_txn_id[tid] for tid in month_result.evidence_transaction_ids),
                exp_m["evidence_source_rows"],
            )
            self.assertEqual(month_result.excluded_transaction_ids, ())
            self.assertEqual(month_result.issue_ids, ())

    def test_utf8_bom_csv_accepted_cleanly(self) -> None:
        raw = b"\xef\xbb\xbf" + load_fixture_bytes("clean_statement.csv")
        parsed, _, txns, issues, validation, _, _ = _run_pipeline(raw)
        self.assertEqual(parsed.headers[0], "transaction_date")
        self.assertEqual(len(txns), 6)
        self.assertEqual(issues, [])
        self.assertEqual(validation.reconciliation_status, ReconciliationStatus.RECONCILED)


class IssueBearingStatementPipelineTests(unittest.TestCase):
    def test_issue_bearing_statement_retains_all_rows_and_matches_expectations(self) -> None:
        raw = load_fixture_bytes("issue_bearing_statement.csv")
        parsed, norm_rows, txns, issues, validation, months, stmt_issue_ids = _run_pipeline(raw)
        exp = ISSUE_BEARING_EXPECTATION

        # All physical rows retained in source order
        self.assertEqual(len(norm_rows), exp["raw_row_count"])
        self.assertEqual([r.source_row.row_number for r in norm_rows], list(range(2, 14)))
        parsed_count = sum(1 for r in norm_rows if r.row_status == RowStatus.PARSED)
        invalid_count = sum(1 for r in norm_rows if r.row_status == RowStatus.INVALID)
        self.assertEqual(parsed_count, exp["parsed_row_count"])
        self.assertEqual(invalid_count, exp["invalid_row_count"])
        self.assertEqual(
            tuple(r.source_row.row_number for r in norm_rows if r.row_status == RowStatus.INVALID),
            exp["invalid_source_rows"],
        )
        self.assertEqual(len(txns), exp["parsed_row_count"])
        self.assertEqual(validation.reconciliation_status, ReconciliationStatus.MISMATCH_DETECTED)

        # Exact issue inventory: (row_number, severity, code, field)
        actual_issues = sorted(
            (i.source_row_number, i.severity.value, i.code, i.field) for i in issues
        )
        expected_issues = sorted(exp["expected_issues"])
        self.assertEqual(actual_issues, expected_issues)

        # Severity counts
        counts = {
            "total": len(issues),
            "info": sum(1 for i in issues if i.severity == IssueSeverity.INFO),
            "warning": sum(1 for i in issues if i.severity == IssueSeverity.WARNING),
            "error": sum(1 for i in issues if i.severity == IssueSeverity.ERROR),
        }
        self.assertEqual(counts, exp["issue_counts"])

        # Excess precision rejected without rounding (raw text preserved on source row)
        row5 = next(r for r in norm_rows if r.source_row.row_number == 5)
        self.assertIsNone(row5.transaction)
        self.assertEqual(row5.source_row.fields_by_semantic["amount"], "12.345")
        row5_issue = next(i for i in issues if i.source_row_number == 5)
        self.assertEqual(row5_issue.observed["reason"], "excess_precision")

        # Duplicate-looking row retained (not dropped) and flagged
        txn_rows = [t.source_row_number for t in txns]
        self.assertIn(6, txn_rows)
        self.assertIn(7, txn_rows)

        # Balance mismatch deltas match hand calculation
        for row_num, (exp_bal, rep_bal, exp_delta) in exp["balance_mismatch_deltas"].items():
            bal_issue = next(
                i for i in issues if i.source_row_number == row_num and i.code == "BALANCE_MISMATCH"
            )
            self.assertEqual(Decimal(bal_issue.expected["expected_balance"]), exp_bal)
            self.assertEqual(Decimal(bal_issue.observed["reported_balance"]), rep_bal)
            self.assertEqual(Decimal(bal_issue.observed["delta"]), exp_delta)

        # Unknown direction and currency mismatch retained but excluded from monthly totals
        row9_txn = next(t for t in txns if t.source_row_number == 9)
        self.assertEqual(row9_txn.direction, Direction.UNKNOWN)
        row10_txn = next(t for t in txns if t.source_row_number == 10)
        self.assertEqual(row10_txn.currency, "USD")

        # Monthly summary matches hand-calculated totals and caveats
        self.assertEqual(len(months), 1)
        jan = months[0]
        exp_jan = exp["months"]["2026-01"]
        self.assertEqual(jan.month, "2026-01")
        self.assertEqual(f"{jan.total_credits:.2f}", exp_jan["total_credits"])
        self.assertEqual(f"{jan.total_debits:.2f}", exp_jan["total_debits"])
        self.assertEqual(f"{jan.net_cash_flow:.2f}", exp_jan["net_cash_flow"])
        self.assertEqual(jan.usable_row_count, exp_jan["usable_row_count"])
        self.assertEqual(jan.excluded_row_count, exp_jan["excluded_row_count"])
        self.assertEqual(jan.coverage_start.isoformat(), exp_jan["coverage_start"])
        self.assertEqual(jan.coverage_end.isoformat(), exp_jan["coverage_end"])
        row_by_txn_id = {t.transaction_id: t.source_row_number for t in txns}
        self.assertEqual(
            tuple(row_by_txn_id[tid] for tid in jan.excluded_transaction_ids),
            exp_jan["excluded_source_rows"],
        )
        # 3 invalid-row issues have transaction_id=None -> statement_issue_ids
        self.assertEqual(len(stmt_issue_ids), 3)
        # 8 transaction-linked issues appear in month.issue_ids
        self.assertEqual(len(jan.issue_ids), 8)
        self.assertIn(EXPECTED_TRANSFER_CAVEAT, jan.caveats)


class EdgeCaseAndMalformedInputTests(unittest.TestCase):
    def test_missing_required_header_rejected(self) -> None:
        raw = load_fixture_bytes("missing_required_header.csv")
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "MAPPING_ERROR")

    def test_duplicate_header_rejected(self) -> None:
        raw = load_fixture_bytes("duplicate_headers.csv")
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "MAPPING_ERROR")

    def test_unnamed_header_rejected(self) -> None:
        raw = load_fixture_bytes("unnamed_header.csv")
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "MAPPING_ERROR")

    def test_empty_file_rejected(self) -> None:
        raw = load_fixture_bytes("empty_file.csv")
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "EMPTY_FILE")

    def test_invalid_utf8_rejected(self) -> None:
        raw = b"transaction_date,amount,direction,narration\n2026-01-01,10.00,CR,\xff\xfe\n"
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "INVALID_ENCODING")

    def test_nul_bytes_rejected(self) -> None:
        raw = b"transaction_date,amount,direction,narration\n2026-01-01,10.00,CR,SYNTH\x00BAD\n"
        with self.assertRaises(FileValidationError) as ctx:
            _run_pipeline(raw)
        self.assertEqual(ctx.exception.code, "INVALID_CSV_STRUCTURE")

    def test_row_cap_exceeded_raises_payload_too_large(self) -> None:
        csv_bytes = (
            "transaction_date,amount,direction,narration\n"
            "2026-01-01,1.00,CR,SYNTH/R1\n"
            "2026-01-02,2.00,CR,SYNTH/R2\n"
            "2026-01-03,3.00,CR,SYNTH/R3\n"
        ).encode("utf-8")
        with self.assertRaises(PayloadTooLargeError) as ctx:
            _run_pipeline(csv_bytes, max_data_rows=2)
        self.assertEqual(ctx.exception.code, "ROW_LIMIT_EXCEEDED")
        self.assertEqual(ctx.exception.source_row_number, 4)

    def test_expired_deadline_raises_ingestion_timeout(self) -> None:
        raw = load_fixture_bytes("clean_statement.csv")
        with self.assertRaises(IngestionTimeoutError) as ctx:
            _run_pipeline(raw, timeout_seconds=-1.0)
        self.assertEqual(ctx.exception.code, "INGESTION_TIMEOUT")

    def test_amount_formats_and_zero_amount_and_negative_overdraft_balance(self) -> None:
        csv_bytes = (
            "transaction_date,value_date,amount,direction,balance,currency,narration\n"
            "2026-01-01,2026-01-01,0.00,CR,-150.50,INR,SYNTH/OVERDRAFT-ZERO\n"
            "2026-01-02,bad-date,100,DR,-250.50,INR,SYNTH/INT-AMT-BAD-VAL-DATE\n"
            "2026-01-03,,100.5,CR,-150.00,INR,SYNTH/ONE-DECIMAL\n"
            "2026-01-04,,-5.00,DR,-155.00,INR,SYNTH/NEG-AMOUNT\n"
            "2026-01-05,,1e2,CR,-55.00,INR,SYNTH/SCI-NOTATION\n"
            "2026-01-06,,100.00,CR,-55.123,INR,SYNTH/BAL-EXCESS-PREC\n"
            "2026-01-07,,\"1,000.00\",CR,944.88,INR,SYNTH/COMMA-AMT\n"
            "2026-01-08,,₹50.00,DR,894.88,INR,SYNTH/SYMBOL-AMT\n"
        ).encode("utf-8")
        _, norm_rows, txns, issues, _, _, _ = _run_pipeline(csv_bytes)

        # Row 2: zero amount info issue, negative overdraft balance accepted
        row2_txn = next(t for t in txns if t.source_row_number == 2)
        self.assertEqual(row2_txn.balance, Decimal("-150.50"))
        self.assertTrue(any(i.source_row_number == 2 and i.code == "ZERO_AMOUNT" for i in issues))

        # Row 3: invalid value_date warning, integer amount normalized to 100.00
        row3_txn = next(t for t in txns if t.source_row_number == 3)
        self.assertEqual(row3_txn.amount, Decimal("100.00"))
        self.assertTrue(
            any(
                i.source_row_number == 3 and i.code == "INVALID_DATE" and i.field == "value_date"
                for i in issues
            )
        )

        # Row 4: 1-decimal amount normalized to 100.50
        row4_txn = next(t for t in txns if t.source_row_number == 4)
        self.assertEqual(row4_txn.amount, Decimal("100.50"))

        # Rows 5, 6, 8, 9: negative, scientific, comma, currency symbol rejected
        for bad_row in (5, 6, 8, 9):
            row = next(r for r in norm_rows if r.source_row.row_number == bad_row)
            self.assertEqual(row.row_status, RowStatus.INVALID)
            self.assertTrue(
                any(i.source_row_number == bad_row and i.code == "INVALID_AMOUNT" for i in issues)
            )

        # Row 7: balance excess precision emits INVALID_AMOUNT on balance and leaves balance=None
        row7_txn = next(t for t in txns if t.source_row_number == 7)
        self.assertIsNone(row7_txn.balance)
        self.assertTrue(
            any(
                i.source_row_number == 7 and i.code == "INVALID_AMOUNT" and i.field == "balance"
                for i in issues
            )
        )

    def test_malformed_row_extra_and_missing_columns_retained(self) -> None:
        csv_bytes = (
            "transaction_date,amount,direction,narration\n"
            "2026-01-01,10.00,CR,SYNTH/EXTRA,EXTRA_CELL\n"
            "2026-01-02,20.00,DR\n"
        ).encode("utf-8")
        _, norm_rows, _, issues, _, _, _ = _run_pipeline(csv_bytes)
        self.assertEqual(len(norm_rows), 2)
        self.assertEqual(len(norm_rows[0].source_row.raw_cells), 5)
        self.assertEqual(norm_rows[0].source_row.raw_cells[4].value, "EXTRA_CELL")
        self.assertTrue(
            any(i.source_row_number == 2 and i.code == "MALFORMED_ROW" for i in issues)
        )
        self.assertTrue(
            any(i.source_row_number == 3 and i.code == "MALFORMED_ROW" for i in issues)
        )

    def test_blank_line_between_rows_shifts_physical_row_number(self) -> None:
        """Blank physical lines are reflected in subsequent source row numbers."""
        csv_bytes = (
            "transaction_date,amount,direction,narration\n"
            "2026-01-01,10.00,CR,SYNTH/LINE-2\n"
            "\n"
            "2026-01-02,20.00,DR,SYNTH/LINE-4\n"
        ).encode("utf-8")
        _, norm_rows, _, _, _, _, _ = _run_pipeline(csv_bytes)
        # Blank physical row 3 is retained as invalid source evidence.
        self.assertEqual(
            [r.source_row.row_number for r in norm_rows],
            [2, 3, 4],
            "Physical CSV row numbering shifted across a blank line.",
        )

    def test_malformed_csv_quotes_are_rejected_as_file_structure_error(self) -> None:
        csv_bytes = (
            "transaction_date,amount,direction,narration\n"
            '"2026-01-01,10.00,CR,SYNTH/UNCLOSED\n'
        ).encode("utf-8")
        with self.assertRaises(FileValidationError) as caught:
            _run_pipeline(csv_bytes)
        self.assertEqual(caught.exception.code, "INVALID_CSV_STRUCTURE")


if __name__ == "__main__":
    unittest.main()
