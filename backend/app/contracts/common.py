"""Shared API contract models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ProblemResponse(BaseModel):
    """Stable error response payload without raw statement content."""

    code: str
    message: str
    field: str | None = None
    source_row_number: int | None = None
    request_id: str


class HealthResponse(BaseModel):
    """Liveness response."""

    status: str = Field(examples=["ok"])


class ReadinessResponse(BaseModel):
    """Readiness response returned only after database connectivity succeeds."""

    status: str = Field(examples=["ready"])
    database: str = Field(examples=["ok"])


class RawCellResponse(BaseModel):
    """Exact decoded CSV cell preserving column index, header, and text."""

    column_index: int
    header: str
    value: str | None = None
