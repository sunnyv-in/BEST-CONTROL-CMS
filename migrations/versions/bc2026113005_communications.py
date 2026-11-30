"""Customer communication history and quotation consent."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113005"
down_revision = "bc2026113004"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("quote_requests", sa.Column("consent_at", sa.DateTime(), nullable=True))
    op.create_table(
        "communications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("contact_id", sa.Integer(), sa.ForeignKey("contact_messages.id")),
        sa.Column("quote_id", sa.Integer(), sa.ForeignKey("quote_requests.id")),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("purpose", sa.String(20), nullable=False),
        sa.Column("recipient", sa.String(150), nullable=False),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("admin_id", sa.Integer(), sa.ForeignKey("admins.id")),
        sa.Column("sent_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("(contact_id IS NOT NULL AND quote_id IS NULL) OR (contact_id IS NULL AND quote_id IS NOT NULL)", name="ck_communication_parent"),
    )
    op.create_index("ix_communications_contact_id", "communications", ["contact_id"])
    op.create_index("ix_communications_quote_id", "communications", ["quote_id"])

def downgrade():
    op.drop_index("ix_communications_contact_id", table_name="communications")
    op.drop_index("ix_communications_quote_id", table_name="communications")
    op.drop_table("communications")
    with op.batch_alter_table("quote_requests") as batch:
        batch.drop_column("consent_at")
