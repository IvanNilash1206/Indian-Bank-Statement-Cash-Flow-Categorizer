"""Deterministic statement-level checks: ordering, duplicate flags, and balance reconciliation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4
from app.domain.errors import remaining_deadline_seconds

from app.config.mappings import CsvMappingProfile
from app.domain.enums import (
    Direction,
    IssueSeverity,
    IssueStage,
    ReconciliationStatus,
)
from app.domain.models import IssueDraft, NormalizedRow


@dataclass(frozen=True)
class ValidationOutcome:
    """Statement-level issues and derived reconciliation status."""

    issues: tuple[IssueDraft, ...]
    reconciliation_status: ReconciliationStatus


def _format_decimal(value: Decimal) -> str:
    return f"{value:.2f}"


def validate_statement_rows(
    *,
    statement_id: UUID,
    rows: tuple[NormalizedRow, ...],
    mapping: CsvMappingProfile,
    deadline_monotonic: float | None = None,
) -> ValidationOutcome:
    """Run ordering, duplicate-looking row, and running-balance reconciliation checks."""
    issues: list[IssueDraft] = []

    # 1. Ordering check (physical source order vs expected chronological order)
    if mapping.row_ordering == "chronological":
        prev_date: date | None = None
        prev_row_number: int | None = None
        for row in rows:
            if deadline_monotonic is not None:
                remaining_deadline_seconds(deadline_monotonic)
            txn = row.transaction
            if txn is None:
                continue
            if prev_date is not None and txn.transaction_date < prev_date:
                issues.append(
                    IssueDraft(
                        issue_id=uuid4(),
                        statement_id=statement_id,
                        source_row_number=txn.source_row_number,
                        transaction_id=txn.transaction_id,
                        stage=IssueStage.VALIDATION,
                        severity=IssueSeverity.WARNING,
                        code="OUT_OF_ORDER_ROW",
                        field="transaction_date",
                        message="Transaction date precedes the previous row in physical CSV order; source order preserved.",
                        rule_version=mapping.rule_version,
                        expected={
                            "ordering": "chronological",
                            "min_date": prev_date.isoformat(),
                            "previous_source_row_number": prev_row_number,
                        },
                        observed={"transaction_date": txn.transaction_date.isoformat()},
                    )
                )
            prev_date = txn.transaction_date
            prev_row_number = txn.source_row_number

    # 2. Duplicate-looking row detection (never removes rows)
    seen_signatures: dict[tuple[object, ...], int] = {}
    for row in rows:
        if deadline_monotonic is not None:
            remaining_deadline_seconds(deadline_monotonic)
        txn = row.transaction
        if txn is None:
            continue
        signature = (
            txn.transaction_date,
            txn.amount,
            txn.direction,
            txn.raw_narration or "",
            txn.balance,
        )
        first_row = seen_signatures.get(signature)
        if first_row is not None:
            issues.append(
                IssueDraft(
                    issue_id=uuid4(),
                    statement_id=statement_id,
                    source_row_number=txn.source_row_number,
                    transaction_id=txn.transaction_id,
                    stage=IssueStage.VALIDATION,
                    severity=IssueSeverity.WARNING,
                    code="DUPLICATE_LOOKING_ROW",
                    field=None,
                    message="Row matches an earlier row on date, amount, direction, narration, and balance; retained for review.",
                    rule_version=mapping.rule_version,
                    expected={"unique_review": True},
                    observed={
                        "matches_source_row_number": first_row,
                        "transaction_date": txn.transaction_date.isoformat(),
                        "amount": _format_decimal(txn.amount),
                        "direction": txn.direction.value,
                    },
                )
            )
        else:
            seen_signatures[signature] = txn.source_row_number

    # 3. Running-balance reconciliation (only when declared by mapping)
    recon = mapping.balance_reconciliation
    if not recon.enabled or recon.convention != "post_transaction_chronological":
        return ValidationOutcome(
            issues=tuple(issues),
            reconciliation_status=ReconciliationStatus.UNAVAILABLE,
        )

    prev_balance: Decimal | None = None
    prev_bal_row: int | None = None
    checked_pairs = 0
    mismatch_count = 0
    had_break = False

    for row in rows:
        if deadline_monotonic is not None:
            remaining_deadline_seconds(deadline_monotonic)
        txn = row.transaction
        if txn is None:
            # Invalid row breaks the adjacent running-balance chain.
            prev_balance = None
            prev_bal_row = None
            if len(rows) > 0:
                had_break = True
            continue

        if txn.balance is None or txn.direction == Direction.UNKNOWN or txn.has_currency_mismatch:
            prev_balance = None
            prev_bal_row = None
            had_break = True
            continue

        if prev_balance is not None:
            signed_effect = txn.amount if txn.direction == Direction.CREDIT else -txn.amount
            expected_balance = prev_balance + signed_effect
            delta = txn.balance - expected_balance
            checked_pairs += 1

            if abs(delta) > recon.tolerance:
                mismatch_count += 1
                issues.append(
                    IssueDraft(
                        issue_id=uuid4(),
                        statement_id=statement_id,
                        source_row_number=txn.source_row_number,
                        transaction_id=txn.transaction_id,
                        stage=IssueStage.RECONCILIATION,
                        severity=IssueSeverity.ERROR,
                        code="BALANCE_MISMATCH",
                        field="balance",
                        message="Reported running balance does not match expected post-transaction balance.",
                        rule_version=mapping.rule_version,
                        expected={
                            "convention": recon.convention,
                            "previous_source_row_number": prev_bal_row,
                            "previous_balance": _format_decimal(prev_balance),
                            "signed_effect": _format_decimal(signed_effect),
                            "expected_balance": _format_decimal(expected_balance),
                            "tolerance": _format_decimal(recon.tolerance),
                            "rule_version": mapping.rule_version,
                        },
                        observed={
                            "reported_balance": _format_decimal(txn.balance),
                            "delta": _format_decimal(delta),
                        },
                    )
                )

        prev_balance = txn.balance
        prev_bal_row = txn.source_row_number

    if mismatch_count > 0:
        reconciliation_status = ReconciliationStatus.MISMATCH_DETECTED
    elif checked_pairs >= 1 and not had_break:
        reconciliation_status = ReconciliationStatus.RECONCILED
    else:
        reconciliation_status = ReconciliationStatus.UNAVAILABLE

    return ValidationOutcome(
        issues=tuple(issues),
        reconciliation_status=reconciliation_status,
    )
