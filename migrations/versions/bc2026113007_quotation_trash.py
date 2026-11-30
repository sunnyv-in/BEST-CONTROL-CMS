"""Recoverable quotation trash, preserving commercial and revision history."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113007"
down_revision = "bc2026113006"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("commercial_quotes", sa.Column("archived_at", sa.DateTime(), nullable=True))
    op.add_column("commercial_quotes", sa.Column("archived_by", sa.Integer(), nullable=True))
    op.create_index("ix_commercial_quotes_archived_at", "commercial_quotes", ["archived_at"])

def downgrade():
    op.drop_index("ix_commercial_quotes_archived_at", table_name="commercial_quotes")
    with op.batch_alter_table("commercial_quotes") as batch:
        batch.drop_column("archived_by")
        batch.drop_column("archived_at")
