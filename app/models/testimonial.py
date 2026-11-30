from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class Testimonial(TimestampMixin, BaseModel):
    __tablename__ = "testimonials"

    is_public = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    customer_name = db.Column(
        db.String(150),
        nullable=False,
    )

    company_name = db.Column(
        db.String(150),
        nullable=True,
    )

    designation = db.Column(
        db.String(150),
        nullable=True,
    )

    testimonial = db.Column(
        db.Text,
        nullable=False,
    )

    photo = db.Column(
        db.String(255),
        nullable=True,
    )

    rating = db.Column(
        db.Integer,
        nullable=False,
        default=5,
    )

    display_order = db.Column(
        db.Integer,
        nullable=False,
        default=0,
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
    )

    featured = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
    )

    def __repr__(self):
        return f"<Testimonial {self.customer_name}>"