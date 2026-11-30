import re
from flask import current_app, g
from app.extensions import db
from app.models.company_settings import CompanySettings


def company_settings():
    if "public_company_settings" not in g:
        g.public_company_settings = db.session.get(CompanySettings, 1)
    return g.public_company_settings


def whatsapp_number():
    settings = company_settings()
    # A saved settings record overrides the temporary environment value,
    # including an explicitly blank number (disable public WhatsApp).
    raw = settings.whatsapp_number if settings else current_app.config.get("BUSINESS_WHATSAPP_NUMBER", "")
    number = re.sub(r"[+ ()-]", "", str(raw or "").strip())
    return number if re.fullmatch(r"[1-9][0-9]{7,14}", number) else None
