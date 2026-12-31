"""Statement response contract."""

from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel

from app.domain.enums import ReconciliationStatus, StatementStatus
from app.contracts.common import RawCellResponse


class IssueCountsResponse(BaseModel):
    """Counts of validation issues grouped by severity."""

    total: int
    info: int
    warning: int
    error: int


class StatementResponse(BaseModel):
    """Statement summary returned by upload and detail endpoints."""

    statement_id: UUID
    source_filename: str | None = None
    input_format: str
    mapping_id: str
    mapping_version: str
    schema_version: str
    status: StatementStatus
    currency: str | None = None
    observed_start: date | None = None
    observed_end: date | None = None
    raw_row_count: int
    parsed_row_count: int
    invalid_row_count: int
    reconciliation_status: ReconciliationStatus
    issue_counts: IssueCountsResponse
    created_at: datetime


class StatementListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[StatementResponse]


class SourceRowResponse(BaseModel):
    row_number: int
    row_status: str
    raw_cells: list[RawCellResponse]
