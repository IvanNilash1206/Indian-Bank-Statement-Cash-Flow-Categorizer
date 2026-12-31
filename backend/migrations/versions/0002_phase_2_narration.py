"""Persist explanations and rule version for Phase 2 narration interpretation.

Revision ID: 0002_phase_2_narration
Revises: 0001_initial_ledger
Create Date: 2026-07-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_phase_2_narration"
down_revision: str | None = "0001_initial_ledger"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("classification_reason", sa.Text(), nullable=True))
    op.add_column("transactions", sa.Column("classification_caveat", sa.Text(), nullable=True))
    op.add_column("transactions", sa.Column("classification_rule_version", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("transactions", "classification_rule_version")
    op.drop_column("transactions", "classification_caveat")
    op.drop_column("transactions", "classification_reason")
