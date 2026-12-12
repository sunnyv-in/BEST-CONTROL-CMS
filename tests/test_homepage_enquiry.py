"""The homepage starts an editable custom quotation without sending a request."""
import re
import unittest
from unittest.mock import patch

from app import create_app
from app.extensions import db
from app.models import Category, Communication, Product, QuoteRequest


class HomepageEnquiryTests(unittest.TestCase):
    def setUp(self):
        with patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"):
            app = create_app()
        app.config.update(TESTING=True, WTF_CSRF_ENABLED=True, SECRET_KEY="test-only")
        self.enterContext(app.app_context())
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)
        db.create_all()
        self.client = app.test_client()

    def draft(self, **fields):
        response = self.client.get("/request-quote", query_string=fields)
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_homepage_and_quote_draft_do_not_submit(self):
        home = self.client.get("/").get_data(as_text=True)
        self.assertIn("winding-detail.webp", home)
        self.assertIn('id="quick-quote"', home)
        for field in ("input_v", "output_v", "rating_va"):
            self.assertIn(f'name="{field}"', home)
        html = self.draft(input_v="230", output_v="24,5", rating_va="100")
        self.assertIn("Input voltage: 230 V\nOutput voltage: 24.5 V\nPower rating: 100 VA", html)
        self.assertEqual(QuoteRequest.query.count(), 0)
        self.assertEqual(Communication.query.count(), 0)

    def test_partial_and_invalid_ratings(self):
        html = self.draft(input_v="0", output_v=" 12.25 ", rating_va="123456789")
        self.assertIn("Output voltage: 12.25 V", html)
        self.assertNotIn("Input voltage:", html)
        self.assertNotIn("Power rating:", html)
        html = self.draft(input_v="<bad>", output_v="-24", rating_va="0.00001")
        for label in ("Input voltage:", "Output voltage:", "Power rating:"):
            self.assertNotIn(label, html)

    def test_product_enquiries_keep_their_selected_model(self):
        category = Category(name="Transformers", slug="transformers")
        product = Product(category=category, name="Panel transformer", slug="panel")
        db.session.add(product)
        db.session.commit()
        html = self.draft(product="panel", input_v="100")
        self.assertIn(f'selected value="{product.id}"', html)
        self.assertNotIn("Input voltage: 100 V", html)

    def test_failed_validation_preserves_edits(self):
        draft = self.draft(input_v="230")
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', draft).group(1)
        response = self.client.post("/request-quote?input_v=230", data={
            "csrf_token": token,
            "enquiry_type": "custom", "product_id": "0", "specifications": "Changed to 220 V",
        })
        html = response.get_data(as_text=True)
        self.assertIn("Please correct the highlighted fields.", html)
        self.assertIn("Changed to 220 V", html)
        self.assertNotIn("Input voltage: 230 V", html)
        self.assertEqual(QuoteRequest.query.count(), 0)
