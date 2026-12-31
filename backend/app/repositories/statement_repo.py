"""Repository methods for atomic statement persistence and read queries."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from uuid import UUID
import math

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.domain.errors import remaining_deadline_seconds
from app.domain.models import StatementDraft
from app.repositories.models import (
    SourceRowRecord,
    StatementRecord,
    TransactionRecord,
    ValidationIssueRecord,
)


class StatementRepository:
    """SQLAlchemy repository encapsulating all ledger SQL operations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def persist_statement(
        self,
        draft: StatementDraft,
        *,
        deadline_monotonic: float,
    ) -> StatementRecord:
        """Persist statement, raw rows, transactions, and issues in one atomic transaction."""
        def apply_remaining_timeout() -> None:
            remaining = remaining_deadline_seconds(deadline_monotonic)
            timeout_ms = max(1, math.floor(remaining * 1000))
            self._session.execute(
                text("SELECT set_config('statement_timeout', :timeout, true)"),
                {"timeout": f"{timeout_ms}ms"},
            )

        try:
            apply_remaining_timeout()

            stmt_record = StatementRecord(
                statement_id=draft.statement_id,
                source_filename=draft.source_filename,
                input_format=draft.input_format,
                mapping_id=draft.mapping_id,
                mapping_version=draft.mapping_version,
                schema_version=draft.schema_version,
                status=draft.status.value,
                currency=draft.currency,
                observed_start=draft.observed_start,
                observed_end=draft.observed_end,
                raw_row_count=draft.raw_row_count,
                parsed_row_count=draft.parsed_row_count,
                invalid_row_count=draft.invalid_row_count,
            )
            self._session.add(stmt_record)
            apply_remaining_timeout()
            self._session.flush()

            source_records = [
                SourceRowRecord(
                    statement_id=draft.statement_id,
                    row_number=row.source_row.row_number,
                    raw_cells=[cell.to_dict() for cell in row.source_row.raw_cells],
                    row_status=row.row_status.value,
                )
                for row in draft.source_rows
            ]
            if source_records:
                self._session.add_all(source_records)
                apply_remaining_timeout()
                self._session.flush()

            txn_records = [
                TransactionRecord(
                    transaction_id=txn.transaction_id,
                    statement_id=txn.statement_id,
                    source_row_number=txn.source_row_number,
                    transaction_date=txn.transaction_date,
                    value_date=txn.value_date,
                    amount=txn.amount,
                    direction=txn.direction.value,
                    balance=txn.balance,
                    currency=txn.currency,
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
                )
                for txn in draft.transactions
            ]
            if txn_records:
                self._session.add_all(txn_records)
                apply_remaining_timeout()
                self._session.flush()

            issue_records = [
                ValidationIssueRecord(
                    issue_id=issue.issue_id,
                    statement_id=issue.statement_id,
                    source_row_number=issue.source_row_number,
                    transaction_id=issue.transaction_id,
                    stage=issue.stage.value,
                    severity=issue.severity.value,
                    code=issue.code,
                    field=issue.field,
                    message=issue.message,
                    expected=issue.expected,
                    observed=issue.observed,
                    rule_version=issue.rule_version,
                )
                for issue in draft.issues
            ]
            if issue_records:
                self._session.add_all(issue_records)

            apply_remaining_timeout()
            self._session.flush()
            remaining_deadline_seconds(deadline_monotonic)
            self._session.commit()
            return stmt_record
        except Exception:
            self._session.rollback()
            raise

    def get_statement(self, statement_id: UUID) -> StatementRecord | None:
        return self._session.get(StatementRecord, statement_id)

    def list_statements(self, limit: int, offset: int):
        total = self._session.scalar(select(func.count()).select_from(StatementRecord))
        rows = self._session.scalars(select(StatementRecord).order_by(
            StatementRecord.created_at.desc(), StatementRecord.statement_id.asc()
        ).limit(limit).offset(offset)).all()
        return int(total or 0), rows

    def list_summary_facts(self, ids):
        issues = self._session.execute(select(ValidationIssueRecord.statement_id, ValidationIssueRecord.severity, ValidationIssueRecord.code, func.count()).where(ValidationIssueRecord.statement_id.in_(ids)).group_by(ValidationIssueRecord.statement_id, ValidationIssueRecord.severity, ValidationIssueRecord.code)).all()
        transactions = self._session.execute(select(TransactionRecord.statement_id, func.count(), func.count().filter(TransactionRecord.balance.is_(None) | (TransactionRecord.direction == "unknown"))).where(TransactionRecord.statement_id.in_(ids)).group_by(TransactionRecord.statement_id)).all()
        return issues, transactions

    def get_source_row(self, statement_id: UUID, row_number: int):
        return self._session.get(SourceRowRecord, (statement_id, row_number))

    def get_issue_counts_by_severity(self, statement_id: UUID) -> dict[str, int]:
        stmt = (
            select(ValidationIssueRecord.severity, func.count())
            .where(ValidationIssueRecord.statement_id == statement_id)
            .group_by(ValidationIssueRecord.severity)
        )
        counts = {"info": 0, "warning": 0, "error": 0}
        for severity, count in self._session.execute(stmt).all():
            counts[severity] = int(count)
        return counts

    def get_reconciliation_facts(self, statement_id: UUID) -> tuple[bool, bool, int]:
        """Return (has_balance_mismatch, has_balance_break, transaction_count)."""
        mismatch_stmt = (
            select(func.count())
            .select_from(ValidationIssueRecord)
            .where(
                ValidationIssueRecord.statement_id == statement_id,
                ValidationIssueRecord.code == "BALANCE_MISMATCH",
            )
        )
        has_mismatch = (self._session.execute(mismatch_stmt).scalar_one() or 0) > 0

        txn_count_stmt = (
            select(func.count())
            .select_from(TransactionRecord)
            .where(TransactionRecord.statement_id == statement_id)
        )
        txn_count = int(self._session.execute(txn_count_stmt).scalar_one() or 0)

        missing_or_unknown_stmt = (
            select(func.count())
            .select_from(TransactionRecord)
            .where(
                TransactionRecord.statement_id == statement_id,
                (
                    TransactionRecord.balance.is_(None)
                    | (TransactionRecord.direction == "unknown")
                ),
            )
        )
        has_missing_or_unknown = (
            self._session.execute(missing_or_unknown_stmt).scalar_one() or 0
        ) > 0

        currency_mismatch_stmt = (
            select(func.count())
            .select_from(ValidationIssueRecord)
            .where(
                ValidationIssueRecord.statement_id == statement_id,
                ValidationIssueRecord.code == "CURRENCY_MISMATCH",
            )
        )
        has_currency_mismatch = (
            self._session.execute(currency_mismatch_stmt).scalar_one() or 0
        ) > 0

        return has_mismatch, (has_missing_or_unknown or has_currency_mismatch), txn_count

    def list_transactions(
        self,
        statement_id: UUID,
        *,
        limit: int,
        offset: int,
        date_from: date | None = None,
        date_to: date | None = None,
        direction: str | None = None,
    ) -> tuple[int, list[tuple[TransactionRecord, list[dict[str, object]], list[UUID]]]]:
        conditions = [TransactionRecord.statement_id == statement_id]
        if date_from is not None:
            conditions.append(TransactionRecord.transaction_date >= date_from)
        if date_to is not None:
            conditions.append(TransactionRecord.transaction_date <= date_to)
        if direction is not None:
            conditions.append(TransactionRecord.direction == direction)

        total_stmt = select(func.count()).select_from(TransactionRecord).where(*conditions)
        total = int(self._session.execute(total_stmt).scalar_one() or 0)

        query = (
            select(TransactionRecord, SourceRowRecord.raw_cells)
            .join(
                SourceRowRecord,
                (TransactionRecord.statement_id == SourceRowRecord.statement_id)
                & (TransactionRecord.source_row_number == SourceRowRecord.row_number),
            )
            .where(*conditions)
            .order_by(
                TransactionRecord.transaction_date.asc().nulls_last(),
                TransactionRecord.source_row_number.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = self._session.execute(query).all()
        txn_ids = [txn.transaction_id for txn, _ in rows]

        issue_ids_by_txn: dict[UUID, list[UUID]] = defaultdict(list)
        if txn_ids:
            issue_stmt = (
                select(ValidationIssueRecord.transaction_id, ValidationIssueRecord.issue_id)
                .where(
                    ValidationIssueRecord.statement_id == statement_id,
                    ValidationIssueRecord.transaction_id.in_(txn_ids),
                )
                .order_by(ValidationIssueRecord.created_at.asc(), ValidationIssueRecord.issue_id.asc())
            )
            for txn_id, issue_id in self._session.execute(issue_stmt).all():
                if txn_id is not None:
                    issue_ids_by_txn[txn_id].append(issue_id)

        result = [
            (txn, raw_cells, issue_ids_by_txn.get(txn.transaction_id, []))
            for txn, raw_cells in rows
        ]
        return total, result

    def list_issues(
        self,
        statement_id: UUID,
        *,
        limit: int,
        offset: int,
        severity: str | None = None,
        code: str | None = None,
    ) -> tuple[int, list[ValidationIssueRecord]]:
        conditions = [ValidationIssueRecord.statement_id == statement_id]
        if severity is not None:
            conditions.append(ValidationIssueRecord.severity == severity)
        if code is not None:
            conditions.append(ValidationIssueRecord.code == code)

        total_stmt = select(func.count()).select_from(ValidationIssueRecord).where(*conditions)
        total = int(self._session.execute(total_stmt).scalar_one() or 0)

        query = (
            select(ValidationIssueRecord)
            .where(*conditions)
            .order_by(
                ValidationIssueRecord.source_row_number.asc().nulls_last(),
                ValidationIssueRecord.created_at.asc(),
                ValidationIssueRecord.issue_id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        items = list(self._session.execute(query).scalars().all())
        return total, items

    def get_all_transactions_for_summary(self, statement_id: UUID) -> list[TransactionRecord]:
        stmt = (
            select(TransactionRecord)
            .where(TransactionRecord.statement_id == statement_id)
            .order_by(
                TransactionRecord.transaction_date.asc(),
                TransactionRecord.source_row_number.asc(),
            )
        )
        return list(self._session.execute(stmt).scalars().all())

    def get_all_issues_for_summary(self, statement_id: UUID) -> list[ValidationIssueRecord]:
        stmt = (
            select(ValidationIssueRecord)
            .where(ValidationIssueRecord.statement_id == statement_id)
            .order_by(
                ValidationIssueRecord.source_row_number.asc().nulls_last(),
                ValidationIssueRecord.created_at.asc(),
                ValidationIssueRecord.issue_id.asc(),
            )
        )
        return list(self._session.execute(stmt).scalars().all())
