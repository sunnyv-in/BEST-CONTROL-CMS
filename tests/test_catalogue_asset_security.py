import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import create_app
from app.extensions import db
from app.models import Category, Industry, Product, ProductImage

class CatalogueAssetSecurityTests(unittest.TestCase):
    def test_publication_checks_and_staff_preview(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"APP_ENV":"development"}), patch("config.Config.SQLALCHEMY_DATABASE_URI","sqlite:///:memory:"):
            app = create_app()
            app.config.update(TESTING=True, SECRET_KEY="test-catalogue-assets")
            app.static_folder = folder
            with app.app_context():
                db.create_all()
                active = Category(name="Active",slug="active",is_active=True)
                inactive = Category(name="Inactive",slug="inactive",is_active=False)
                public = Product(name="Public",slug="public",category=active,published=True,primary_image="primary.png")
                public.gallery.append(ProductImage(image="public.png"))
                draft = Product(name="Draft",slug="draft",category=active,published=False,primary_image="draft.png")
                hidden = Product(name="Hidden",slug="hidden",category=inactive,published=True,primary_image="hidden.png")
                db.session.add_all([public,draft,hidden,Industry(name="Active",slug="active",is_active=True,image="active.png"),Industry(name="Inactive",slug="inactive",is_active=False,image="inactive.png")])
                db.session.commit()
            for sub, names in (("products", ("primary.png","public.png","draft.png","hidden.png","orphan.png","unsafe.html")), ("industries", ("active.png","inactive.png"))):
                root = Path(folder)/"uploads"/sub
                root.mkdir(parents=True)
                for name in names:
                    (root/name).write_bytes(b"fixture")
            client = app.test_client()
            for url in ("products/primary.png","products/public.png","industries/active.png"):
                with client.get("/static/uploads/"+url) as response:
                    self.assertEqual(response.status_code,200)
                    self.assertIn("no-store",response.headers["Cache-Control"])
            for url in ("products/draft.png","products/hidden.png","products/orphan.png","products/unsafe.html","industries/inactive.png"):
                with client.get("/static/uploads/"+url) as response:
                    self.assertEqual(response.status_code,404)
            for role, expected in (("catalogue",200),("owner",200),("sales",404)):
                with patch("app.current_user",SimpleNamespace(is_authenticated=True,role=role)):
                    with client.get("/static/uploads/products/draft.png") as response:
                        self.assertEqual(response.status_code,expected)
            with app.app_context():
                Product.query.filter_by(slug="public").one().published=False
                db.session.commit()
            with client.get("/static/uploads/products/public.png") as response:
                self.assertEqual(response.status_code,404)
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
