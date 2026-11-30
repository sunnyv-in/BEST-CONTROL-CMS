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
