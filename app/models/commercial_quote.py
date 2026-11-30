from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class CommercialQuote(TimestampMixin, BaseModel):
    __tablename__ = "commercial_quotes"

    enquiry_id = db.Column(db.Integer, db.ForeignKey("quote_requests.id"), nullable=False, index=True)
    previous_id = db.Column(db.Integer, db.ForeignKey("commercial_quotes.id"), unique=True)
    status = db.Column(db.String(20), nullable=False, default="draft")
    payload = db.Column(db.JSON, nullable=False)
    issued_at = db.Column(db.DateTime)
    archived_at = db.Column(db.DateTime, index=True)
    archived_by = db.Column(db.Integer)
    enquiry = db.relationship("QuoteRequest")
    previous = db.relationship("CommercialQuote", remote_side="CommercialQuote.id")
    
    @property
    def number(self):
        return f"BCQ-{self.id:06d}"


class CommercialQuoteCounter(db.Model):
    """Persistent high-water mark; deleted commercial reference numbers are never reused."""
    __tablename__ = "commercial_quote_counter"
    id = db.Column(db.Integer, primary_key=True)
    last_id = db.Column(db.Integer, nullable=False)
