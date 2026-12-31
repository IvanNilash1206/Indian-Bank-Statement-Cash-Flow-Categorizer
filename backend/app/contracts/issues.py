"""Validation issue response contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.domain.enums import IssueSeverity, IssueStage


class ValidationIssueResponse(BaseModel):
    """Immutable validation, normalization, or reconciliation issue."""

    issue_id: UUID
    statement_id: UUID
    source_row_number: int | None = None
    transaction_id: UUID | None = None
    stage: IssueStage
    severity: IssueSeverity
    code: str
    field: str | None = None
    message: str
    expected: dict[str, Any] | None = None
    observed: dict[str, Any] | None = None
    rule_version: str
    created_at: datetime


class IssueListResponse(BaseModel):
    """Paginated validation issue list."""

    statement_id: UUID
    total: int
    limit: int
    offset: int
    items: list[ValidationIssueResponse]
