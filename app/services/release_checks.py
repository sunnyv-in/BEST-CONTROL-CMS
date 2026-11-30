import os
from urllib.parse import urlsplit
from pathlib import Path

def production_mode():
    return os.getenv("APP_ENV", "").strip().lower() == "production"

def public_origin(app):
    raw = str(app.config.get("PUBLIC_SITE_URL") or "").strip().rstrip("/")
    try:
        url = urlsplit(raw)
        if (url.scheme == "https" and url.hostname and not url.username and not url.password
                and not url.path and not url.query and not url.fragment
                and url.hostname not in ("localhost", "127.0.0.1", "::1")
                and "." in url.hostname):
            return raw
    except ValueError:
        pass
    return None

def configure_release(app):
    if app.config.get("MAX_CONTENT_LENGTH") is None:
        app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
    if not production_mode():
        return
    key = app.config.get("SECRET_KEY")
    if not os.getenv("SECRET_KEY") or not isinstance(key,str) or len(key)<48 or len(set(key))<16:
        raise RuntimeError("Production requires a strong private SECRET_KEY.")
    from cryptography.fernet import Fernet
    try:
        Fernet(os.getenv("ADMIN_MFA_KEY","").encode("ascii"))
    except (ValueError,UnicodeError):
        raise RuntimeError("Production requires a valid private ADMIN_MFA_KEY.") from None
    origin = public_origin(app)
    if not origin:
        raise RuntimeError("Production requires PUBLIC_SITE_URL with an HTTPS domain.")
    if os.getenv("RELEASE_ASSETS_REVIEWED") != "yes":
        raise RuntimeError("Review all public assets and Git history before enabling production.")
    app.config.update(DEBUG=False, TESTING=False, SESSION_COOKIE_SECURE=True,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      REMEMBER_COOKIE_SECURE=True, REMEMBER_COOKIE_HTTPONLY=True,
                      REMEMBER_COOKIE_SAMESITE="Lax", TRUSTED_HOSTS=[urlsplit(origin).hostname])
