"""Company settings and contact message inbox."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113003"
down_revision = "bc2026113002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "company_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sales_email", sa.String(150)),
        sa.Column("sales_phone", sa.String(40)),
        sa.Column("whatsapp_number", sa.String(20)),
        sa.Column("office_address", sa.String(500)),
        sa.Column("factory_address", sa.String(500)),
        sa.Column("business_hours", sa.String(150)),
        sa.Column("hero_intro", sa.String(240)),
        sa.Column("about_text", sa.String(5000)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "contact_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(150), nullable=False),
        sa.Column("company", sa.String(150)),
        sa.Column("phone", sa.String(40)),
        sa.Column("subject", sa.String(150), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("consent_at", sa.DateTime(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("admin_notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table("contact_messages")
    op.drop_table("company_settings")
