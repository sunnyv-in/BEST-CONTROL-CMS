import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
from PIL import Image
from werkzeug.datastructures import FileStorage
from werkzeug.exceptions import BadRequest
from app import create_app
from app.extensions import db
from app.services.public_form_security import PUBLIC_LIMIT, CONTACT_MAX_BYTES, QUOTE_MAX_BYTES
from app.utils.file_upload import save_uploaded_file

class PublicFormSecurityTests(unittest.TestCase):
    def make_app(self):
        with patch.dict(os.environ, {"APP_ENV":"development"}), patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"):
            app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="test-public-form-secret")
        with app.app_context():
            db.create_all()
        self.addCleanup(self.dispose_app, app)
        return app

    @staticmethod
    def dispose_app(app):
        with app.app_context():
            db.session.remove()
            db.engine.dispose()

    def test_size_limit_precedes_csrf(self):
        app = self.make_app()
        app.config["WTF_CSRF_ENABLED"] = True
        client = app.test_client()
        for path, size in (("/contact", CONTACT_MAX_BYTES), ("/request-quote", QUOTE_MAX_BYTES)):
            response = client.post(path, data=b"x"*(size+1), content_type="application/octet-stream")
            self.assertEqual(response.status_code, 413)

    def test_persistent_combined_limit_across_clients(self):
        app = self.make_app()
        app.config["WTF_CSRF_ENABLED"] = False
        with patch.dict(os.environ, {"APP_ENV":"development"}), patch("app.website.routes.render_template",return_value="form"), patch("app.services.public_form_security.time.time", return_value=9001):
            for i in range(PUBLIC_LIMIT):
                client = app.test_client()
                self.assertEqual(client.post("/contact" if i%2 else "/request-quote", data={}).status_code, 200)
            response = app.test_client().post("/contact", data={})
            self.assertEqual(response.status_code, 429)
            self.assertIn("Retry-After", response.headers)
            self.assertEqual(app.test_client().post("/contact", data={}, environ_overrides={"REMOTE_ADDR":"192.0.2.2"}).status_code, 200)
        with patch.dict(os.environ, {"APP_ENV":"development"}), patch("app.website.routes.render_template",return_value="form"), patch("app.services.public_form_security.time.time",return_value=9901):
            self.assertEqual(app.test_client().post("/contact",data={}).status_code,200)

    def test_admin_asset_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Flask(__name__, static_folder=folder)
            with app.app_context():
                for name, body in (("attack.html", b"<script>bad</script>"), ("fake.png", b"not an image"), ("fake.pdf", b"not a pdf")):
                    with self.assertRaises(BadRequest):
                        save_uploaded_file(FileStorage(stream=io.BytesIO(body), filename=name), "company_media")
                data = io.BytesIO()
                Image.new("RGB", (10, 10)).save(data, format="PNG")
                data.seek(0)
                name = save_uploaded_file(FileStorage(stream=data, filename="valid.png"), "company_media")
                self.assertTrue((Path(folder)/"uploads"/"company_media"/name).is_file())
