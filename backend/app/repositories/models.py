"""SQLAlchemy 2.0 ORM models for the four Phase 1 ledger tables."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base metadata class for Alembic and ORM models."""


class StatementRecord(Base):
    __tablename__ = "statements"
    __table_args__ = (
        CheckConstraint("input_format = 'csv'", name="ck_statements_input_format"),
        CheckConstraint(
            "status IN ('accepted', 'accepted_with_issues')",
            name="ck_statements_status",
        ),
        CheckConstraint("raw_row_count >= 0", name="ck_statements_raw_row_count_non_neg"),
        CheckConstraint("parsed_row_count >= 0", name="ck_statements_parsed_row_count_non_neg"),
        CheckConstraint("invalid_row_count >= 0", name="ck_statements_invalid_row_count_non_neg"),
    )

    statement_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    source_filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_format: Mapped[str] = mapped_column(Text, nullable=False, server_default="csv")
    mapping_id: Mapped[str] = mapped_column(Text, nullable=False)
    mapping_version: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    observed_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    observed_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    raw_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    parsed_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    invalid_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )


class SourceRowRecord(Base):
    __tablename__ = "source_rows"
    __table_args__ = (
        CheckConstraint("row_number > 0", name="ck_source_rows_row_number_positive"),
        CheckConstraint("row_status IN ('parsed', 'invalid')", name="ck_source_rows_status"),
    )

    statement_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("statements.statement_id", ondelete="CASCADE", name="fk_source_rows_statement_id"),
        primary_key=True,
    )
    row_number: Mapped[int] = mapped_column(Integer, primary_key=True)
    raw_cells: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    row_status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )


class TransactionRecord(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["statement_id", "source_row_number"],
            ["source_rows.statement_id", "source_rows.row_number"],
            name="fk_transactions_source_row",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "statement_id",
            "source_row_number",
            name="uq_transactions_statement_source_row",
        ),
        CheckConstraint("amount >= 0", name="ck_transactions_amount_non_neg"),
        CheckConstraint(
            "direction IN ('credit', 'debit', 'unknown')",
            name="ck_transactions_direction",
        ),
        Index(
            "ix_transactions_stmt_date_row",
            "statement_id",
            "transaction_date",
            "source_row_number",
        ),
    )

    transaction_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    statement_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    value_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    balance: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(CHAR(3), nullable=True)
    raw_narration: Mapped[str | None] = mapped_column(Text, nullable=True)
    normalized_narration: Mapped[str | None] = mapped_column(Text, nullable=True)
    payment_rail: Mapped[str | None] = mapped_column(Text, nullable=True)
    counterparty: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_method: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_caveat: Mapped[str | None] = mapped_column(Text, nullable=True)
    classification_rule_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    transform_version: Mapped[str] = mapped_column(Text, nullable=False)


class ValidationIssueRecord(Base):
    __tablename__ = "validation_issues"
    __table_args__ = (
        ForeignKeyConstraint(
            ["statement_id", "source_row_number"],
            ["source_rows.statement_id", "source_rows.row_number"],
            name="fk_validation_issues_source_row",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "stage IN ('ingestion', 'parsing', 'normalization', 'validation', 'reconciliation', 'aggregation')",
            name="ck_validation_issues_stage",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error')",
            name="ck_validation_issues_severity",
        ),
        Index(
            "ix_validation_issues_stmt_sev_code",
            "statement_id",
            "severity",
            "code",
        ),
        Index(
            "ix_validation_issues_stmt_row",
            "statement_id",
            "source_row_number",
        ),
    )

    issue_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    statement_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "statements.statement_id",
            ondelete="CASCADE",
            name="fk_validation_issues_statement_id",
        ),
        nullable=False,
    )
    source_row_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transaction_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "transactions.transaction_id",
            ondelete="SET NULL",
            name="fk_validation_issues_transaction_id",
        ),
        nullable=True,
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(Text, nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    field: Mapped[str | None] = mapped_column(Text, nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    expected: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    observed: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    rule_version: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )


class CorrectionRecord(Base):
    __tablename__ = "classification_corrections"
    event_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    transaction_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("transactions.transaction_id"), nullable=False)
    statement_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), ForeignKey("statements.statement_id"), nullable=False)
    actor: Mapped[str] = mapped_column(Text, nullable=False)
    old_category: Mapped[str] = mapped_column(Text, nullable=False)
    new_category: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    previous_classification: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=text("now()"))
