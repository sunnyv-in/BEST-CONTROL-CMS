from app.extensions import db

product_industries = db.Table(
    "product_industries",
    db.Column("product_id", db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    db.Column("industry_id", db.Integer, db.ForeignKey("industries.id", ondelete="CASCADE"), primary_key=True),
    db.Index("ix_product_industries_industry_id", "industry_id"),
)
