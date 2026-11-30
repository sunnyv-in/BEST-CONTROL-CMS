"""Private customer-supplied technical attachments; never published."""
from app.extensions import db
from app.models.base import BaseModel, TimestampMixin

class EnquiryAttachment(TimestampMixin, BaseModel):
    __tablename__ = "enquiry_attachments"
    enquiry_id = db.Column(db.Integer, db.ForeignKey("quote_requests.id", ondelete="RESTRICT"), nullable=False, index=True)
    original_name = db.Column(db.String(180), nullable=False)
    stored_name = db.Column(db.String(40), nullable=False, unique=True)
    mime_type = db.Column(db.String(40), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    sha256 = db.Column(db.String(64), nullable=False)
    scan_state = db.Column(db.String(20), nullable=False)
