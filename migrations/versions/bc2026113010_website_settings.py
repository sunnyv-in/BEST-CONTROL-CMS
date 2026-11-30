"""Add public website appearance settings."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113010"
down_revision = "bc2026113009"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("website_settings", sa.Column("id",sa.Integer(),primary_key=True),
        sa.Column("payload",sa.JSON(),nullable=False),
        sa.Column("created_at",sa.DateTime(),nullable=False),
        sa.Column("updated_at",sa.DateTime(),nullable=False))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM website_settings")).scalar():
        raise RuntimeError("Website settings exist; restore a verified pre-migration backup.")
    op.drop_table("website_settings")
