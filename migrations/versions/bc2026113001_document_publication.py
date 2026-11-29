"""Add explicit document publication approval."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113001"
down_revision = "8f100020c3b0"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("product_documents", sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()))

def downgrade():
    with op.batch_alter_table("product_documents") as batch:
        batch.drop_column("is_public")
