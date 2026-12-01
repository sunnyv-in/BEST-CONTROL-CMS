from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class Communication(TimestampMixin, BaseModel):
    __tablename__ = "communications"

    contact_id = db.Column(db.Integer, db.ForeignKey("contact_messages.id"), index=True)
    quote_id = db.Column(db.Integer, db.ForeignKey("quote_requests.id"), index=True)
    channel = db.Column(db.String(20), nullable=False)
    purpose = db.Column(db.String(20), nullable=False)
    recipient = db.Column(db.String(150), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    state = db.Column(db.String(20), nullable=False)
    admin_id = db.Column(db.Integer, db.ForeignKey("admins.id"))
    sent_at = db.Column(db.DateTime)
    __table_args__ = (
        db.CheckConstraint("(contact_id IS NOT NULL AND quote_id IS NULL) OR (contact_id IS NULL AND quote_id IS NOT NULL)", name="ck_communication_parent"),
    )


class RequestReferenceCounter(db.Model):
    """Keep customer request references unique after permanent deletion."""
    __tablename__ = "request_reference_counter"
    kind = db.Column(db.String(20), primary_key=True)
    last_id = db.Column(db.Integer, nullable=False)


class DeletedAcknowledgementBudget(db.Model):
    """Short-lived abuse-prevention metadata, without customer message content."""
    __tablename__ = "deleted_acknowledgement_budget"
    id = db.Column(db.Integer, primary_key=True)
    recipient_key = db.Column(db.String(64), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, index=True)
