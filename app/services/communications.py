"""Transactional acknowledgements and owner-initiated customer replies."""
import os
import hashlib
import hmac
import ssl
import smtplib
from datetime import datetime, timedelta, timezone
from app.services.email_design import build_email
from email_validator import validate_email, EmailNotValidError
from flask import current_app
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models.communication import Communication, DeletedAcknowledgementBudget

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def mail_configuration():
    return {key: os.getenv("SMTP_" + key.upper(), "").strip() for key in
            ("host", "port", "username", "password", "from", "reply_to")}

def mail_ready():
    c = mail_configuration()
    return bool(c["host"] and c["from"] and (not c["username"] or c["password"]))

def email_address(value):
    return validate_email(value, check_deliverability=False).normalized

def reference(kind, record):
    return ("MSG-" if kind == "messages" else "BC-") + f"{record.id:06d}"

def history_query(kind, record):
    return Communication.query.filter_by(**{("contact_id" if kind == "messages" else "quote_id"): record.id})

def record_communication(kind, record, channel, purpose, recipient, subject, body, state, admin_id=None):
    # Serialize with request cleanup before inserting a new history entry.
    from app.services.request_cleanup import reserve_request_reference, request_model
    reserve_request_reference(kind, increment=0)
    if db.session.query(request_model(kind).id).filter_by(id=record.id).scalar() is None:
        raise SQLAlchemyError("Customer request no longer exists")
    entry = Communication(
        contact_id=record.id if kind == "messages" else None,
        quote_id=record.id if kind == "enquiries" else None,
        channel=channel, purpose=purpose, recipient=recipient,
        subject=subject, body=body, state=state, admin_id=admin_id,
    )
    db.session.add(entry)
    db.session.commit()
    return entry

def smtp_send(recipient, subject, body, attachment=None, purpose='follow_up', request_ref='', quotation_summary=None):
    c = mail_configuration()
    sender = email_address(c["from"])
    recipient = email_address(recipient)
    message = build_email(sender, recipient, subject, body,
                          reply_to=email_address(c["reply_to"]) if c["reply_to"] else None,
                          attachment=attachment, purpose=purpose, reference=request_ref,
                          quotation_summary=quotation_summary)
    port = int(c["port"] or "587")
    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(c["host"], port, timeout=8, context=context) as client:
            if c["username"]:
                client.login(c["username"], c["password"])
            refused=client.send_message(message,from_addr=sender,to_addrs=[recipient])
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)
    else:
        with smtplib.SMTP(c["host"], port, timeout=8) as client:
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
            if c["username"]:
                client.login(c["username"], c["password"])
            refused=client.send_message(message,from_addr=sender,to_addrs=[recipient])
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)

def smtp_failure_reason(exc):
    """Safe diagnostic categories; never expose raw SMTP replies or credentials."""
    if isinstance(exc,smtplib.SMTPAuthenticationError):
        return "SMTP authentication rejected. Check the configured username and app password."
    if isinstance(exc,smtplib.SMTPRecipientsRefused):
        return "SMTP rejected the recipient. Check the email address and provider restrictions."
    if isinstance(exc,smtplib.SMTPSenderRefused):
        return "SMTP rejected the configured sender."
    if isinstance(exc,smtplib.SMTPDataError):
        return "SMTP rejected the message content or submission."
    if isinstance(exc,ssl.SSLError):
        return "SMTP TLS verification failed."
    if isinstance(exc,(TimeoutError,OSError)):
        return "SMTP connection or transport failed. Check the network and provider settings."
    if isinstance(exc,ValueError):
        return "Invalid SMTP configuration or email address."
    return "SMTP submission failed. Check the provider settings."

def deliver(kind, record, purpose, subject, body, admin_id=None, attachment=None, quotation_summary=None):
    # Store the attempt before external delivery. Never automatically retry an
    # ambiguous SMTP result: it could duplicate a message already accepted.
    entry = record_communication(kind, record, "email", purpose, record.email,
                                 subject, body, "pending", admin_id)
    if not mail_ready():
        state = "not_configured"
    else:
        try:
            extra = {"quotation_summary": quotation_summary} if quotation_summary else {}
            smtp_send(record.email, subject, body, attachment=attachment,
                      purpose=purpose, request_ref=reference(kind, record), **extra)
        except (OSError, smtplib.SMTPException, ValueError, EmailNotValidError):
            current_app.logger.warning("SMTP submission unsuccessful for communication %s", entry.id)
            state = "failed"
        else:
            state = "accepted"
    entry.state = state
    if state == "accepted":
        entry.sent_at = now()
        if purpose in ("follow_up", "quotation") and record.status != "closed":
            record.status = "responded"
    db.session.commit()
    return state

def acknowledgement_recipient_key(email):
    return hmac.new(str(current_app.secret_key).encode(), ("ack:" + email.lower()).encode(),
                    hashlib.sha256).hexdigest()

def acknowledge(kind, record):
    ref = reference(kind, record)
    subject = f"BEST CONTROL | Request received ({ref})"
    name = (record.name if kind == "messages" else record.customer_name) or "there"
    body = (f"Hello {name},\n\nThank you for contacting BEST CONTROL. We have received your "
            + ("message" if kind == "messages" else "quotation request")
            + f". Your reference number is {ref}. Our team will review your requirements and get back to you as soon as possible.\n\nRegards,\nBEST CONTROL\nWe Knit the Power")
    try:
        # Conservative durable acknowledgement limits; not a full abuse-prevention system.
        from app.services.request_cleanup import reserve_request_reference
        reserve_request_reference(kind, increment=0)
        cutoff = now() - timedelta(hours=24)
        DeletedAcknowledgementBudget.query.filter(DeletedAcknowledgementBudget.created_at < cutoff).delete(synchronize_session=False)
        recent = Communication.query.filter(
            Communication.purpose == "acknowledgement",
            Communication.created_at >= cutoff
        )
        deleted = DeletedAcknowledgementBudget.query.filter(DeletedAcknowledgementBudget.created_at >= cutoff)
        limited = recent.count() + deleted.count() >= 100 or (
            recent.filter(func.lower(Communication.recipient) == record.email.lower()).count()
            + deleted.filter(DeletedAcknowledgementBudget.recipient_key == acknowledgement_recipient_key(record.email)).count()
        ) >= 5
        if limited:
            record_communication(kind, record, "email", "acknowledgement", record.email,
                                 subject, body, "rate_limited")
        else:
            deliver(kind, record, "acknowledgement", subject, body)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning("Unable to record acknowledgement for %s", ref)
