"""Public request limits and durable, separate IP-based submission throttling."""
import hashlib
import hmac
import time
from flask import abort, current_app, request
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db
from app.models.admin_security import LoginBucket
from app.services.enquiry_attachments import QUOTE_REQUEST_MAX_BYTES

WINDOW_SECONDS = 900
PUBLIC_LIMIT = 12
CONTACT_MAX_BYTES = 256 * 1024
QUOTE_MAX_BYTES = QUOTE_REQUEST_MAX_BYTES
PUBLIC_FORMS = {"website.contact": CONTACT_MAX_BYTES, "website.request_quote": QUOTE_MAX_BYTES}

def bound_public_form():
    if request.method != "POST" or request.endpoint not in PUBLIC_FORMS:
        return
    limit = PUBLIC_FORMS[request.endpoint]
    request.max_content_length = min(request.max_content_length or limit, limit)
    request.max_form_parts = min(request.max_form_parts or 64, 64)
    request.max_form_memory_size = min(request.max_form_memory_size or CONTACT_MAX_BYTES, CONTACT_MAX_BYTES)
    if request.content_length is not None and request.content_length > request.max_content_length:
        abort(413)

def throttle_public_form():
    if request.method != "POST" or request.endpoint not in PUBLIC_FORMS:
        return
    now = int(time.time())
    window = now // WINDOW_SECONDS
    # Do not trust arbitrary forwarded IP headers. Edge configuration is separate.
    key = hmac.new(str(current_app.secret_key).encode(),
                   ("public-form:ip:" + (request.remote_addr or "unknown")).encode(),
                   hashlib.sha256).hexdigest()
    try:
        stmt = insert(LoginBucket).values(key=key, window=window, count=1)
        stmt = stmt.on_conflict_do_update(
            index_elements=["key", "window"],
            set_={"count": LoginBucket.count + 1},
            where=LoginBucket.count < PUBLIC_LIMIT
        ).returning(LoginBucket.count)
        count = db.session.execute(stmt).scalar_one_or_none()
        if count is None:
            db.session.rollback()
            return "Too many submissions. Please try again later.", 429, {
                "Retry-After": str(WINDOW_SECONDS - now % WINDOW_SECONDS),
                "Cache-Control": "no-store"
            }
        db.session.query(LoginBucket).filter(LoginBucket.window < window - 1).delete()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Public submission limiter unavailable")
        abort(503)
