"""Phase 1 monthly summary response contracts."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums import MetricStatus, ReconciliationStatus


class MonthlySummaryItemResponse(BaseModel):
    """Deterministic ledger summary for one calendar month."""

    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    status: MetricStatus
    unavailable_reason: str | None = None
    total_credits: str | None = Field(
        default=None,
        description="Exact decimal string with 2 fractional digits (INR).",
        pattern=r"^\d+\.\d{2}$",
    )
    total_debits: str | None = Field(
        default=None,
        description="Exact decimal string with 2 fractional digits (INR).",
        pattern=r"^\d+\.\d{2}$",
    )
    net_cash_flow: str | None = Field(
        default=None,
        description="Exact signed decimal string with 2 fractional digits (INR).",
        pattern=r"^-?\d+\.\d{2}$",
    )
    chart_credit_percent: str = "0.00"
    chart_debit_percent: str = "0.00"
    formula: str
    metric_id: str
    metric_version: str
    currency: str
    coverage_start: date | None = None
    coverage_end: date | None = None
    usable_row_count: int
    excluded_row_count: int
    evidence_transaction_ids: list[UUID]
    excluded_transaction_ids: list[UUID]
    issue_ids: list[UUID]
    caveats: list[str]


class MonthlySummaryResponse(BaseModel):
    """Monthly cash-flow summary for an imported statement."""

    statement_id: UUID
    metric_version: str
    currency: str
    reconciliation_status: ReconciliationStatus
    transfer_treatment_caveat: str
    months: list[MonthlySummaryItemResponse]
    invalid_row_count: int
    statement_issue_ids: list[UUID]
