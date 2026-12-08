"""Transactional acknowledgements and owner-initiated customer replies."""
import os
from contextlib import contextmanager
import re
import hashlib
import hmac
import ssl
import smtplib
import time
from datetime import datetime, timedelta, timezone
from app.services.email_design import build_email
from email_validator import validate_email, EmailNotValidError
from flask import current_app
from sqlalchemy import func, update
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models.communication import Communication, DeletedAcknowledgementBudget

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

def mail_configuration():
    c = {key: os.getenv("SMTP_" + key.upper(), "").strip() for key in
            ("host", "port", "username", "password", "from", "reply_to")}

    if c["host"].lower() == "smtp.gmail.com":
        # Google displays app passwords in four groups. Preserve other providers' passwords.
        c["password"] = "".join(c["password"].split())
        c["from"] = c["from"] or c["username"]
        c["username"] = c["username"] or c["from"]
    return c


def mail_problem(c):
    if not c["host"] or not c["from"]:
        return "Set SMTP_HOST and SMTP_FROM."
    if c["username"] and not c["password"]:
        return "Set SMTP_PASSWORD for the SMTP account."
    if c["password"] and not c["username"]:
        return "Set SMTP_USERNAME for the SMTP account."
    if not re.fullmatch(r"[0-9]{1,5}", c["port"] or "587") or not 1 <= int(c["port"] or "587") <= 65535:
        return "Set a valid SMTP_PORT."
    if c["host"].lower() == "smtp.gmail.com" and (c["port"] or "587") not in ("465", "587"):
        return "Use Gmail SMTP_PORT 587 or 465."
    try:
        email_address(c["from"])
        if c["reply_to"]:
            email_address(c["reply_to"])
    except ValueError:
        return "Check SMTP_FROM and SMTP_REPLY_TO for invalid addresses."
    return None


def mail_ready():
    return not mail_problem(mail_configuration())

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

@contextmanager
def smtp_connection(c):
    """Exercise the same TLS and authentication path for checks and both mail streams."""
    if mail_problem(c):
        raise ValueError("Invalid mail settings")
    port = int(c["port"] or "587")
    context = ssl.create_default_context()
    connection = (smtplib.SMTP_SSL(c["host"], port, timeout=8, context=context)
                  if port == 465 else smtplib.SMTP(c["host"], port, timeout=8))
    with connection as client:
        if port != 465:
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        if c["username"]:
            client.login(c["username"], c["password"])
        yield client


def smtp_send(recipient, subject, body, attachment=None, purpose='follow_up', request_ref='', quotation_summary=None):
    c = mail_configuration()
    sender = email_address(c["from"])
    recipient = email_address(recipient)
    message = build_email(sender, recipient, subject, body,
                          reply_to=email_address(c["reply_to"]) if c["reply_to"] else None,
                          attachment=attachment, purpose=purpose, reference=request_ref,
                          quotation_summary=quotation_summary)
    # Retry only a temporary connection failure before submission or an
    # explicit temporary rejection. A lost response after DATA is ambiguous.
    for attempt in range(2):
        submitted = False
        accepted = False
        try:
            with smtp_connection(c) as client:
                submitted = True
                refused = client.send_message(message, from_addr=sender, to_addrs=[recipient])
                if refused:
                    raise smtplib.SMTPRecipientsRefused(refused)
                accepted = True
            return
        except OSError as exc:
            if accepted:
                # QUIT failed after send_message had already received acceptance.
                return
            if (purpose != "acknowledgement" or attempt or
                    not safe_to_retry_smtp(exc, submitted)):
                raise
            current_app.logger.warning("Temporary SMTP failure for %s. Retrying once.", request_ref)
            time.sleep(1)


def safe_to_retry_smtp(exc, submitted):
    if isinstance(exc, (ssl.SSLError, smtplib.SMTPAuthenticationError)):
        return False
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return bool(exc.recipients) and all(400 <= code < 500 for code, _ in exc.recipients.values())
    if isinstance(exc, smtplib.SMTPResponseException):
        return 400 <= exc.smtp_code < 500
    return not submitted and (not isinstance(exc, smtplib.SMTPException)
                              or isinstance(exc, smtplib.SMTPServerDisconnected))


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

def smtp_failure_state(exc):
    # Authentication is rejected before any message is submitted. Timeouts can be ambiguous.
    return "auth_failed" if isinstance(exc, smtplib.SMTPAuthenticationError) else "failed"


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
        except (OSError, smtplib.SMTPException, ValueError, EmailNotValidError) as exc:
            current_app.logger.warning("Email %s for %s: %s", purpose, reference(kind, record),
                                       smtp_failure_reason(exc))
            state = smtp_failure_state(exc)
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

def counted_acknowledgements(cutoff):
    # Blocked rows and pre-submission failures must not extend the window.
    # Ambiguous transport failures still count because the server may have accepted mail.
    return Communication.query.filter(
        Communication.purpose == "acknowledgement", Communication.created_at >= cutoff,
        Communication.state.notin_(("not_configured", "auth_failed", "rate_limited"))
    )


def queue_acknowledgement(kind, record, *, admin_id=None):
    """Run under the request reference write lock, in the same transaction as the request."""
    ref = reference(kind, record)
    subject = f"BEST CONTROL | Request received ({ref})"
    # An anonymous visitor can enter somebody else's address. Never reflect
    # form text (including names, URLs or instructions) into this receipt.
    request_type = "message" if kind == "messages" else "quotation request"
    body = (f"We received your {request_type} through the BEST CONTROL website.\n\n"
            f"Your reference number is {ref}.\n\n"
            "Our team will review your request and get back to you. "
            "If you need to add anything, reply to this email and include your reference number.\n\n"
            "BEST CONTROL")
    cutoff = now() - timedelta(hours=24)
    DeletedAcknowledgementBudget.query.filter(DeletedAcknowledgementBudget.created_at < cutoff).delete(synchronize_session=False)
    recent = counted_acknowledgements(cutoff)
    deleted = DeletedAcknowledgementBudget.query.filter(DeletedAcknowledgementBudget.created_at >= cutoff)
    limited = recent.count() + deleted.count() >= 100 or (
        recent.filter(func.lower(Communication.recipient) == record.email.lower()).count()
        + deleted.filter(DeletedAcknowledgementBudget.recipient_key == acknowledgement_recipient_key(record.email)).count()
    ) >= 5
    entry = Communication(
        contact_id=record.id if kind == "messages" else None,
        quote_id=record.id if kind == "enquiries" else None,
        channel="email", purpose="acknowledgement", recipient=record.email, admin_id=admin_id,
        subject=subject, body=body,
        state="rate_limited" if limited else ("queued" if mail_ready() else "not_configured"),
    )
    db.session.add(entry)
    db.session.flush()
    return entry.id


def send_queued_acknowledgement(entry_id):
    """Claim once, release the SQLite write lock, then contact the provider."""
    job = db.session.execute(update(Communication).where(
        Communication.id == entry_id, Communication.purpose == "acknowledgement",
        Communication.channel == "email", Communication.state == "queued"
    ).values(state="pending").returning(
        Communication.contact_id, Communication.quote_id, Communication.recipient,
        Communication.subject, Communication.body
    ).execution_options(synchronize_session=False)).first()
    db.session.commit()
    if job is None:
        return db.session.query(Communication.state).filter_by(id=entry_id, purpose="acknowledgement").scalar()
    ref = f"MSG-{job.contact_id:06d}" if job.contact_id else f"BC-{job.quote_id:06d}"
    try:
        smtp_send(job.recipient, job.subject, job.body, purpose="acknowledgement", request_ref=ref)
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        state = smtp_failure_state(exc)
        current_app.logger.warning("Customer acknowledgement for %s: %s", ref, smtp_failure_reason(exc))
    else:
        state = "accepted"
    db.session.execute(update(Communication).where(
        Communication.id == entry_id, Communication.state == "pending"
    ).values(state=state, sent_at=now() if state == "accepted" else None))
    db.session.commit()
    return state


def acknowledge(kind, record, *, queued_id=None, admin_id=None):
    """Send immediately after commit. Manual sends reserve their own allowance."""
    try:
        if queued_id is None:
            from app.services.request_cleanup import reserve_request_reference, request_model
            reserve_request_reference(kind, increment=0)
            if db.session.query(request_model(kind).id).filter_by(id=record.id).scalar() is None:
                raise SQLAlchemyError("Customer request no longer exists")
            # Never race a queued or in-flight automatic send with a manual one.
            active = history_query(kind, record).filter(
                Communication.purpose == "acknowledgement",
                Communication.state.in_(("queued", "pending"))
            ).first()
            if active:
                state = active.state
                db.session.rollback()
                return state
            queued_id = queue_acknowledgement(kind, record, admin_id=admin_id)
            db.session.commit()
        return send_queued_acknowledgement(queued_id)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.warning("Unable to finish acknowledgement attempt %s", queued_id)


def acknowledgement_history(request_ref):
    """Show every attempt in order. Do not print names, addresses or message content."""
    from app.services.request_cleanup import request_model
    match = re.fullmatch(r"(MSG|BC)-([0-9]{1,18})", request_ref.strip().upper())
    if not match:
        raise ValueError("Use an MSG- or BC- reference followed by its number.")
    kind = "messages" if match[1] == "MSG" else "enquiries"
    record = db.session.get(request_model(kind), int(match[2]))
    if record is None:
        raise ValueError("No saved request matches this reference.")
    ref = reference(kind, record)
    yield f"{ref} saved at {record.created_at:%Y-%m-%d %H:%M:%S} UTC"
    rows = history_query(kind, record).filter_by(
        purpose="acknowledgement", channel="email").order_by(Communication.id).all()
    if not rows:
        yield "No customer acknowledgement recorded."
        return
    for number, row in enumerate(rows, 1):
        label = "Manual resend" if row.admin_id else ("First attempt" if number == 1 else "Older attempt")
        yield f"{label} at {row.created_at:%Y-%m-%d %H:%M:%S} UTC: {row.state}"
        if row.sent_at:
            yield f"  Accepted by mail server at {row.sent_at:%Y-%m-%d %H:%M:%S} UTC."
        if row.recipient.casefold() != record.email.casefold():
            yield "  Warning: recipient differs from the email on the request."
    if any(row.state == "accepted" for row in rows):
        yield "Inbox delivery is unconfirmed. Search the customer's mailbox for " + ref + "."
