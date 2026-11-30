"""Private technical attachments for quotation enquiries."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113009"
down_revision = "bc2026113008"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("enquiry_attachments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("enquiry_id", sa.Integer(), sa.ForeignKey("quote_requests.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("original_name", sa.String(180), nullable=False),
        sa.Column("stored_name", sa.String(40), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(40), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("scan_state", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False))
    op.create_index("ix_enquiry_attachments_enquiry_id", "enquiry_attachments", ["enquiry_id"])

def downgrade():
    # Do not silently discard attachment metadata and strand private files.
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM enquiry_attachments")).scalar():
        raise RuntimeError("Attachment records exist. Restore a verified pre-migration backup instead.")
    op.drop_index("ix_enquiry_attachments_enquiry_id", table_name="enquiry_attachments")
    op.drop_table("enquiry_attachments")
