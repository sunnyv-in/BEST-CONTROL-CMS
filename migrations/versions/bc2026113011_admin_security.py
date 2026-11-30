"""Account roles, revocable sessions, login limits and activity."""
from alembic import op
import sqlalchemy as sa
revision="bc2026113011"
down_revision="bc2026113010"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("admins",sa.Column("role",sa.String(20),nullable=False,server_default="owner"))
    op.add_column("admins",sa.Column("auth_version",sa.Integer(),nullable=False,server_default="0"))
    op.create_table("admin_login_buckets",sa.Column("key",sa.String(64),primary_key=True),sa.Column("window",sa.Integer(),primary_key=True),sa.Column("count",sa.Integer(),nullable=False))
    op.create_table("admin_activity",sa.Column("id",sa.Integer(),primary_key=True),sa.Column("actor_id",sa.Integer()),sa.Column("event",sa.String(60),nullable=False),sa.Column("target",sa.String(200),nullable=False),sa.Column("status",sa.Integer()),sa.Column("created_at",sa.DateTime(),nullable=False))
    op.create_index("ix_admin_activity_created_at","admin_activity",["created_at"])

def downgrade():
    raise RuntimeError("Restore a verified pre-upgrade backup instead of dropping account security history.")
