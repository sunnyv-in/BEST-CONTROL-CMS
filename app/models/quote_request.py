from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class QuoteRequest(TimestampMixin, BaseModel):
    __tablename__ = "quote_requests"

    # Customer Information
    customer_name = db.Column(
        db.String(150),
        nullable=False
    )

    company_name = db.Column(
        db.String(150),
        nullable=True
    )

    email = db.Column(
        db.String(150),
        nullable=False
    )

    phone = db.Column(
        db.String(30),
        nullable=False
    )

    contact_preference = db.Column(
        db.String(20),
        nullable=False,
        default="any"
    )

    # Enquiry Information
    enquiry_type = db.Column(
        db.String(30),
        nullable=False
    )

    product_id = db.Column(
        db.Integer,
        db.ForeignKey("products.id"),
        nullable=True
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    application = db.Column(
        db.String(200),
        nullable=True
    )

    # Customer Requirements
    specifications = db.Column(
        db.Text,
        nullable=True
    )

    additional_requirements = db.Column(
        db.Text,
        nullable=True
    )

    consent_at = db.Column(db.DateTime, nullable=True)

    # Admin Management
    status = db.Column(
        db.String(30),
        nullable=False,
        default="new"
    )

    admin_notes = db.Column(
        db.Text,
        nullable=True
    )

    # Product Relationship
    product = db.relationship(
        "Product",
        backref="quote_requests"
    )

    def __repr__(self):
        return f"<QuoteRequest {self.customer_name}>"