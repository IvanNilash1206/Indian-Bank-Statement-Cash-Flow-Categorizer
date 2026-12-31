"""Versioned, exact-decimal Phase 3 cash-flow indicators with row evidence."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.domain.enums import Direction, MetricStatus, ReconciliationStatus

CASH_FLOW_METRIC_VERSION = "cash-flow-indicators-1.1.0"
CENT = Decimal("0.01")
RECURRENCE_MONTHS = 3
RECURRENCE_AMOUNT_TOLERANCE = Decimal("0.20")
RECURRENCE_MIN_AMOUNT_TOLERANCE = Decimal("1.00")
RECURRENCE_RULE = (
    "Same non-empty counterparty and candidate category in 3 or more consecutive calendar months; "
    "monthly summed amount spread <= max(20% of median, INR 1.00)."
)
OBLIGATION_CATEGORIES = frozenset(
    {
        "existing_debt_repayment_candidate",
        "rent_housing_candidate",
        "utilities_candidate",
    }
)


@dataclass(frozen=True)
class CashFlowTransaction:
    transaction_id: UUID
    source_row_number: int
    transaction_date: date
    amount: Decimal
    direction: Direction
    currency: str | None
    payment_rail: str | None
    category: str | None
    counterparty: str | None
    balance: Decimal | None


@dataclass(frozen=True)
class CashFlowIssue:
    issue_id: UUID
    transaction_id: UUID | None
    code: str


@dataclass(frozen=True)
class MetricResult:
    metric_id: str
    status: MetricStatus
    value: str | None
    unit: str
    formula: str
    unavailable_reason: str | None
    coverage_start: date | None
    coverage_end: date | None
    usable_row_count: int
    excluded_row_count: int
    evidence_transaction_ids: tuple[UUID, ...]
    issue_ids: tuple[UUID, ...]
    caveats: tuple[str, ...]


@dataclass(frozen=True)
class RecurringFlow:
    flow_type: str
    category: str
    counterparty: str
    estimated_monthly_amount: Decimal
    observed_months: int
    evidence_transaction_ids: tuple[UUID, ...]
    issue_ids: tuple[UUID, ...]


@dataclass(frozen=True)
class MonthlyIncome:
    month: str
    recurring_income: Decimal
    irregular_income: Decimal
    recurring_evidence_ids: tuple[UUID, ...]
    irregular_evidence_ids: tuple[UUID, ...]
    issue_ids: tuple[UUID, ...]


@dataclass(frozen=True)
class CashFlowAnalysis:
    metric_version: str
    coverage_start: date | None
    coverage_end: date | None
    metrics: tuple[MetricResult, ...]
    recurring_flows: tuple[RecurringFlow, ...]
    income_by_month: tuple[MonthlyIncome, ...]


def _money(value: Decimal) -> str:
    return format(value.quantize(CENT, rounding=ROUND_HALF_UP), ".2f")


def _month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def _consecutive_months(months: list[str]) -> bool:
    indexes = [int(key[:4]) * 12 + int(key[5:7]) for key in sorted(set(months))]
    return len(indexes) >= RECURRENCE_MONTHS and all(
        current == previous + 1 for previous, current in zip(indexes, indexes[1:])
    )


def _median(values: list[Decimal]) -> Decimal:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal("2")


def _issue_ids_for(
    transaction_ids: set[UUID], issues_by_transaction: dict[UUID, list[UUID]]
) -> tuple[UUID, ...]:
    return tuple(
        issue_id
        for transaction_id in sorted(transaction_ids, key=str)
        for issue_id in issues_by_transaction.get(transaction_id, [])
    )


def _recurring_flows(
    transactions: list[CashFlowTransaction],
    valid_currency: str,
    issues_by_transaction: dict[UUID, list[UUID]],
) -> tuple[list[RecurringFlow], set[UUID], set[UUID]]:
    grouped: dict[tuple[str, str, str], list[CashFlowTransaction]] = defaultdict(list)
    for transaction in transactions:
        if (
            transaction.currency is not None
            and transaction.currency.upper() != valid_currency.upper()
        ):
            continue
        if transaction.amount <= 0:
            continue
        if not transaction.counterparty or not transaction.category:
            continue
        flow_type: str | None = None
        if (
            transaction.category == "earned_income_candidate"
            and transaction.direction == Direction.CREDIT
        ):
            flow_type = "income"
        elif (
            transaction.category in OBLIGATION_CATEGORIES
            and transaction.direction == Direction.DEBIT
        ):
            flow_type = "obligation"
        if flow_type is not None:
            grouped[(flow_type, transaction.category, transaction.counterparty)].append(
                transaction
            )

    flows: list[RecurringFlow] = []
    recurring_income_ids: set[UUID] = set()
    recurring_obligation_ids: set[UUID] = set()
    for (flow_type, category, counterparty), group in sorted(grouped.items()):
        by_month: dict[str, list[CashFlowTransaction]] = defaultdict(list)
        for transaction in group:
            by_month[_month_key(transaction.transaction_date)].append(transaction)
        month_keys = sorted(by_month)
        if not _consecutive_months(month_keys):
            continue
        monthly_amounts = [
            sum((transaction.amount for transaction in by_month[key]), Decimal("0.00"))
            for key in month_keys
        ]
        median_amount = _median(monthly_amounts)
        allowed_spread = max(
            median_amount * RECURRENCE_AMOUNT_TOLERANCE,
            RECURRENCE_MIN_AMOUNT_TOLERANCE,
        )
        if max(monthly_amounts) - min(monthly_amounts) > allowed_spread:
            continue
        evidence = tuple(
            transaction.transaction_id
            for key in month_keys
            for transaction in sorted(
                by_month[key], key=lambda item: (item.transaction_date, item.source_row_number)
            )
        )
        ids = set(evidence)
        if flow_type == "income":
            recurring_income_ids.update(ids)
        else:
            recurring_obligation_ids.update(ids)
        average = sum(monthly_amounts, Decimal("0.00")) / Decimal(len(monthly_amounts))
        flows.append(
            RecurringFlow(
                flow_type=flow_type,
                category=category,
                counterparty=counterparty,
                estimated_monthly_amount=average.quantize(CENT, rounding=ROUND_HALF_UP),
                observed_months=len(month_keys),
                evidence_transaction_ids=evidence,
                issue_ids=_issue_ids_for(ids, issues_by_transaction),
            )
        )
    return flows, recurring_income_ids, recurring_obligation_ids


def compute_cash_flow_analysis(
    *,
    transactions: list[CashFlowTransaction],
    issues: list[CashFlowIssue],
    currency: str,
    reconciliation_status: ReconciliationStatus,
    invalid_row_count: int,
    low_balance_threshold: Decimal | None = None,
) -> CashFlowAnalysis:
    """Calculate conservative indicators from persisted deterministic row classifications."""
    sorted_transactions = sorted(
        transactions, key=lambda item: (item.transaction_date, item.source_row_number)
    )
    all_dates = [transaction.transaction_date for transaction in sorted_transactions]
    coverage_start = min(all_dates) if all_dates else None
    coverage_end = max(all_dates) if all_dates else None

    issues_by_transaction: dict[UUID, list[UUID]] = defaultdict(list)
    statement_issue_ids: list[UUID] = []
    for issue in issues:
        if issue.transaction_id is None:
            statement_issue_ids.append(issue.issue_id)
        else:
            issues_by_transaction[issue.transaction_id].append(issue.issue_id)

    valid = [
        transaction
        for transaction in sorted_transactions
        if transaction.currency is None or transaction.currency.upper() == currency.upper()
    ]
    debits = [transaction for transaction in valid if transaction.direction == Direction.DEBIT]
    credits = [transaction for transaction in valid if transaction.direction == Direction.CREDIT]
    quality_caveat = (
        "Statement contains source-data issues; review linked issues before relying on indicators."
        if invalid_row_count or any(issue.code in {"BALANCE_MISMATCH", "CURRENCY_MISMATCH"} for issue in issues)
        else None
    )

    flows, recurring_income_ids, recurring_obligation_ids = _recurring_flows(
        valid, currency, issues_by_transaction
    )
    recurring_income_flows = [flow for flow in flows if flow.flow_type == "income"]
    recurring_obligation_flows = [flow for flow in flows if flow.flow_type == "obligation"]
    recurring_debt_flows = [
        flow for flow in recurring_obligation_flows if flow.category == "existing_debt_repayment_candidate"
    ]
    estimated_income = sum(
        (flow.estimated_monthly_amount for flow in recurring_income_flows), Decimal("0.00")
    )
    estimated_obligations = sum(
        (flow.estimated_monthly_amount for flow in recurring_obligation_flows), Decimal("0.00")
    )
    estimated_debt = sum(
        (flow.estimated_monthly_amount for flow in recurring_debt_flows), Decimal("0.00")
    )

    def metric(
        metric_id: str,
        value: str | None,
        unit: str,
        formula: str,
        evidence_ids: tuple[UUID, ...],
        *,
        unavailable_reason: str | None = None,
        caveats: tuple[str, ...] = (),
        excluded: int | None = None,
        usable_count: int | None = None,
        status: MetricStatus | None = None,
    ) -> MetricResult:
        issue_ids = tuple(
            [*_issue_ids_for(set(evidence_ids), issues_by_transaction), *statement_issue_ids]
        )
        full_caveats = tuple([
            *caveats,
            "Narration rules have limited coverage; absent candidate matches do not establish absence of income, obligations, or behavior.",
            *([quality_caveat] if quality_caveat else []),
        ])
        return MetricResult(
            metric_id=metric_id,
            status=status or (MetricStatus.AVAILABLE if value is not None else MetricStatus.UNAVAILABLE),
            value=value,
            unit=unit,
            formula=formula,
            unavailable_reason=unavailable_reason,
            coverage_start=coverage_start,
            coverage_end=coverage_end,
            usable_row_count=len(evidence_ids) if usable_count is None else usable_count,
            excluded_row_count=(invalid_row_count + len(sorted_transactions) - len(evidence_ids)) if excluded is None else excluded,
            evidence_transaction_ids=evidence_ids,
            issue_ids=issue_ids,
            caveats=full_caveats,
        )

    recurring_income_evidence = tuple(sorted(recurring_income_ids, key=str))
    recurring_obligation_evidence = tuple(sorted(recurring_obligation_ids, key=str))
    recurring_debt_evidence = tuple(
        transaction_id
        for flow in recurring_debt_flows
        for transaction_id in flow.evidence_transaction_ids
    )
    metrics: list[MetricResult] = []
    metrics.append(
        metric(
            "recurring_monthly_income",
            _money(estimated_income) if recurring_income_flows else None,
            "INR/month",
            "Sum of average monthly amounts for same-counterparty earned-income candidates in at least 3 consecutive months with <=20% spread.",
            recurring_income_evidence,
            unavailable_reason=(
                None if recurring_income_flows else "No stable same-counterparty earned-income candidate across 3 consecutive months."
            ),
            caveats=("Candidate labels and recurrence are deterministic clues, not verified income.",),
        )
    )

    irregular_income = [
        transaction
        for transaction in credits
        if transaction.category == "earned_income_candidate"
        and transaction.amount > 0
        and transaction.transaction_id not in recurring_income_ids
    ]
    irregular_amount = sum((transaction.amount for transaction in irregular_income), Decimal("0.00"))
    irregular_ids = tuple(transaction.transaction_id for transaction in irregular_income)
    metrics.append(
        metric(
            "irregular_earned_income_total",
            _money(irregular_amount) if irregular_income else None,
            "INR/observed period",
            "Sum of earned-income candidate credits not included in a recurring flow.",
            irregular_ids,
            unavailable_reason=(None if irregular_income else "No irregular earned-income candidate credits were observed."),
            caveats=("Narration-based candidate total; purpose and earned-income status are unverified.",),
        )
    )

    metrics.append(
        metric(
            "recurring_mandatory_obligations",
            _money(estimated_obligations) if recurring_obligation_flows else None,
            "INR/month",
            "Sum of average monthly debt, rent, and utility candidate flows meeting the recurrence rule.",
            recurring_obligation_evidence,
            unavailable_reason=(None if recurring_obligation_flows else "No stable same-counterparty obligation candidate across 3 consecutive months."),
            caveats=("Candidate obligations and recurrence require analyst review.",),
        )
    )

    foir_value = (
        _money(estimated_debt / estimated_income * Decimal("100"))
        if recurring_income_flows and estimated_income > 0
        else None
    )
    metrics.append(
        metric(
            "foir_percent",
            foir_value,
            "percent",
            "Estimated recurring debt repayment per month / estimated recurring earned income per month * 100.",
            tuple(dict.fromkeys([*recurring_debt_evidence, *recurring_income_evidence])),
            unavailable_reason=(None if foir_value is not None else "Recurring earned-income estimate is unavailable or zero."),
            caveats=("FOIR includes recurring debt candidate flows only; rent and utilities are excluded from the numerator.",),
        )
    )

    surplus_value = (
        _money(estimated_income - estimated_obligations) if recurring_income_flows else None
    )
    metrics.append(
        metric(
            "estimated_monthly_surplus",
            surplus_value,
            "INR/month",
            "Estimated recurring earned income - recurring debt, rent, and utility candidate outflows.",
            tuple(dict.fromkeys([*recurring_income_evidence, *recurring_obligation_evidence])),
            unavailable_reason=(None if surplus_value is not None else "Recurring earned-income estimate is unavailable."),
            caveats=("This estimate excludes irregular income and unclassified/one-off essential costs.",),
        )
    )

    debit_total = sum((transaction.amount for transaction in debits), Decimal("0.00"))
    cash_rows = [
        transaction
        for transaction in debits
        if transaction.payment_rail == "atm" or transaction.category == "atm_cash_withdrawal"
    ]
    cash_total = sum((transaction.amount for transaction in cash_rows), Decimal("0.00"))
    cash_ratio = _money(cash_total / debit_total * Decimal("100")) if debit_total > 0 else None
    metrics.append(
        metric(
            "cash_withdrawal_ratio_percent",
            cash_ratio,
            "percent",
            "ATM/cash withdrawal debits / all usable INR debit amounts * 100 over the observed period.",
            tuple(transaction.transaction_id for transaction in debits),
            unavailable_reason=(None if cash_ratio is not None else "No usable debit amount is available for the denominator."),
            caveats=("ATM/cash amounts are included in all debits; cash use is unknown.",),
            excluded=invalid_row_count + len(sorted_transactions) - len(valid),
        )
    )

    day_count = (
        (max(transaction.transaction_date for transaction in debits) - min(transaction.transaction_date for transaction in debits)).days + 1
        if debits
        else 0
    )
    burn_value = _money(debit_total / Decimal(day_count)) if day_count else None
    metrics.append(
        metric(
            "average_daily_debit_burn",
            burn_value,
            "INR/day",
            "All usable INR debit amounts / inclusive calendar days between first and last usable debit.",
            tuple(transaction.transaction_id for transaction in debits),
            unavailable_reason=(None if burn_value is not None else "No usable debit rows establish an observation period."),
            caveats=("Transfers are not excluded from debit amounts.",),
        )
    )

    return_transactions = [
        transaction for transaction in valid if transaction.category == "cheque_nach_return"
    ]
    cutoff = date.fromordinal(max(1, coverage_end.toordinal() - 89)) if coverage_end else None
    recent_returns = [
        transaction
        for transaction in return_transactions
        if cutoff is not None and transaction.transaction_date >= cutoff
    ]
    for metric_id, items, formula in (
        ("return_count_last_90_days", recent_returns, "Count of cheque/NACH return candidate rows in the last 90 days through the latest observed transaction date."),
        ("return_count_full_observed_period", return_transactions, "Count of cheque/NACH return candidate rows over the full observed period."),
    ):
        ids = tuple(transaction.transaction_id for transaction in items)
        metrics.append(
            metric(
                metric_id,
                str(len(items)) if valid else None,
                "count",
                formula,
                ids,
                unavailable_reason=(None if valid else "No usable transaction rows are available."),
                caveats=("Narration category is a review signal and does not establish return cause or borrower behavior.",),
                usable_count=len(valid),
                excluded=invalid_row_count + len(sorted_transactions) - len(valid),
            )
        )

    betting_rows = [
        transaction
        for transaction in debits
        if transaction.category == "betting_gambling_candidate"
    ]
    betting_total = sum((transaction.amount for transaction in betting_rows), Decimal("0.00"))
    betting_ids = tuple(transaction.transaction_id for transaction in betting_rows)
    metrics.append(
        metric(
            "betting_gambling_candidate_debits",
            _money(betting_total) if betting_rows else ("0.00" if valid else None),
            "INR/observed period",
            "Sum of debit rows with a deterministic betting/gambling candidate label.",
            betting_ids,
            unavailable_reason=(None if valid else "No usable transaction rows are available."),
            caveats=("Narration matches are review indicators, not proof of behavior or standalone decision factors.",),
            usable_count=len(debits),
        )
    )

    clean_balances = (
        reconciliation_status == ReconciliationStatus.RECONCILED
        and invalid_row_count == 0
        and len(valid) == len(sorted_transactions)
        and not any(issue.code == "OUT_OF_ORDER_ROW" for issue in issues)
        and valid
        and (coverage_end - coverage_start).days <= 3660
        and all(transaction.balance is not None for transaction in valid)
        and all(transaction.direction != Direction.UNKNOWN for transaction in valid)
    )
    eod: dict[date, CashFlowTransaction] = {}
    if clean_balances:
        for transaction in valid:
            eod[transaction.transaction_date] = transaction
        # Carry the last reported balance through non-transaction dates within
        # the observed period; do not extrapolate outside that period.
        current_date = coverage_start
        previous = None
        while current_date is not None and current_date <= coverage_end:
            previous = eod.get(current_date, previous)
            if previous is not None:
                eod[current_date] = previous
            if current_date == coverage_end:
                break
            current_date += timedelta(days=1)
    balance_values = [transaction.balance for _, transaction in sorted(eod.items())]
    balance_evidence = tuple(dict.fromkeys(transaction.transaction_id for _, transaction in sorted(eod.items())))
    avg_eod = (
        _money(sum((value for value in balance_values if value is not None), Decimal("0.00")) / Decimal(len(balance_values)))
        if balance_values
        else None
    )
    for metric_id, value, formula in (
        ("end_of_day_balance_min", _money(min(balance_values)) if balance_values else None, "Minimum reported end-of-day balance across reconciled statement dates."),
        ("end_of_day_balance_average", avg_eod, "Average reported end-of-day balance across reconciled statement dates."),
        ("end_of_day_balance_max", _money(max(balance_values)) if balance_values else None, "Maximum reported end-of-day balance across reconciled statement dates."),
    ):
        metrics.append(
            metric(
                metric_id,
                value,
                "INR",
                formula,
                balance_evidence,
                unavailable_reason=(None if value is not None else "Complete transaction balances and a reconciled statement are required."),
                caveats=("Daily points use the last source-order balance, carried through dates without transactions inside the observed period.",),
            )
        )
    metrics.append(
        metric(
            "low_balance_days",
            str(sum(1 for value in balance_values if value < low_balance_threshold)) if balance_values and low_balance_threshold is not None else None,
            "days",
            "Count of end-of-day balances below a configured threshold.",
            balance_evidence,
            unavailable_reason=(None if balance_values and low_balance_threshold is not None else "Configure LOW_BALANCE_THRESHOLD and provide a complete reconciled ledger."),
            caveats=(f"Threshold INR {_money(low_balance_threshold)}; strict less-than comparison." if low_balance_threshold is not None else "No policy threshold is assumed.",),
        )
    )

    longest = current_run = 0
    if balance_values and low_balance_threshold is not None:
        for balance in balance_values:
            current_run = current_run + 1 if balance < low_balance_threshold else 0
            longest = max(longest, current_run)
    metrics.append(metric("longest_low_balance_run", str(longest) if balance_values and low_balance_threshold is not None else None,
        "days", "Longest consecutive calendar-day run below the configured low-balance threshold.", balance_evidence,
        unavailable_reason=None if balance_values and low_balance_threshold is not None else "Configure LOW_BALANCE_THRESHOLD and provide complete reconciled balances."))

    for identifier, amount, evidence in (
        ("recurring_debt_monthly", estimated_debt, recurring_debt_evidence),
        ("cash_withdrawals_total", cash_total, tuple(t.transaction_id for t in cash_rows)),
        ("usable_debits_total", debit_total, tuple(t.transaction_id for t in debits)),
    ):
        metrics.append(metric(identifier, _money(amount) if valid else None, "INR", "Sum of eligible candidate amounts; monthly average for recurring debt.", evidence,
            unavailable_reason=None if valid else "No usable rows."))
    for month in sorted({_month_key(t.transaction_date) for t in debits}):
        candidates = [t for t in betting_rows if _month_key(t.transaction_date) == month]
        metrics.append(metric(f"betting_gambling_candidate_debits_{month}",
            _money(sum((t.amount for t in candidates), Decimal("0"))), "INR/month",
            f"Sum of candidate betting/gambling debits in {month}; review signal only.",
            tuple(t.transaction_id for t in candidates),
            caveats=("Compare monthly candidate totals in the evidence; no universal spike threshold is assumed.",)))

    month_map: dict[str, list[CashFlowTransaction]] = defaultdict(list)
    for transaction in credits:
        if transaction.category == "earned_income_candidate":
            month_map[_month_key(transaction.transaction_date)].append(transaction)
    monthly_income: list[MonthlyIncome] = []
    for month in sorted(month_map):
        recurring = [transaction for transaction in month_map[month] if transaction.transaction_id in recurring_income_ids]
        irregular = [transaction for transaction in month_map[month] if transaction.transaction_id not in recurring_income_ids]
        monthly_income.append(
            MonthlyIncome(
                month=month,
                recurring_income=sum((transaction.amount for transaction in recurring), Decimal("0.00")),
                irregular_income=sum((transaction.amount for transaction in irregular), Decimal("0.00")),
                recurring_evidence_ids=tuple(transaction.transaction_id for transaction in recurring),
                irregular_evidence_ids=tuple(transaction.transaction_id for transaction in irregular),
                issue_ids=_issue_ids_for(
                    {transaction.transaction_id for transaction in [*recurring, *irregular]},
                    issues_by_transaction,
                ),
            )
        )

    income_values = [item.recurring_income for item in monthly_income]
    cv_value = None
    if len(income_values) >= 3 and all(value > 0 for value in income_values):
        mean = sum(income_values, Decimal("0")) / Decimal(len(income_values))
        variance = sum(((value - mean) ** 2 for value in income_values), Decimal("0")) / Decimal(len(income_values))
        cv_value = _money(variance.sqrt() / mean * Decimal("100"))
    metrics.append(metric(
        "recurring_income_variability_percent", cv_value, "percent",
        "Population standard deviation of observed recurring-income monthly totals / mean * 100; minimum 3 months.",
        recurring_income_evidence,
        unavailable_reason=None if cv_value is not None else "At least 3 positive monthly recurring-income totals are required.",
        caveats=("Variability applies to inferred recurring-income candidates within observed months only.",),
    ))
    metrics.append(metric(
        "short_term_loan_app_outflows", None, "INR/observed period",
        "Sum of verified short-term loan-app candidate outflows.", (),
        unavailable_reason="No validated short-term loan-app alias catalogue is configured.",
        caveats=("A generic lender or EMI clue cannot establish a short-term loan-app payment.",),
    ))

    return CashFlowAnalysis(
        metric_version=CASH_FLOW_METRIC_VERSION,
        coverage_start=coverage_start,
        coverage_end=coverage_end,
        metrics=tuple(metrics),
        recurring_flows=tuple(flows),
        income_by_month=tuple(monthly_income),
    )
