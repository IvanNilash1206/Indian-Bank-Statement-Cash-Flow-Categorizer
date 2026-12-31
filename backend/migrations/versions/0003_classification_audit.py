"""Append-only local category correction history."""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op
revision = "0003_classification_audit"
down_revision = "0002_phase_2_narration"
branch_labels = depends_on = None

def upgrade():
    op.create_table("classification_corrections",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("transaction_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("transactions.transaction_id"), nullable=False),
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("statements.statement_id"), nullable=False),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("old_category", sa.Text(), nullable=False),
        sa.Column("new_category", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("previous_classification", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False))
    op.execute("CREATE FUNCTION reject_correction_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Correction history is append-only'; END; $$")
    op.execute("CREATE TRIGGER immutable_corrections BEFORE UPDATE OR DELETE ON classification_corrections FOR EACH ROW EXECUTE FUNCTION reject_correction_mutation()")

def downgrade():
    op.drop_table("classification_corrections")
    op.execute("DROP FUNCTION reject_correction_mutation()")
