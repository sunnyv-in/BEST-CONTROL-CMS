"""Explicit publication approvals and company catalogue."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113004"
down_revision = "bc2026113003"
branch_labels = None
depends_on = None

def upgrade():
    for table in ("company_media", "certificates", "testimonials"):
        op.add_column(table, sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "company_catalogue",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("file_path", sa.String(255), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )

def downgrade():
    op.drop_table("company_catalogue")
    for table in ("testimonials", "certificates", "company_media"):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("is_public")
