"""Associate products with multiple industries."""
from alembic import op
import sqlalchemy as sa

revision = "bc2026113002"
down_revision = "cf4c562be96b"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "product_industries",
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("industry_id", sa.Integer(), sa.ForeignKey("industries.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("ix_product_industries_industry_id", "product_industries", ["industry_id"])

def downgrade():
    op.drop_index("ix_product_industries_industry_id", table_name="product_industries")
    op.drop_table("product_industries")
