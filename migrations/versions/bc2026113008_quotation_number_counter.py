"""Preserve unique quotation references after permanent draft removal."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113008"
down_revision = "bc2026113007"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("commercial_quote_counter",
                    sa.Column("id", sa.Integer(), primary_key=True),
                    sa.Column("last_id", sa.Integer(), nullable=False))
    op.execute(sa.text("INSERT INTO commercial_quote_counter (id, last_id) SELECT 1, COALESCE(MAX(id), 0) FROM commercial_quotes"))

def downgrade():
    # Dropping the high-water mark after a deletion could reuse a quotation number.
    raise RuntimeError("Restore a pre-migration backup instead of downgrading quotation numbering.")
