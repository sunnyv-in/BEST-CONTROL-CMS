"""Mandatory authenticator enrollment; invalidate pre-MFA sessions."""
from alembic import op
import sqlalchemy as sa
revision="bc2026113013"
down_revision="bc2026113012"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("admins",sa.Column("mfa_secret",sa.Text(),nullable=True))
    op.add_column("admins",sa.Column("mfa_last_step",sa.Integer(),nullable=False,server_default="-1"))
    op.add_column("admins",sa.Column("email_verified_at",sa.DateTime(),nullable=True))
    op.execute("UPDATE admins SET auth_version = auth_version + 1")

def downgrade():
    raise RuntimeError("Security downgrade is not supported. Use a verified backup offline.")
