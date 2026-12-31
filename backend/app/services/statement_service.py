"""Orchestration service for statement ingestion, read queries, and monthly summaries."""

from __future__ import annotations

import os.path
import time
from dataclasses import replace
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.config.mappings import get_mapping_profile
from app.config.settings import Settings
from app.contracts.common import RawCellResponse
from app.contracts.cash_flow import (
    CashFlowAnalysisResponse,
    CashFlowMetricResponse,
    MonthlyIncomeResponse,
    RecurringFlowResponse,
)
from app.contracts.issues import IssueListResponse, ValidationIssueResponse
from app.contracts.statements import IssueCountsResponse, StatementResponse, StatementListResponse, SourceRowResponse
from app.contracts.summary import MonthlySummaryItemResponse, MonthlySummaryResponse
from app.contracts.transactions import TransactionItemResponse, TransactionListResponse
from app.domain.enums import (
    Direction,
    IssueSeverity,
    IssueStage,
    ReconciliationStatus,
    RowStatus,
    StatementStatus,
)
from app.domain.errors import (
    FileValidationError,
    StatementNotFoundError,
    remaining_deadline_seconds,
)
from app.domain.models import IssueDraft, NormalizedRow, StatementDraft, TransactionDraft
from app.ingestion.csv_reader import parse_csv_bytes
from app.interpretation.narration import apply_narration_rules
from app.metrics.monthly_summary import (
    PHASE_1_METRIC_VERSION,
    TRANSFER_CAVEAT,
    SummaryIssueInput,
    SummaryTransactionInput,
    compute_monthly_summaries,
    chart_percentages,
    derive_reconciliation_status,
)
from app.metrics.cash_flow_analysis import (
    CASH_FLOW_METRIC_VERSION,
    RECURRENCE_RULE,
    CashFlowIssue,
    CashFlowTransaction,
    compute_cash_flow_analysis,
)
from app.normalization.normalizer import normalize_row
from app.repositories.models import StatementRecord
from app.repositories.statement_repo import StatementRepository
from app.validation.validator import validate_statement_rows


def _fmt_money(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return f"{value:.2f}"


def _clean_currency(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None


def _sanitize_filename(filename: str | None) -> str | None:
    if not filename:
        return None
    base = os.path.basename(filename.strip())
    return base[:255] if base else None


class StatementService:
    """Coordinates deterministic pipeline stages and repository operations."""

    def __init__(self, session: Session, settings: Settings) -> None:
        self._repo = StatementRepository(session)
        self._settings = settings

    def ingest_csv_statement(
        self,
        *,
        content: bytes,
        source_filename: str | None,
        mapping_id: str,
        mapping_version: str,
        deadline_monotonic: float | None = None,
    ) -> StatementResponse:
        deadline = (
            deadline_monotonic
            if deadline_monotonic is not None
            else time.monotonic() + self._settings.ingestion_timeout_seconds
        )
        remaining_deadline_seconds(deadline)

        mapping = get_mapping_profile(mapping_id.strip(), mapping_version.strip())
        if mapping is None:
            raise FileValidationError(
                code="MAPPING_ERROR",
                message="Unsupported mapping_id or mapping_version.",
                field="mapping_id",
            )

        if mapping.currency.upper() != "INR":
            raise FileValidationError(
                code="CURRENCY_MISMATCH",
                message="V1 supports INR mapping declarations only.",
                field="currency",
            )

        parsed = parse_csv_bytes(
            content,
            mapping,
            max_data_rows=self._settings.max_data_rows,
            deadline_monotonic=deadline,
        )

        statement_id = uuid4()
        normalized_rows: list[NormalizedRow] = []
        transactions: list[TransactionDraft] = []
        all_issues: list[IssueDraft] = []

        header_count = len(parsed.headers)
        for src_row in parsed.rows:
            remaining_deadline_seconds(deadline)
            norm = normalize_row(
                statement_id=statement_id,
                source_row=src_row,
                header_count=header_count,
                mapping=mapping,
            )
            if norm.transaction is not None:
                norm = replace(norm, transaction=apply_narration_rules(norm.transaction))
            normalized_rows.append(norm)
            if norm.transaction is not None:
                transactions.append(norm.transaction)
            all_issues.extend(norm.issues)

        validation_outcome = validate_statement_rows(
            statement_id=statement_id,
            rows=tuple(normalized_rows),
            mapping=mapping,
            deadline_monotonic=deadline,
        )
        all_issues.extend(validation_outcome.issues)

        raw_row_count = len(normalized_rows)
        parsed_row_count = sum(1 for r in normalized_rows if r.row_status == RowStatus.PARSED)
        invalid_row_count = raw_row_count - parsed_row_count

        status = (
            StatementStatus.ACCEPTED_WITH_ISSUES
            if invalid_row_count > 0 or len(all_issues) > 0
            else StatementStatus.ACCEPTED
        )

        observed_dates = [txn.transaction_date for txn in transactions]
        observed_start = min(observed_dates) if observed_dates else None
        observed_end = max(observed_dates) if observed_dates else None

        draft = StatementDraft(
            statement_id=statement_id,
            source_filename=_sanitize_filename(source_filename),
            input_format="csv",
            mapping_id=mapping.mapping_id,
            mapping_version=mapping.mapping_version,
            schema_version=mapping.schema_version,
            status=status,
            currency=mapping.currency,
            observed_start=observed_start,
            observed_end=observed_end,
            raw_row_count=raw_row_count,
            parsed_row_count=parsed_row_count,
            invalid_row_count=invalid_row_count,
            reconciliation_status=validation_outcome.reconciliation_status,
            source_rows=tuple(normalized_rows),
            transactions=tuple(transactions),
            issues=tuple(all_issues),
        )

        remaining_deadline_seconds(deadline)
        record = self._repo.persist_statement(
            draft,
            deadline_monotonic=deadline,
        )

        issue_counts = {"info": 0, "warning": 0, "error": 0}
        for issue in all_issues:
            issue_counts[issue.severity.value] += 1

        return self._to_statement_response(
            record=record,
            issue_counts=issue_counts,
            reconciliation_status=validation_outcome.reconciliation_status,
        )

    def get_statement(self, statement_id: UUID) -> StatementResponse:
        record = self._require_statement(statement_id)
        issue_counts = self._repo.get_issue_counts_by_severity(statement_id)
        recon_status = self._resolve_reconciliation_status(record)
        return self._to_statement_response(
            record=record,
            issue_counts=issue_counts,
            reconciliation_status=recon_status,
        )

    def list_statements(self, limit: int, offset: int) -> StatementListResponse:
        total, records = self._repo.list_statements(limit, offset)
        issue_facts, transaction_facts = self._repo.list_summary_facts([r.statement_id for r in records])
        transaction_map = {sid:(count, breaks) for sid,count,breaks in transaction_facts}
        items = []
        for record in records:
            counts = {"info":0,"warning":0,"error":0}
            codes = set()
            for sid,severity,code,count in issue_facts:
                if sid == record.statement_id:
                    counts[severity] += count
                    codes.add(code)
            count, breaks = transaction_map.get(record.statement_id, (0,0))
            mapping = get_mapping_profile(record.mapping_id, record.mapping_version)
            reconciliation = derive_reconciliation_status(balance_reconciliation_enabled=bool(mapping and mapping.balance_reconciliation.enabled), transaction_count=count, invalid_row_count=record.invalid_row_count, has_balance_mismatch="BALANCE_MISMATCH" in codes, has_balance_break=bool(breaks or "CURRENCY_MISMATCH" in codes))
            items.append(self._to_statement_response(record=record, issue_counts=counts, reconciliation_status=reconciliation))
        return StatementListResponse(total=total, limit=limit, offset=offset, items=items)

    def get_source_row(self, statement_id: UUID, row_number: int) -> SourceRowResponse:
        self._require_statement(statement_id)
        row = self._repo.get_source_row(statement_id, row_number)
        if row is None:
            raise StatementNotFoundError(code="SOURCE_ROW_NOT_FOUND", message="Source row not found.")
        return SourceRowResponse(row_number=row.row_number, row_status=row.row_status, raw_cells=row.raw_cells)

    def list_transactions(
        self,
        statement_id: UUID,
        *,
        limit: int,
        offset: int,
        date_from: date | None = None,
        date_to: date | None = None,
        direction: Direction | None = None,
    ) -> TransactionListResponse:
        self._require_statement(statement_id)
        if date_from is not None and date_to is not None and date_from > date_to:
            raise FileValidationError(
                code="INVALID_FILTER",
                message="date_from must not be after date_to.",
                field="date_from",
            )

        total, rows = self._repo.list_transactions(
            statement_id,
            limit=limit,
            offset=offset,
            date_from=date_from,
            date_to=date_to,
            direction=direction.value if direction is not None else None,
        )

        items = [
            TransactionItemResponse(
                transaction_id=txn.transaction_id,
                statement_id=txn.statement_id,
                source_row_number=txn.source_row_number,
                raw_cells=[
                    RawCellResponse(
                        column_index=int(cell["column_index"]),  # type: ignore[arg-type]
                        header=str(cell["header"]),
                        value=(None if cell.get("value") is None else str(cell["value"])),
                    )
                    for cell in raw_cells
                ],
                transaction_date=txn.transaction_date,
                value_date=txn.value_date,
                amount=_fmt_money(txn.amount) or "0.00",
                direction=Direction(txn.direction),
                balance=_fmt_money(txn.balance),
                currency=_clean_currency(txn.currency),
                raw_narration=txn.raw_narration,
                normalized_narration=txn.normalized_narration,
                payment_rail=txn.payment_rail,
                counterparty=txn.counterparty,
                category=txn.category,
                classification_method=txn.classification_method,
                confidence=txn.confidence,
                classification_reason=txn.classification_reason,
                classification_caveat=txn.classification_caveat,
                classification_rule_version=txn.classification_rule_version,
                transform_version=txn.transform_version,
                issue_ids=issue_ids,
            )
            for txn, raw_cells, issue_ids in rows
        ]

        return TransactionListResponse(
            statement_id=statement_id,
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )

    def list_issues(
        self,
        statement_id: UUID,
        *,
        limit: int,
        offset: int,
        severity: IssueSeverity | None = None,
        code: str | None = None,
    ) -> IssueListResponse:
        self._require_statement(statement_id)
        total, records = self._repo.list_issues(
            statement_id,
            limit=limit,
            offset=offset,
            severity=severity.value if severity is not None else None,
            code=code.strip() if code else None,
        )

        items = [
            ValidationIssueResponse(
                issue_id=rec.issue_id,
                statement_id=rec.statement_id,
                source_row_number=rec.source_row_number,
                transaction_id=rec.transaction_id,
                stage=IssueStage(rec.stage),
                severity=IssueSeverity(rec.severity),
                code=rec.code,
                field=rec.field,
                message=rec.message,
                expected=rec.expected,
                observed=rec.observed,
                rule_version=rec.rule_version,
                created_at=rec.created_at,
            )
            for rec in records
        ]

        return IssueListResponse(
            statement_id=statement_id,
            total=total,
            limit=limit,
            offset=offset,
            items=items,
        )

    def get_monthly_summary(self, statement_id: UUID) -> MonthlySummaryResponse:
        record = self._require_statement(statement_id)
        currency = _clean_currency(record.currency) or "INR"
        recon_status = self._resolve_reconciliation_status(record)

        txn_records = self._repo.get_all_transactions_for_summary(statement_id)
        issue_records = self._repo.get_all_issues_for_summary(statement_id)

        txn_inputs = [
            SummaryTransactionInput(
                transaction_id=t.transaction_id,
                source_row_number=t.source_row_number,
                transaction_date=t.transaction_date,
                amount=t.amount,
                direction=Direction(t.direction),
                currency=_clean_currency(t.currency),
            )
            for t in txn_records
        ]
        issue_inputs = [
            SummaryIssueInput(
                issue_id=i.issue_id,
                transaction_id=i.transaction_id,
                code=i.code,
            )
            for i in issue_records
        ]

        months, statement_issue_ids = compute_monthly_summaries(
            transactions=txn_inputs,
            issues=issue_inputs,
            currency=currency,
            reconciliation_status=recon_status,
            invalid_row_count=record.invalid_row_count,
        )

        chart_values = chart_percentages(months)
        return MonthlySummaryResponse(
            statement_id=record.statement_id,
            metric_version=PHASE_1_METRIC_VERSION,
            currency=currency,
            reconciliation_status=recon_status,
            transfer_treatment_caveat=TRANSFER_CAVEAT,
            months=[
                MonthlySummaryItemResponse(
                    month=m.month,
                    chart_credit_percent=chart_values[m.month][0],
                    chart_debit_percent=chart_values[m.month][1],
                    status=m.status,
                    unavailable_reason=m.unavailable_reason,
                    total_credits=_fmt_money(m.total_credits),
                    total_debits=_fmt_money(m.total_debits),
                    net_cash_flow=_fmt_money(m.net_cash_flow),
                    formula=m.formula,
                    metric_id=m.metric_id,
                    metric_version=m.metric_version,
                    currency=m.currency,
                    coverage_start=m.coverage_start,
                    coverage_end=m.coverage_end,
                    usable_row_count=m.usable_row_count,
                    excluded_row_count=m.excluded_row_count,
                    evidence_transaction_ids=list(m.evidence_transaction_ids),
                    excluded_transaction_ids=list(m.excluded_transaction_ids),
                    issue_ids=list(m.issue_ids),
                    caveats=list(m.caveats),
                )
                for m in months
            ],
            invalid_row_count=record.invalid_row_count,
            statement_issue_ids=statement_issue_ids,
        )

    def get_cash_flow_analysis(self, statement_id: UUID) -> CashFlowAnalysisResponse:
        record = self._require_statement(statement_id)
        currency = _clean_currency(record.currency) or "INR"
        transactions = self._repo.get_all_transactions_for_summary(statement_id)
        issues = self._repo.get_all_issues_for_summary(statement_id)
        analysis = compute_cash_flow_analysis(
            low_balance_threshold=self._settings.low_balance_threshold,
            transactions=[
                CashFlowTransaction(
                    transaction_id=txn.transaction_id,
                    source_row_number=txn.source_row_number,
                    transaction_date=txn.transaction_date,
                    amount=txn.amount,
                    direction=Direction(txn.direction),
                    currency=_clean_currency(txn.currency),
                    payment_rail=txn.payment_rail,
                    category=txn.category,
                    counterparty=txn.counterparty,
                    balance=txn.balance,
                )
                for txn in transactions
            ],
            issues=[
                CashFlowIssue(
                    issue_id=issue.issue_id,
                    transaction_id=issue.transaction_id,
                    code=issue.code,
                )
                for issue in issues
            ],
            currency=currency,
            reconciliation_status=self._resolve_reconciliation_status(record),
            invalid_row_count=record.invalid_row_count,
        )
        return CashFlowAnalysisResponse(
            statement_id=record.statement_id,
            metric_version=CASH_FLOW_METRIC_VERSION,
            coverage_start=analysis.coverage_start,
            coverage_end=analysis.coverage_end,
            recurrence_rule=RECURRENCE_RULE,
            metrics=[
                CashFlowMetricResponse(
                    metric_id=result.metric_id,
                    metric_version=CASH_FLOW_METRIC_VERSION,
                    status=result.status,
                    value=result.value,
                    unit=result.unit,
                    formula=result.formula,
                    unavailable_reason=result.unavailable_reason,
                    coverage_start=result.coverage_start,
                    coverage_end=result.coverage_end,
                    usable_row_count=result.usable_row_count,
                    excluded_row_count=result.excluded_row_count,
                    evidence_transaction_ids=list(result.evidence_transaction_ids),
                    issue_ids=list(result.issue_ids),
                    caveats=list(result.caveats),
                )
                for result in analysis.metrics
            ],
            recurring_flows=[
                RecurringFlowResponse(
                    flow_type=flow.flow_type,
                    category=flow.category,
                    counterparty=flow.counterparty,
                    estimated_monthly_amount=_fmt_money(flow.estimated_monthly_amount) or "0.00",
                    observed_months=flow.observed_months,
                    evidence_transaction_ids=list(flow.evidence_transaction_ids),
                    issue_ids=list(flow.issue_ids),
                    recurrence_rule=RECURRENCE_RULE,
                )
                for flow in analysis.recurring_flows
            ],
            income_by_month=[
                MonthlyIncomeResponse(
                    month=item.month,
                    recurring_income=_fmt_money(item.recurring_income) or "0.00",
                    irregular_income=_fmt_money(item.irregular_income) or "0.00",
                    recurring_evidence_transaction_ids=list(item.recurring_evidence_ids),
                    irregular_evidence_transaction_ids=list(item.irregular_evidence_ids),
                    issue_ids=list(item.issue_ids),
                )
                for item in analysis.income_by_month
            ],
        )

    def _require_statement(self, statement_id: UUID) -> StatementRecord:
        record = self._repo.get_statement(statement_id)
        if record is None:
            raise StatementNotFoundError(
                code="STATEMENT_NOT_FOUND",
                message="Statement not found.",
            )
        return record

    def _resolve_reconciliation_status(self, record: StatementRecord) -> ReconciliationStatus:
        mapping = get_mapping_profile(record.mapping_id, record.mapping_version)
        enabled = bool(mapping and mapping.balance_reconciliation.enabled)
        has_mismatch, has_break, txn_count = self._repo.get_reconciliation_facts(
            record.statement_id
        )
        return derive_reconciliation_status(
            balance_reconciliation_enabled=enabled,
            transaction_count=txn_count,
            invalid_row_count=record.invalid_row_count,
            has_balance_mismatch=has_mismatch,
            has_balance_break=has_break,
        )

    @staticmethod
    def _to_statement_response(
        *,
        record: StatementRecord,
        issue_counts: dict[str, int],
        reconciliation_status: ReconciliationStatus,
    ) -> StatementResponse:
        total = issue_counts["info"] + issue_counts["warning"] + issue_counts["error"]
        return StatementResponse(
            statement_id=record.statement_id,
            source_filename=record.source_filename,
            input_format=record.input_format,
            mapping_id=record.mapping_id,
            mapping_version=record.mapping_version,
            schema_version=record.schema_version,
            status=StatementStatus(record.status),
            currency=_clean_currency(record.currency),
            observed_start=record.observed_start,
            observed_end=record.observed_end,
            raw_row_count=record.raw_row_count,
            parsed_row_count=record.parsed_row_count,
            invalid_row_count=record.invalid_row_count,
            reconciliation_status=reconciliation_status,
            issue_counts=IssueCountsResponse(
                total=total,
                info=issue_counts["info"],
                warning=issue_counts["warning"],
                error=issue_counts["error"],
            ),
            created_at=record.created_at,
        )
