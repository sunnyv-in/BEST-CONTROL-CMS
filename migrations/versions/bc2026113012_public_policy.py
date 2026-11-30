"""Owner-approved public privacy notice and terms."""
from alembic import op
import sqlalchemy as sa
revision="bc2026113012"
down_revision="bc2026113011"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("public_policy",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("privacy",sa.Text(),nullable=False),sa.Column("terms",sa.Text(),nullable=False),sa.Column("published_at",sa.DateTime(),nullable=True))

def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM public_policy")).scalar():
        raise RuntimeError("Restore a verified pre-upgrade backup to remove policy records.")
    op.drop_table("public_policy")
