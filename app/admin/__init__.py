from flask import Blueprint

admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin"
)

# Import existing route modules
from app.admin import auth
from app.admin import dashboard
from app.admin import categories
from app.admin import products
from app.admin import product_specifications
from app.admin import specification_library
from app.admin import company_media
from app.admin import industries
from app.admin import certificates
from app.admin import testimonials
from app.admin import product_documents

from app.admin import quote_requests

from app.admin import company_settings

from app.admin import public_resources

from app.admin import communications

from app.admin import commercial_quotes


@admin_bp.context_processor
def management_theme():
    from app.services.website_settings import get_website_settings, admin_palette
    return {"management_palette":admin_palette(get_website_settings())}

from app.admin import account_security
from app.services.admin_security import guard, audit_response, allowed
admin_bp.before_request(guard)
admin_bp.after_request(audit_response)

@admin_bp.context_processor
def permission_context():
    from flask_login import current_user
    from flask_wtf.csrf import generate_csrf
    return {"can_admin":lambda endpoint:allowed(getattr(current_user,"role",""),endpoint), "logout_csrf":generate_csrf}

from app.admin import policies

from app.admin import staff_enrollment
