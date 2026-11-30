"""Optional business GSTIN and public visibility preference."""
from alembic import op
import sqlalchemy as sa
revision="bc2026113015"
down_revision="bc2026113014"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("company_settings",sa.Column("gstin",sa.String(15),nullable=True))
    op.add_column("company_settings",sa.Column("show_gstin",sa.Boolean(),nullable=False,server_default=sa.false()))

def downgrade():
    with op.batch_alter_table("company_settings") as batch:
        batch.drop_column("show_gstin")
        batch.drop_column("gstin")
