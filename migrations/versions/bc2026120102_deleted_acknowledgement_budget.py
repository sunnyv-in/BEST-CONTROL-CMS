"""Preserve email abuse limits after immediate request deletion."""
from alembic import op
import sqlalchemy as sa
revision = "bc2026120102"
down_revision = "bc2026120101"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("deleted_acknowledgement_budget",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("recipient_key", sa.String(64), nullable=False),
                    sa.Column("created_at", sa.DateTime(), nullable=False))
    op.create_index("ix_deleted_acknowledgement_budget_recipient_key", "deleted_acknowledgement_budget", ["recipient_key"])
    op.create_index("ix_deleted_acknowledgement_budget_created_at", "deleted_acknowledgement_budget", ["created_at"])

def downgrade():
    op.drop_table("deleted_acknowledgement_budget")
