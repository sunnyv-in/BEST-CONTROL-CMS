"""Merge quotation and document migrations

Revision ID: cf4c562be96b
Revises: 81c7e2f8b1b6, bc2026113001
Create Date: 2026-11-30 01:29:04.146455

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'cf4c562be96b'
down_revision = ('81c7e2f8b1b6', 'bc2026113001')
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
