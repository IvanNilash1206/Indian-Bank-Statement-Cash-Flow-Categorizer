"""Create initial Phase 1 ledger tables.

Revision ID: 0001_initial_ledger
Revises:
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_ledger"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "statements",
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("source_filename", sa.Text(), nullable=True),
        sa.Column("input_format", sa.Text(), nullable=False, server_default="csv"),
        sa.Column("mapping_id", sa.Text(), nullable=False),
        sa.Column("mapping_version", sa.Text(), nullable=False),
        sa.Column("schema_version", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("currency", sa.CHAR(length=3), nullable=True),
        sa.Column("observed_start", sa.Date(), nullable=True),
        sa.Column("observed_end", sa.Date(), nullable=True),
        sa.Column("raw_row_count", sa.Integer(), nullable=False),
        sa.Column("parsed_row_count", sa.Integer(), nullable=False),
        sa.Column("invalid_row_count", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("input_format = 'csv'", name="ck_statements_input_format"),
        sa.CheckConstraint(
            "status IN ('accepted', 'accepted_with_issues')",
            name="ck_statements_status",
        ),
        sa.CheckConstraint("raw_row_count >= 0", name="ck_statements_raw_row_count_non_neg"),
        sa.CheckConstraint("parsed_row_count >= 0", name="ck_statements_parsed_row_count_non_neg"),
        sa.CheckConstraint("invalid_row_count >= 0", name="ck_statements_invalid_row_count_non_neg"),
    )

    op.create_table(
        "source_rows",
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("raw_cells", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("row_status", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.PrimaryKeyConstraint("statement_id", "row_number", name="pk_source_rows"),
        sa.ForeignKeyConstraint(
            ["statement_id"],
            ["statements.statement_id"],
            name="fk_source_rows_statement_id",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("row_number > 0", name="ck_source_rows_row_number_positive"),
        sa.CheckConstraint("row_status IN ('parsed', 'invalid')", name="ck_source_rows_status"),
    )

    op.create_table(
        "transactions",
        sa.Column("transaction_id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column("balance", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("currency", sa.CHAR(length=3), nullable=True),
        sa.Column("raw_narration", sa.Text(), nullable=True),
        sa.Column("normalized_narration", sa.Text(), nullable=True),
        sa.Column("payment_rail", sa.Text(), nullable=True),
        sa.Column("counterparty", sa.Text(), nullable=True),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("classification_method", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Text(), nullable=True),
        sa.Column("transform_version", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["statement_id", "source_row_number"],
            ["source_rows.statement_id", "source_rows.row_number"],
            name="fk_transactions_source_row",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "statement_id",
            "source_row_number",
            name="uq_transactions_statement_source_row",
        ),
        sa.CheckConstraint("amount >= 0", name="ck_transactions_amount_non_neg"),
        sa.CheckConstraint(
            "direction IN ('credit', 'debit', 'unknown')",
            name="ck_transactions_direction",
        ),
    )
    op.create_index(
        "ix_transactions_stmt_date_row",
        "transactions",
        ["statement_id", "transaction_date", "source_row_number"],
        unique=False,
    )

    op.create_table(
        "validation_issues",
        sa.Column("issue_id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("transaction_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("stage", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("field", sa.Text(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("expected", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("observed", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("rule_version", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["statement_id"],
            ["statements.statement_id"],
            name="fk_validation_issues_statement_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["statement_id", "source_row_number"],
            ["source_rows.statement_id", "source_rows.row_number"],
            name="fk_validation_issues_source_row",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.transaction_id"],
            name="fk_validation_issues_transaction_id",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "stage IN ('ingestion', 'parsing', 'normalization', 'validation', 'reconciliation', 'aggregation')",
            name="ck_validation_issues_stage",
        ),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'error')",
            name="ck_validation_issues_severity",
        ),
    )
    op.create_index(
        "ix_validation_issues_stmt_sev_code",
        "validation_issues",
        ["statement_id", "severity", "code"],
        unique=False,
    )
    op.create_index(
        "ix_validation_issues_stmt_row",
        "validation_issues",
        ["statement_id", "source_row_number"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_validation_issues_stmt_row", table_name="validation_issues")
    op.drop_index("ix_validation_issues_stmt_sev_code", table_name="validation_issues")
    op.drop_table("validation_issues")
    op.drop_index("ix_transactions_stmt_date_row", table_name="transactions")
    op.drop_table("transactions")
    op.drop_table("source_rows")
    op.drop_table("statements")
