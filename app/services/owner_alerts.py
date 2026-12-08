"""Private, post-commit notifications for new website requests."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
import json
import os
import re

from flask import current_app, url_for
from sqlalchemy import select, update

from app.extensions import db
from app.models import Admin, Communication
from app.services.communications import (email_address, mail_ready, now, reference, smtp_send,
                                         smtp_failure_reason, smtp_failure_state)
from app.services.release_checks import public_origin

# A wake-up carries no recipient, token, request context or customer data.
_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="owner-alert")
CHANNELS = ("email", "whatsapp")
QUOTE_TYPES = {"custom": "Custom transformer", "modified": "Modified product",
               "existing": "Existing product"}


def setting(key):
    return os.getenv(key, "").strip()


def owner_email():
    address = setting("OWNER_ALERT_EMAIL")
    if not address:
        owners = db.session.scalars(select(Admin.email).where(
            Admin.is_active.is_(True), Admin.role == "owner",
            Admin.email_verified_at.is_not(None)).limit(2)).all()
        if len(owners) != 1:
            return None
        address = owners[0]
    try:
        return email_address(address)
    except ValueError:
        return None


def whatsapp_settings():
    number = re.sub(r"[ ()-]", "", setting("OWNER_ALERT_WHATSAPP")).removeprefix("+")
    sender = setting("WHATSAPP_PHONE_NUMBER_ID")
    token = setting("WHATSAPP_ACCESS_TOKEN")
    version = setting("WHATSAPP_API_VERSION")
    template = setting("WHATSAPP_ALERT_TEMPLATE")
    language = setting("WHATSAPP_ALERT_LANGUAGE") or "en_US"
    if (re.fullmatch(r"[1-9][0-9]{7,14}", number)
            and re.fullmatch(r"[0-9]+", sender)
            and re.fullmatch(r"v[0-9]+\.[0-9]+", version)
            and re.fullmatch(r"[a-z0-9_]+", template)
            and re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", language)
            and token and token.isascii() and token.isprintable()):
        return number, sender, token, version, template, language
    return None


def send_whatsapp(settings, label, ref):
    number, sender, token, version, template, language = settings
    payload = {
        "messaging_product": "whatsapp", "to": number, "type": "template",
        "template": {"name": template, "language": {"code": language},
                     "components": [{"type": "body", "parameters": [
                         {"type": "text", "text": label},
                         {"type": "text", "text": ref}]}]},
    }
    # Fixed TLS host, no redirects. Neither bearer tokens nor provider bodies are logged.
    connection = HTTPSConnection("graph.facebook.com", timeout=8)
    try:
        connection.request("POST", f"/{version}/{sender}/messages", json.dumps(payload),
                           {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        response = connection.getresponse()
        if 200 <= response.status < 300:
            result = json.loads(response.read(65536))
            message_id = result["messages"][0]["id"]
            if isinstance(message_id, str) and message_id.startswith("wamid."):
                return
        raise ValueError("WhatsApp submission unconfirmed")
    finally:
        connection.close()


def queue_owner_alerts(kind, record):
    """Save both jobs in the request transaction. Only use server-controlled text."""
    ref = reference(kind, record)
    contact = kind == "messages"
    label = "Contact message" if contact else QUOTE_TYPES[record.enquiry_type] + " quotation request"
    body = f"{label} received. Reference {ref}."
    if not contact:
        body += f"\nQuantity requested: {record.quantity}"
    origin = public_origin(current_app)
    if origin:
        path = url_for("admin.communication_detail", kind=kind, id=record.id, _external=False)
        body += f"\n\nReview in BEST CONTROL CMS\n{origin}{path}"
    else:
        body += "\n\nSign in to BEST CONTROL CMS and search for the reference."
    for channel in CHANNELS:
        configured = mail_ready() if channel == "email" else bool(whatsapp_settings())
        db.session.add(Communication(
            contact_id=record.id if contact else None, quote_id=None if contact else record.id,
            channel=channel, purpose="owner_alert", recipient="Owner", subject=label,
            body=body if channel == "email" else f"{label} · {ref}",
            state="queued" if configured else "not_configured",
        ))


def _send(channel, label, ref, body):
    if channel == "email":
        address = owner_email()
        db.session.commit()  # Release the owner lookup transaction before network I/O.
        if not address or not mail_ready():
            return "not_configured"
        smtp_send(address, f"BEST CONTROL | New {label.lower()} ({ref})", body,
                  purpose="owner_alert", request_ref=ref)
    else:
        settings = whatsapp_settings()
        if not settings:
            return "not_configured"
        send_whatsapp(settings, label, ref)
    return "accepted"


def drain_alerts(channel, limit=20):
    """Atomically claim queued rows across workers. Never replay an ambiguous send."""
    waiting = (Communication.purpose == "owner_alert", Communication.channel == channel,
               Communication.state == "queued")
    oldest = select(Communication.id).where(*waiting).order_by(Communication.id).limit(1)
    for _ in range(limit):
        job = db.session.execute(update(Communication).where(
            Communication.id == oldest.scalar_subquery(), *waiting
        ).values(state="pending").returning(
            Communication.id, Communication.subject, Communication.body,
            Communication.contact_id, Communication.quote_id
        ).execution_options(synchronize_session=False)).first()
        db.session.commit()
        if job is None:
            break
        ref = f"MSG-{job.contact_id:06d}" if job.contact_id else f"BC-{job.quote_id:06d}"
        try:
            state = _send(channel, job.subject, ref, job.body)
        except Exception as exc:
            db.session.rollback()
            state = smtp_failure_state(exc) if channel == "email" else "failed"
            reason = smtp_failure_reason(exc) if channel == "email" else "Check WhatsApp Manager."
            current_app.logger.warning("Owner %s submission unconfirmed for %s. %s", channel, ref, reason)
        db.session.execute(update(Communication).where(
            Communication.id == job.id, Communication.state == "pending"
        ).values(state=state, sent_at=now() if state == "accepted" else None))
        db.session.commit()


def _run(app, channel):
    with app.app_context():
        try:
            drain_alerts(channel)
        except Exception:
            db.session.rollback()
            app.logger.error("Owner %s queue interrupted. Check alert status.", channel)


def dispatch_owner_alerts():
    """Wake workers only after commit. Tests must explicitly opt in to external I/O."""
    app = current_app._get_current_object()
    if app.testing and not app.config.get("TEST_OWNER_ALERTS"):
        return
    for channel in CHANNELS:
        try:
            _workers.submit(_run, app, channel)
        except RuntimeError:
            app.logger.warning("Owner %s alert queued for later processing.", channel)
