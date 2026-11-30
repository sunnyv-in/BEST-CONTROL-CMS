"""Single-use staff invitations."""
from alembic import op
import sqlalchemy as sa
revision="bc2026113014"
down_revision="bc2026113013"
branch_labels=None
depends_on=None

def upgrade():
    op.create_table("staff_invitations",
        sa.Column("admin_id",sa.Integer(),sa.ForeignKey("admins.id"),primary_key=True),
        sa.Column("version",sa.Integer(),nullable=False),
        sa.Column("token_hash",sa.String(64),nullable=False,unique=True),
        sa.Column("email_hash",sa.String(64),nullable=False),
        sa.Column("expires",sa.Integer(),nullable=False),
        sa.Column("attempts",sa.Integer(),nullable=False),
        sa.Column("proof_hash",sa.String(64),nullable=True),
        sa.Column("seed",sa.Text(),nullable=True),
        sa.Column("mfa_attempts",sa.Integer(),nullable=False))

def downgrade():
    op.drop_table("staff_invitations")
