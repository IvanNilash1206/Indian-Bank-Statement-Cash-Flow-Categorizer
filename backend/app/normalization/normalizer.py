"""Deterministic normalization from parsed CSV source rows to canonical transactions."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4

from app.config.mappings import CsvMappingProfile
from app.domain.enums import Direction, IssueSeverity, IssueStage, RowStatus
from app.domain.models import (
    IssueDraft,
    NormalizedRow,
    ParsedSourceRow,
    TransactionDraft,
)

_UNSIGNED_DECIMAL_RE = re.compile(r"^\d+(?:\.\d+)?$")
_SIGNED_DECIMAL_RE = re.compile(r"^-?\d+(?:\.\d+)?$")
_ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")
_QUANTIZER = Decimal("0.01")
_MAX_NUMERIC_18_2 = Decimal("9999999999999999.99")


def _parse_strict_decimal(
    raw_value: str,
    *,
    allow_negative: bool,
    max_scale: int,
) -> tuple[Decimal | None, dict[str, object] | None]:
    """Parse a decimal string without binary float or silent rounding."""
    text = raw_value.strip()
    pattern = _SIGNED_DECIMAL_RE if allow_negative else _UNSIGNED_DECIMAL_RE
    if not pattern.match(text):
        return None, {"reason": "invalid_decimal_format"}

    if "." in text:
        frac_len = len(text.split(".", 1)[1])
        if frac_len > max_scale:
            return None, {
                "reason": "excess_precision",
                "decimal_places": frac_len,
                "max_decimal_places": max_scale,
            }

    try:
        value = Decimal(text)
    except InvalidOperation:
        return None, {"reason": "invalid_decimal_format"}

    if not value.is_finite():
        return None, {"reason": "non_finite_decimal"}

    if not allow_negative and value < Decimal("0"):
        return None, {"reason": "negative_amount_not_allowed"}

    if abs(value) > _MAX_NUMERIC_18_2:
        return None, {"reason": "numeric_overflow"}

    return value.quantize(_QUANTIZER), None


def _parse_strict_date(raw_value: str, date_format: str):
    """Parse a date strictly using the mapping's explicit format."""
    text = raw_value.strip()
    try:
        parsed = datetime.strptime(text, date_format).date()
    except ValueError:
        return None
    if parsed.strftime(date_format) != text:
        return None
    return parsed


def _make_issue(
    *,
    statement_id: UUID,
    source_row_number: int,
    transaction_id: UUID | None,
    stage: IssueStage,
    severity: IssueSeverity,
    code: str,
    field: str | None,
    message: str,
    rule_version: str,
    expected: dict[str, object] | None = None,
    observed: dict[str, object] | None = None,
) -> IssueDraft:
    return IssueDraft(
        issue_id=uuid4(),
        statement_id=statement_id,
        source_row_number=source_row_number,
        transaction_id=transaction_id,
        stage=stage,
        severity=severity,
        code=code,
        field=field,
        message=message,
        rule_version=rule_version,
        expected=expected,
        observed=observed,
    )


def normalize_row(
    *,
    statement_id: UUID,
    source_row: ParsedSourceRow,
    header_count: int,
    mapping: CsvMappingProfile,
) -> NormalizedRow:
    """Normalize a single source row while preserving raw values and emitting issues."""
    row_number = source_row.row_number
    fields = source_row.fields_by_semantic
    issues: list[IssueDraft] = []
    fatal_error = False

    if len(source_row.raw_cells) != header_count:
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.PARSING,
                severity=IssueSeverity.WARNING,
                code="MALFORMED_ROW",
                field=None,
                message="Row column count does not match CSV header count.",
                rule_version=mapping.rule_version,
                expected={"column_count": header_count},
                observed={"column_count": len(source_row.raw_cells)},
            )
        )

    # Transaction date (required)
    raw_txn_date = fields.get("transaction_date")
    txn_date = None
    if raw_txn_date is None or raw_txn_date.strip() == "":
        fatal_error = True
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.NORMALIZATION,
                severity=IssueSeverity.ERROR,
                code="MISSING_REQUIRED_FIELD",
                field="transaction_date",
                message="Required transaction_date value is missing.",
                rule_version=mapping.rule_version,
                expected={"required": True, "format": mapping.date_format_label},
                observed={"present": False},
            )
        )
    else:
        txn_date = _parse_strict_date(raw_txn_date, mapping.date_format)
        if txn_date is None:
            fatal_error = True
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.NORMALIZATION,
                    severity=IssueSeverity.ERROR,
                    code="INVALID_DATE",
                    field="transaction_date",
                    message=f"transaction_date does not match required format {mapping.date_format_label}.",
                    rule_version=mapping.rule_version,
                    expected={"format": mapping.date_format_label},
                    observed={"reason": "invalid_date_format"},
                )
            )

    # Value date (optional)
    raw_value_date = fields.get("value_date")
    value_date = None
    if raw_value_date is not None and raw_value_date.strip() != "":
        value_date = _parse_strict_date(raw_value_date, mapping.date_format)
        if value_date is None:
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.NORMALIZATION,
                    severity=IssueSeverity.WARNING,
                    code="INVALID_DATE",
                    field="value_date",
                    message=f"value_date does not match required format {mapping.date_format_label}.",
                    rule_version=mapping.rule_version,
                    expected={"format": mapping.date_format_label},
                    observed={"reason": "invalid_date_format"},
                )
            )

    # Amount (required, non-negative, exact 2-decimal precision, never rounded)
    raw_amount = fields.get("amount")
    amount: Decimal | None = None
    if raw_amount is None or raw_amount.strip() == "":
        fatal_error = True
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.NORMALIZATION,
                severity=IssueSeverity.ERROR,
                code="MISSING_REQUIRED_FIELD",
                field="amount",
                message="Required amount value is missing.",
                rule_version=mapping.rule_version,
                expected={"required": True, "decimal_places": mapping.decimal_scale},
                observed={"present": False},
            )
        )
    else:
        amount, err = _parse_strict_decimal(
            raw_amount,
            allow_negative=False,
            max_scale=mapping.decimal_scale,
        )
        if err is not None:
            fatal_error = True
            reason = str(err.get("reason"))
            msg = (
                f"amount exceeds maximum allowed decimal precision ({mapping.decimal_scale} places) and was not rounded."
                if reason == "excess_precision"
                else "amount is not a valid non-negative decimal value."
            )
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.NORMALIZATION,
                    severity=IssueSeverity.ERROR,
                    code="INVALID_AMOUNT",
                    field="amount",
                    message=msg,
                    rule_version=mapping.rule_version,
                    expected={
                        "sign": "non_negative",
                        "max_decimal_places": mapping.decimal_scale,
                    },
                    observed=err,
                )
            )
        elif amount == Decimal("0.00"):
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.VALIDATION,
                    severity=IssueSeverity.INFO,
                    code="ZERO_AMOUNT",
                    field="amount",
                    message="Transaction amount is zero; retained for completeness.",
                    rule_version=mapping.rule_version,
                    expected={"amount": "> 0.00"},
                    observed={"amount": "0.00"},
                )
            )

    # Direction (required; unrecognized non-empty token -> Direction.UNKNOWN with issue)
    raw_direction = fields.get("direction")
    direction = Direction.UNKNOWN
    if raw_direction is None or raw_direction.strip() == "":
        fatal_error = True
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.NORMALIZATION,
                severity=IssueSeverity.ERROR,
                code="MISSING_REQUIRED_FIELD",
                field="direction",
                message="Required direction value is missing.",
                rule_version=mapping.rule_version,
                expected={"allowed_tokens": sorted(mapping.direction_tokens.keys())},
                observed={"present": False},
            )
        )
    else:
        token = raw_direction.strip().upper()
        mapped_dir = mapping.direction_tokens.get(token)
        if mapped_dir is None:
            direction = Direction.UNKNOWN
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.NORMALIZATION,
                    severity=IssueSeverity.ERROR,
                    code="AMBIGUOUS_DIRECTION",
                    field="direction",
                    message="Unrecognized direction value; stored as unknown and excluded from cash totals.",
                    rule_version=mapping.rule_version,
                    expected={"allowed_tokens": sorted(mapping.direction_tokens.keys())},
                    observed={"reason": "unrecognized_token"},
                )
            )
        else:
            direction = Direction(mapped_dir)

    # Balance (optional; allows negative overdraft balance; exact 2-decimal precision)
    raw_balance = fields.get("balance")
    balance: Decimal | None = None
    raw_balance_present = raw_balance is not None and raw_balance.strip() != ""
    if not raw_balance_present:
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.VALIDATION,
                severity=IssueSeverity.WARNING,
                code="MISSING_BALANCE",
                field="balance",
                message="Running balance is missing for this row.",
                rule_version=mapping.rule_version,
                expected={"present": True},
                observed={"present": False},
            )
        )
    else:
        assert raw_balance is not None
        balance, bal_err = _parse_strict_decimal(
            raw_balance,
            allow_negative=True,
            max_scale=mapping.decimal_scale,
        )
        if bal_err is not None:
            reason = str(bal_err.get("reason"))
            msg = (
                f"balance exceeds maximum allowed decimal precision ({mapping.decimal_scale} places) and was not rounded."
                if reason == "excess_precision"
                else "balance is not a valid decimal value."
            )
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.NORMALIZATION,
                    severity=IssueSeverity.ERROR,
                    code="INVALID_AMOUNT",
                    field="balance",
                    message=msg,
                    rule_version=mapping.rule_version,
                    expected={"max_decimal_places": mapping.decimal_scale},
                    observed=bal_err,
                )
            )

    # Currency (optional column; defaults to mapping currency INR; mismatch excluded from metrics)
    raw_currency = fields.get("currency")
    currency: str | None = mapping.currency
    has_currency_mismatch = False
    if raw_currency is not None and raw_currency.strip() != "":
        norm_curr = raw_currency.strip().upper()
        if norm_curr != mapping.currency:
            has_currency_mismatch = True
            currency = norm_curr if _ISO_CURRENCY_RE.match(norm_curr) else None
            issues.append(
                _make_issue(
                    statement_id=statement_id,
                    source_row_number=row_number,
                    transaction_id=None,
                    stage=IssueStage.VALIDATION,
                    severity=IssueSeverity.ERROR,
                    code="CURRENCY_MISMATCH",
                    field="currency",
                    message=f"Row currency does not match supported currency {mapping.currency}; excluded from cash totals.",
                    rule_version=mapping.rule_version,
                    expected={"currency": mapping.currency},
                    observed={"currency": currency, "reason": "unsupported_currency"},
                )
            )

    # Narration (exact decoded text preserved; empty narration emits warning)
    raw_narration = fields.get("narration")
    if raw_narration is None or raw_narration.strip() == "":
        issues.append(
            _make_issue(
                statement_id=statement_id,
                source_row_number=row_number,
                transaction_id=None,
                stage=IssueStage.VALIDATION,
                severity=IssueSeverity.WARNING,
                code="MISSING_REQUIRED_FIELD",
                field="narration",
                message="Narration is empty for this row.",
                rule_version=mapping.rule_version,
                expected={"present": True},
                observed={"present": False},
            )
        )

    if fatal_error or txn_date is None or amount is None:
        return NormalizedRow(
            source_row=source_row,
            row_status=RowStatus.INVALID,
            transaction=None,
            issues=tuple(issues),
        )

    txn_id = uuid4()
    txn = TransactionDraft(
        transaction_id=txn_id,
        statement_id=statement_id,
        source_row_number=row_number,
        transaction_date=txn_date,
        value_date=value_date,
        amount=amount,
        direction=direction,
        balance=balance,
        currency=currency,
        raw_narration=raw_narration,
        transform_version=mapping.transform_version,
        has_currency_mismatch=has_currency_mismatch,
        raw_balance_present=raw_balance_present,
    )

    linked_issues = tuple(
        IssueDraft(
            issue_id=issue.issue_id,
            statement_id=issue.statement_id,
            source_row_number=issue.source_row_number,
            transaction_id=txn_id,
            stage=issue.stage,
            severity=issue.severity,
            code=issue.code,
            field=issue.field,
            message=issue.message,
            rule_version=issue.rule_version,
            expected=issue.expected,
            observed=issue.observed,
        )
        for issue in issues
    )

    return NormalizedRow(
        source_row=source_row,
        row_status=RowStatus.PARSED,
        transaction=txn,
        issues=linked_issues,
    )
