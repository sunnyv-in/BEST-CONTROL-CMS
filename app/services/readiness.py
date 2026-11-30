"""Read-only local readiness checks; not a substitute for deployment acceptance."""
import os
from app.extensions import db
from app.models import Admin, CompanySettings, Product
from app.models.public_policy import PublicPolicy
from app.services.release_checks import public_origin
from app.services.communications import mail_ready
from app.services.enquiry_attachments import scanner_path

def readiness(app):
    settings=db.session.get(CompanySettings,1)
    policy=db.session.get(PublicPolicy,1)
    key=app.config.get("SECRET_KEY")
    from app.services.admin_mfa import security_ready, enrolled
    owners=Admin.query.filter_by(role="owner",is_active=True).all()
    return [
        ("MFA encryption and session keys configured",security_ready()),
        ("Active owner enrolled in mandatory MFA",any(enrolled(owner) for owner in owners)),
        ("Active owner account",Admin.query.filter_by(role="owner",is_active=True).count()>0),
        ("Public company story",bool(settings and (settings.about_text or "").strip())),
        ("Public company address",bool(settings and ((settings.office_address or "").strip() or (settings.factory_address or "").strip()))),
        ("Public email and phone",bool(settings and settings.sales_email and settings.sales_phone)),
        ("Business hours",bool(settings and settings.business_hours)),
        ("Published products",Product.query.filter_by(published=True).count()>0),
        ("Reviewed policies published",bool(policy and policy.published_at and policy.privacy.strip() and policy.terms.strip())),
        ("Official HTTPS site origin configured",bool(public_origin(app))),
        ("Strong secret configured",bool(os.getenv("SECRET_KEY") and isinstance(key,str) and len(key)>=48 and len(set(key))>=16)),
        ("SMTP configuration present",mail_ready()),
        ("Attachment scanner executable configured",scanner_path() is not None),
        ("Owner asset review flag",os.getenv("RELEASE_ASSETS_REVIEWED")=="yes"),
    ]
