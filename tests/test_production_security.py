"""Isolated production configuration and HTTP boundary regression tests."""
import os
import secrets
import unittest
from unittest.mock import patch
from cryptography.fernet import Fernet
from flask import session
from app import create_app
from app.extensions import db

class ProductionSecurityTests(unittest.TestCase):
    def setUp(self):
        key = secrets.token_urlsafe(64)
        self.env = patch.dict(os.environ, {
            "APP_ENV": "production",
            "PUBLIC_SITE_URL": "https://cms.example.test",
            "SECRET_KEY": key,
            "ADMIN_MFA_KEY": Fernet.generate_key().decode(),
            "RELEASE_ASSETS_REVIEWED": "yes",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        with patch("config.Config.SECRET_KEY", key), patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"):
            self.app = create_app()

        # Test-only endpoints exercise application-wide transport and headers.
        @self.app.get("/_security_probe")
        def probe():
            session["probe"] = True
            return "ok"

        @self.app.get("/admin/_security_probe")
        def admin_probe():
            return "ok"

        self.client = self.app.test_client()
        self.addCleanup(self.dispose_app)

    def dispose_app(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()

    def test_https_required_and_forwarded_scheme_not_trusted(self):
        for path in ("/_security_probe", "/admin/_security_probe"):
            response = self.client.get(path, base_url="http://cms.example.test",
                                       headers={"X-Forwarded-Proto": "https"})
            self.assertEqual(response.status_code, 403)
            self.assertNotIn("Strict-Transport-Security", response.headers)

    def test_https_headers_cookies_and_host_validation(self):
        response = self.client.get("/_security_probe", base_url="https://cms.example.test")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Strict-Transport-Security"], "max-age=31536000")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("Secure", response.headers["Set-Cookie"])
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])
        self.assertEqual(self.client.get("/_security_probe", base_url="https://other.example.test").status_code, 400)
        admin = self.client.get("/admin/_security_probe", base_url="https://cms.example.test")
        self.assertEqual(admin.status_code, 200)
        self.assertEqual(admin.headers["X-Frame-Options"], "DENY")
        self.assertEqual(admin.headers["Referrer-Policy"], "no-referrer")
        self.assertEqual(admin.headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertIn("no-store", admin.headers["Cache-Control"])
