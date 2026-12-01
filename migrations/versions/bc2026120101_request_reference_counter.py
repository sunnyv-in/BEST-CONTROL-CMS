"""Keep contact and enquiry references unique after approved deletion."""
from alembic import op
import sqlalchemy as sa
revision = "bc2026120101"
down_revision = "bc2026113015"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("request_reference_counter",
                    sa.Column("kind", sa.String(20), primary_key=True),
                    sa.Column("last_id", sa.Integer(), nullable=False))
    op.execute(sa.text("INSERT INTO request_reference_counter (kind,last_id) SELECT 'messages', COALESCE(MAX(id),0) FROM contact_messages"))
    op.execute(sa.text("INSERT INTO request_reference_counter (kind,last_id) SELECT 'enquiries', COALESCE(MAX(id),0) FROM quote_requests"))

def downgrade():
    raise RuntimeError("Restore a pre-migration backup rather than discarding customer reference history.")
