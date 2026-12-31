"""Phase 3 explainable cash-flow analysis response contracts."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.enums import MetricStatus


class CashFlowMetricResponse(BaseModel):
    metric_id: str
    metric_version: str
    status: MetricStatus
    value: str | None = Field(default=None, description="Exact decimal or integer serialized as text.")
    unit: str
    formula: str
    unavailable_reason: str | None = None
    coverage_start: date | None = None
    coverage_end: date | None = None
    usable_row_count: int
    excluded_row_count: int
    evidence_transaction_ids: list[UUID]
    issue_ids: list[UUID]
    caveats: list[str]


class RecurringFlowResponse(BaseModel):
    flow_type: str
    category: str
    counterparty: str
    estimated_monthly_amount: str = Field(pattern=r"^\d+\.\d{2}$")
    observed_months: int
    evidence_transaction_ids: list[UUID]
    issue_ids: list[UUID]
    recurrence_rule: str


class MonthlyIncomeResponse(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    recurring_income: str = Field(pattern=r"^\d+\.\d{2}$")
    irregular_income: str = Field(pattern=r"^\d+\.\d{2}$")
    recurring_evidence_transaction_ids: list[UUID]
    irregular_evidence_transaction_ids: list[UUID]
    issue_ids: list[UUID]


class CashFlowAnalysisResponse(BaseModel):
    statement_id: UUID
    metric_version: str
    coverage_start: date | None = None
    coverage_end: date | None = None
    recurrence_rule: str
    metrics: list[CashFlowMetricResponse]
    recurring_flows: list[RecurringFlowResponse]
    income_by_month: list[MonthlyIncomeResponse]
