"""Exact-decimal Phase 3 indicator tests over fictional ledger rows."""

from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import uuid4

from app.domain.enums import Direction, ReconciliationStatus
from app.metrics.cash_flow_analysis import (
    CashFlowIssue,
    CashFlowTransaction,
    compute_cash_flow_analysis,
)


def _txn(
    day: date,
    amount: str,
    direction: Direction,
    category: str,
    counterparty: str | None,
    *,
    rail: str | None = None,
) -> CashFlowTransaction:
    return CashFlowTransaction(
        transaction_id=uuid4(),
        source_row_number=2,
        transaction_date=day,
        amount=Decimal(amount),
        direction=direction,
        currency="INR",
        payment_rail=rail,
        category=category,
        counterparty=counterparty,
        balance=None,
    )


class CashFlowAnalysisTests(unittest.TestCase):
    def test_recurring_flows_foir_surplus_cash_ratio_and_returns_are_exact(self) -> None:
        rows = []
        for month in (1, 2, 3):
            rows.append(_txn(date(2026, month, 5), "10000.00", Direction.CREDIT, "earned_income_candidate", "Acme Tech"))
            rows.append(_txn(date(2026, month, 6), "2000.00", Direction.DEBIT, "existing_debt_repayment_candidate", "Bajaj Finserv", rail="ach_nach"))
            rows.append(_txn(date(2026, month, 7), "1000.00", Direction.DEBIT, "rent_housing_candidate", "Home Owner"))
        rows.extend(
            [
                _txn(date(2026, 3, 8), "600.00", Direction.CREDIT, "earned_income_candidate", "One Client"),
                _txn(date(2026, 3, 9), "300.00", Direction.DEBIT, "atm_cash_withdrawal", None, rail="atm"),
                _txn(date(2026, 3, 10), "200.00", Direction.DEBIT, "cheque_nach_return", None, rail="ach_nach"),
                _txn(date(2026, 3, 11), "50.00", Direction.DEBIT, "betting_gambling_candidate", "Dream11", rail="upi"),
            ]
        )
        issue_id = uuid4()
        issue = CashFlowIssue(issue_id, rows[1].transaction_id, "MISSING_BALANCE")

        result = compute_cash_flow_analysis(
            transactions=rows,
            issues=[issue],
            currency="INR",
            reconciliation_status=ReconciliationStatus.UNAVAILABLE,
            invalid_row_count=0,
        )
        metrics = {item.metric_id: item for item in result.metrics}

        self.assertEqual(metrics["recurring_monthly_income"].value, "10000.00")
        self.assertEqual(metrics["recurring_mandatory_obligations"].value, "3000.00")
        self.assertEqual(metrics["foir_percent"].value, "20.00")
        self.assertEqual(metrics["recurring_income_variability_percent"].value, "0.00")
        self.assertEqual(metrics["estimated_monthly_surplus"].value, "7000.00")
        self.assertEqual(metrics["cash_withdrawal_ratio_percent"].value, "3.14")
        self.assertEqual(metrics["return_count_last_90_days"].value, "1")
        self.assertEqual(metrics["return_count_full_observed_period"].value, "1")
        self.assertEqual(metrics["betting_gambling_candidate_debits"].value, "50.00")
        self.assertIn(issue_id, metrics["recurring_mandatory_obligations"].issue_ids)
        self.assertEqual(len(result.income_by_month), 3)
        self.assertEqual(result.income_by_month[-1].irregular_income, Decimal("600.00"))
        self.assertEqual(metrics["low_balance_days"].status.value, "unavailable")

    def test_recurrence_requires_three_consecutive_months(self) -> None:
        rows = [
            _txn(date(2026, 1, 5), "5000.00", Direction.CREDIT, "earned_income_candidate", "Acme Tech"),
            _txn(date(2026, 3, 5), "5000.00", Direction.CREDIT, "earned_income_candidate", "Acme Tech"),
            _txn(date(2026, 4, 5), "5000.00", Direction.CREDIT, "earned_income_candidate", "Acme Tech"),
        ]
        result = compute_cash_flow_analysis(
            transactions=rows,
            issues=[],
            currency="INR",
            reconciliation_status=ReconciliationStatus.UNAVAILABLE,
            invalid_row_count=0,
        )
        metric = next(item for item in result.metrics if item.metric_id == "recurring_monthly_income")
        self.assertEqual(metric.status.value, "unavailable")
        self.assertEqual(result.recurring_flows, ())

    def test_balance_average_includes_dates_without_transactions(self) -> None:
        first = replace(_txn(date(2026, 1, 1), "100.00", Direction.CREDIT, "unknown_review_needed", None), balance=Decimal("100.00"))
        last = replace(_txn(date(2026, 1, 3), "60.00", Direction.DEBIT, "unknown_review_needed", None), balance=Decimal("40.00"), source_row_number=3)
        result = compute_cash_flow_analysis(
            transactions=[first, last], issues=[], currency="INR",
            reconciliation_status=ReconciliationStatus.RECONCILED, invalid_row_count=0,
        )
        metrics = {item.metric_id: item for item in result.metrics}
        self.assertEqual(metrics["end_of_day_balance_average"].value, "80.00")
        self.assertEqual(len(metrics["end_of_day_balance_average"].evidence_transaction_ids), 2)
        configured = compute_cash_flow_analysis(
            transactions=[first, last], issues=[], currency="INR",
            reconciliation_status=ReconciliationStatus.RECONCILED, invalid_row_count=0,
            low_balance_threshold=Decimal("50.00"),
        )
        self.assertEqual(next(m.value for m in configured.metrics if m.metric_id == "low_balance_days"), "1")


if __name__ == "__main__":
    unittest.main()
