from flask import Flask, request, abort, g
from flask_login import current_user
import os
from app.commands import register_commands
from config import Config
from app.extensions import db, login_manager, migrate


def create_app():
    """
    Application Factory
    Creates and Configures the Flask Application
    """

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static"
    )

    # Load Configuration
    app.config.from_object(Config)
    from datetime import timedelta
    app.config.update(PERMANENT_SESSION_LIFETIME=timedelta(hours=8),SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Lax")
    app.config['BUSINESS_WHATSAPP_NUMBER'] = os.getenv('BUSINESS_WHATSAPP_NUMBER', '')
    app.config['PUBLIC_SITE_URL'] = os.getenv('PUBLIC_SITE_URL', '')

    from app.services.release_checks import configure_release, production_mode
    configure_release(app)

    @app.after_request
    def release_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if request.path.startswith("/admin") or not production_mode():
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if production_mode() and request.is_secure:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if getattr(g, "gated_upload", False):
            response.headers["Cache-Control"] = "private, no-store"
        if request.path.startswith("/admin"):
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.before_request
    def require_secure_transport():
        if production_mode() and not request.is_secure:
            abort(403)

    # Legacy document URLs must never bypass document approval.
    @app.before_request
    def protect_legacy_documents():
        if request.endpoint == "static":
            filename = (request.view_args or {}).get("filename", "")
            # Block normalized legacy paths, including alternate separators.
            from posixpath import normpath
            normalized_path = normpath(filename.replace(chr(92), "/")).lstrip("/")
            normalized = normalized_path.lower()
            if normalized == "uploads/documents" or normalized.startswith("uploads/documents/"):
                abort(404)
            # Public resource assets use gated routes, not direct static links.
            private_folders = ("uploads/company_media", "uploads/certificates", "uploads/testimonials")
            if any(normalized == folder or normalized.startswith(folder + "/") for folder in private_folders):
                g.gated_upload = True
                if not (current_user.is_authenticated and current_user.role in ("owner","catalogue")):
                    abort(404)
            # Published records, not possession of a static URL, authorize catalogue images.
            if any(normalized == folder or normalized.startswith(folder + "/") for folder in ("uploads/products", "uploads/industries")):
                g.gated_upload = True
                from app.services.catalogue_assets import catalogue_image_allowed
                staff = current_user.is_authenticated and current_user.role in ("owner", "catalogue")
                if not catalogue_image_allowed(normalized_path, staff=staff):
                    abort(404)

    # Set endpoint-specific limits before CSRFProtect reads request.form.
    from app.services.public_form_security import bound_public_form, throttle_public_form
    app.before_request(bound_public_form)

    # Enforce CSRF on every state-changing request, including legacy raw forms.
    from flask_wtf.csrf import CSRFProtect
    CSRFProtect(app)
    app.before_request(throttle_public_form)

    # Initialize Extensions
    db.init_app(app)

    login_manager.init_app(app)

    migrate.init_app(app, db)

    # Register CLI Commands
    register_commands(app)

    # Import models (required for Flask-Migrate)
    from app import models

    # Register Flask-Login user loader
    

    # Register Blueprints
    from app.website.routes import website_bp
    from app.admin import admin_bp

    app.register_blueprint(website_bp)
    app.register_blueprint(admin_bp)

    return app