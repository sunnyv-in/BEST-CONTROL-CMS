"""Separate commercial quotations and immutable revision snapshots."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113006"
down_revision = "bc2026113005"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "commercial_quotes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("enquiry_id", sa.Integer(), sa.ForeignKey("quote_requests.id"), nullable=False),
        sa.Column("previous_id", sa.Integer(), sa.ForeignKey("commercial_quotes.id"), unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("issued_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_commercial_quotes_enquiry_id", "commercial_quotes", ["enquiry_id"])

def downgrade():
    op.drop_index("ix_commercial_quotes_enquiry_id", table_name="commercial_quotes")
    op.drop_table("commercial_quotes")
