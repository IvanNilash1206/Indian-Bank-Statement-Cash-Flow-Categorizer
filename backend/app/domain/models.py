"""Pure dataclasses representing canonical ledger records and pipeline outputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.domain.enums import (
    Direction,
    IssueSeverity,
    IssueStage,
    ReconciliationStatus,
    RowStatus,
    StatementStatus,
)


@dataclass(frozen=True)
class RawCell:
    """One decoded CSV cell retaining exact column index, header, and value text."""

    column_index: int
    header: str
    value: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "column_index": self.column_index,
            "header": self.header,
            "value": self.value,
        }


@dataclass(frozen=True)
class ParsedSourceRow:
    """Physical CSV data row captured before normalization."""

    row_number: int
    raw_cells: tuple[RawCell, ...]
    fields_by_semantic: dict[str, str | None]


@dataclass(frozen=True)
class IssueDraft:
    """Validation/normalization/reconciliation issue produced prior to persistence."""

    issue_id: UUID
    statement_id: UUID
    source_row_number: int | None
    transaction_id: UUID | None
    stage: IssueStage
    severity: IssueSeverity
    code: str
    field: str | None
    message: str
    rule_version: str
    expected: dict[str, Any] | None = None
    observed: dict[str, Any] | None = None


@dataclass(frozen=True)
class NormalizedRow:
    """Result of normalizing a single source row."""

    source_row: ParsedSourceRow
    row_status: RowStatus
    transaction: TransactionDraft | None
    issues: tuple[IssueDraft, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TransactionDraft:
    """Canonical transaction record produced by deterministic normalization."""

    transaction_id: UUID
    statement_id: UUID
    source_row_number: int
    transaction_date: date
    value_date: date | None
    amount: Decimal
    direction: Direction
    balance: Decimal | None
    currency: str | None
    raw_narration: str | None
    transform_version: str
    has_currency_mismatch: bool = False
    raw_balance_present: bool = False
    normalized_narration: str | None = None
    payment_rail: str | None = None
    counterparty: str | None = None
    category: str | None = None
    classification_method: str | None = None
    confidence: str | None = None
    classification_reason: str | None = None
    classification_caveat: str | None = None
    classification_rule_version: str | None = None


@dataclass(frozen=True)
class StatementDraft:
    """Complete immutable statement import ready for atomic persistence."""

    statement_id: UUID
    source_filename: str | None
    input_format: str
    mapping_id: str
    mapping_version: str
    schema_version: str
    status: StatementStatus
    currency: str | None
    observed_start: date | None
    observed_end: date | None
    raw_row_count: int
    parsed_row_count: int
    invalid_row_count: int
    reconciliation_status: ReconciliationStatus
    source_rows: tuple[NormalizedRow, ...]
    transactions: tuple[TransactionDraft, ...]
    issues: tuple[IssueDraft, ...]
