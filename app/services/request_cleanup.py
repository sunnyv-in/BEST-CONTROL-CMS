"""Owner-controlled removal of closed, unlinked customer requests."""
from datetime import datetime, timedelta, timezone
import re
from flask import current_app
from sqlalchemy import case, func, select
from sqlalchemy.dialects.sqlite import insert
from app.extensions import db
from app.models import ContactMessage, QuoteRequest, Communication, CommercialQuote, EnquiryAttachment
from app.models.communication import RequestReferenceCounter, DeletedAcknowledgementBudget
from app.services.enquiry_attachments import private_root

class CleanupBlocked(ValueError):
    pass

def request_model(kind):
    return {"messages": ContactMessage, "enquiries": QuoteRequest}[kind]

def reserve_request_reference(kind, increment=1):
    model = request_model(kind)
    table = RequestReferenceCounter.__table__
    maximum = select(func.coalesce(func.max(model.id), 0)).scalar_subquery()
    stmt = insert(table).values(kind=kind, last_id=maximum + increment)
    stmt = stmt.on_conflict_do_update(index_elements=["kind"], set_={
        "last_id": case((table.c.last_id < maximum, maximum), else_=table.c.last_id) + increment
    }).returning(table.c.last_id)
    return db.session.execute(stmt).scalar_one()

def entries(kind, id):
    return Communication.query.filter_by(**{"contact_id" if kind == "messages" else "quote_id": id})

def cleanup_reason(kind, record):
    if record.status != "closed":
        return "Set the request status to Closed and save before deleting."
    if kind == "enquiries" and CommercialQuote.query.filter_by(enquiry_id=record.id).first():
        return "A commercial quotation is linked to this enquiry (including Trash). Keep this enquiry to preserve quotation records."
    if entries(kind, record.id).filter(Communication.state.in_(("queued", "pending"))).first():
        return "A message is queued or pending. Check communication history before deleting this request."
    return None

def purge_request(kind, id):
    # Obtain the SQLite write lock and retain the reference high-water mark
    # before rechecking eligibility. No attachment files are touched pre-commit.
    reserve_request_reference(kind, increment=0)
    record = db.session.get(request_model(kind), id, populate_existing=True)
    if record is None:
        raise CleanupBlocked("This request no longer exists.")
    reason = cleanup_reason(kind, record)
    if reason:
        raise CleanupBlocked(reason)
    names = []
    if kind == "enquiries":
        attachments = EnquiryAttachment.query.filter_by(enquiry_id=id).all()
        names = [attachment.stored_name for attachment in attachments]
        for attachment in attachments:
            db.session.delete(attachment)
    # Keep only recent hashed acknowledgement counters, not message content,
    # so immediate deletion cannot reset the public email abuse limit.
    from app.services.communications import acknowledgement_recipient_key, counted_acknowledgements
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=24)
    DeletedAcknowledgementBudget.query.filter(DeletedAcknowledgementBudget.created_at < cutoff).delete(synchronize_session=False)
    parent = Communication.contact_id if kind == "messages" else Communication.quote_id
    for entry in counted_acknowledgements(cutoff).filter(parent == id).all():
        db.session.add(DeletedAcknowledgementBudget(
            recipient_key=acknowledgement_recipient_key(entry.recipient), created_at=entry.created_at))
    entries(kind, id).delete(synchronize_session=False)
    db.session.flush()
    db.session.delete(record)
    db.session.commit()
    failed = False
    for name in names:
        try:
            if not re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|png|jpg|jpeg)", name or ""):
                raise OSError("Invalid stored attachment name")
            path = private_root() / name
            if path.is_symlink():
                raise OSError("Unexpected attachment symlink")
            path.unlink(missing_ok=True)
        except OSError:
            failed = True
            current_app.logger.error("Private attachment cleanup failed for enquiry %s; offline storage audit required.", id)
    return failed
