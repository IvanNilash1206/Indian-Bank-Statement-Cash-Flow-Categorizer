"""Transaction response contracts with money serialized strictly as decimal strings."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from app.contracts.common import RawCellResponse
from app.domain.enums import Direction


class TransactionItemResponse(BaseModel):
    """Canonical transaction record with provenance and linked issue IDs."""

    transaction_id: UUID
    statement_id: UUID
    source_row_number: int
    raw_cells: list[RawCellResponse]
    transaction_date: date
    value_date: date | None = None
    amount: str = Field(
        description="Non-negative exact decimal string with 2 fractional digits (INR).",
        pattern=r"^\d+\.\d{2}$",
    )
    direction: Direction
    balance: str | None = Field(
        default=None,
        description="Optional signed exact decimal string with 2 fractional digits (INR).",
        pattern=r"^-?\d+\.\d{2}$",
    )
    currency: str | None = None
    raw_narration: str | None = None
    normalized_narration: str | None = None
    payment_rail: str | None = None
    counterparty: str | None = None
    category: str | None = None
    classification_method: str | None = None
    confidence: str | None = None
    classification_reason: str | None = None
    classification_caveat: str | None = None
    classification_rule_version: str | None = None
    transform_version: str
    issue_ids: list[UUID]


class TransactionListResponse(BaseModel):
    """Paginated transaction list."""

    statement_id: UUID
    total: int
    limit: int
    offset: int
    items: list[TransactionItemResponse]
