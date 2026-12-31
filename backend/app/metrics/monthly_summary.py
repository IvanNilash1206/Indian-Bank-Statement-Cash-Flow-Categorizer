"""Deterministic Phase 1 monthly ledger summary calculation with evidence links."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.domain.enums import Direction, MetricStatus, ReconciliationStatus

PHASE_1_METRIC_ID = "monthly_ledger_summary"
PHASE_1_METRIC_VERSION = "1.0.0"
PHASE_1_FORMULA = "net_cash_flow = total_credits - total_debits"
TRANSFER_CAVEAT = (
    "Phase 1 summary does not infer categories or exclude internal/self-transfers; "
    "credits and debits include all usable INR transactions."
)


@dataclass(frozen=True)
class SummaryTransactionInput:
    """Minimal immutable view of a persisted transaction needed for monthly totals."""

    transaction_id: UUID
    source_row_number: int
    transaction_date: date
    amount: Decimal
    direction: Direction
    currency: str | None


@dataclass(frozen=True)
class SummaryIssueInput:
    """Minimal immutable view of a persisted validation issue for evidence linking."""

    issue_id: UUID
    transaction_id: UUID | None
    code: str


@dataclass(frozen=True)
class MonthlySummaryResult:
    """Computed deterministic summary for a single calendar month."""

    month: str
    status: MetricStatus
    unavailable_reason: str | None
    total_credits: Decimal | None
    total_debits: Decimal | None
    net_cash_flow: Decimal | None
    formula: str
    metric_id: str
    metric_version: str
    currency: str
    coverage_start: date | None
    coverage_end: date | None
    usable_row_count: int
    excluded_row_count: int
    evidence_transaction_ids: tuple[UUID, ...]
    excluded_transaction_ids: tuple[UUID, ...]
    issue_ids: tuple[UUID, ...]
    caveats: tuple[str, ...]


def derive_reconciliation_status(
    *,
    balance_reconciliation_enabled: bool,
    transaction_count: int,
    invalid_row_count: int,
    has_balance_mismatch: bool,
    has_balance_break: bool,
) -> ReconciliationStatus:
    """Derive statement reconciliation status consistently from persisted evidence."""
    if not balance_reconciliation_enabled:
        return ReconciliationStatus.UNAVAILABLE
    if has_balance_mismatch:
        return ReconciliationStatus.MISMATCH_DETECTED
    if transaction_count >= 2 and invalid_row_count == 0 and not has_balance_break:
        return ReconciliationStatus.RECONCILED
    return ReconciliationStatus.UNAVAILABLE


def compute_monthly_summaries(
    *,
    transactions: list[SummaryTransactionInput],
    issues: list[SummaryIssueInput],
    currency: str,
    reconciliation_status: ReconciliationStatus,
    invalid_row_count: int,
) -> tuple[list[MonthlySummaryResult], list[UUID]]:
    """Aggregate monthly credits, debits, and net cash flow using exact Decimal arithmetic."""
    issues_by_txn: dict[UUID, list[SummaryIssueInput]] = defaultdict(list)
    statement_issue_ids: list[UUID] = []

    for issue in issues:
        if issue.transaction_id is not None:
            issues_by_txn[issue.transaction_id].append(issue)
        else:
            statement_issue_ids.append(issue.issue_id)

    txns_by_month: dict[str, list[SummaryTransactionInput]] = defaultdict(list)
    for txn in transactions:
        month_key = f"{txn.transaction_date.year:04d}-{txn.transaction_date.month:02d}"
        txns_by_month[month_key].append(txn)

    results: list[MonthlySummaryResult] = []
    for month_key in sorted(txns_by_month.keys()):
        month_txns = sorted(
            txns_by_month[month_key],
            key=lambda t: (t.transaction_date, t.source_row_number),
        )
        total_credits = Decimal("0.00")
        total_debits = Decimal("0.00")
        usable_ids: list[UUID] = []
        excluded_ids: list[UUID] = []
        month_issue_ids: list[UUID] = []
        seen_issue_ids: set[UUID] = set()
        usable_dates: list[date] = []
        has_mismatch_in_month = False
        has_missing_balance_in_month = False
        has_currency_mismatch_in_month = False
        has_unknown_direction_in_month = False

        for txn in month_txns:
            txn_issues = issues_by_txn.get(txn.transaction_id, [])
            is_currency_mismatch = any(i.code == "CURRENCY_MISMATCH" for i in txn_issues) or (
                txn.currency is not None and txn.currency.upper() != currency.upper()
            )

            for issue in txn_issues:
                if issue.issue_id not in seen_issue_ids:
                    seen_issue_ids.add(issue.issue_id)
                    month_issue_ids.append(issue.issue_id)
                if issue.code == "BALANCE_MISMATCH":
                    has_mismatch_in_month = True
                elif issue.code == "MISSING_BALANCE":
                    has_missing_balance_in_month = True

            if is_currency_mismatch:
                has_currency_mismatch_in_month = True
                excluded_ids.append(txn.transaction_id)
                continue

            if txn.direction == Direction.CREDIT:
                total_credits += txn.amount
                usable_ids.append(txn.transaction_id)
                usable_dates.append(txn.transaction_date)
            elif txn.direction == Direction.DEBIT:
                total_debits += txn.amount
                usable_ids.append(txn.transaction_id)
                usable_dates.append(txn.transaction_date)
            else:
                has_unknown_direction_in_month = True
                excluded_ids.append(txn.transaction_id)

        caveats: list[str] = [TRANSFER_CAVEAT]
        if has_mismatch_in_month or reconciliation_status == ReconciliationStatus.MISMATCH_DETECTED:
            caveats.append(
                "Running-balance mismatch detected in this statement; review linked issues before relying on totals."
            )
        if has_missing_balance_in_month:
            caveats.append("One or more rows in this month are missing a running balance.")
        if has_currency_mismatch_in_month:
            caveats.append(
                "One or more rows in this month had a currency mismatch and were excluded from cash totals."
            )
        if has_unknown_direction_in_month:
            caveats.append(
                "One or more rows in this month had an unknown direction and were excluded from cash totals."
            )
        if invalid_row_count > 0:
            caveats.append(
                f"Statement contains {invalid_row_count} invalid source row(s) that could not be normalized or assigned to a month."
            )

        if not usable_ids:
            results.append(
                MonthlySummaryResult(
                    month=month_key,
                    status=MetricStatus.UNAVAILABLE,
                    unavailable_reason="No usable credit or debit INR transactions in this month.",
                    total_credits=None,
                    total_debits=None,
                    net_cash_flow=None,
                    formula=PHASE_1_FORMULA,
                    metric_id=PHASE_1_METRIC_ID,
                    metric_version=PHASE_1_METRIC_VERSION,
                    currency=currency,
                    coverage_start=None,
                    coverage_end=None,
                    usable_row_count=0,
                    excluded_row_count=len(excluded_ids),
                    evidence_transaction_ids=(),
                    excluded_transaction_ids=tuple(excluded_ids),
                    issue_ids=tuple(month_issue_ids),
                    caveats=tuple(caveats),
                )
            )
        else:
            net_cash_flow = total_credits - total_debits
            results.append(
                MonthlySummaryResult(
                    month=month_key,
                    status=MetricStatus.AVAILABLE,
                    unavailable_reason=None,
                    total_credits=total_credits,
                    total_debits=total_debits,
                    net_cash_flow=net_cash_flow,
                    formula=PHASE_1_FORMULA,
                    metric_id=PHASE_1_METRIC_ID,
                    metric_version=PHASE_1_METRIC_VERSION,
                    currency=currency,
                    coverage_start=min(usable_dates),
                    coverage_end=max(usable_dates),
                    usable_row_count=len(usable_ids),
                    excluded_row_count=len(excluded_ids),
                    evidence_transaction_ids=tuple(usable_ids),
                    excluded_transaction_ids=tuple(excluded_ids),
                    issue_ids=tuple(month_issue_ids),
                    caveats=tuple(caveats),
                )
            )

    return results, statement_issue_ids


def chart_percentages(months):
    """Shared chart scale, calculated with Decimal and serialized as strings."""
    maximum = max([value for month in months for value in (month.total_credits, month.total_debits) if value is not None] or [Decimal("0")])
    return {month.month:(f"{(month.total_credits or Decimal('0')) / maximum * 100:.2f}" if maximum else "0.00", f"{(month.total_debits or Decimal('0')) / maximum * 100:.2f}" if maximum else "0.00") for month in months}
