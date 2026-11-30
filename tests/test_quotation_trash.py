"""Isolated route tests for reversible quotation deletion."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from flask import Flask
from app.admin import admin_bp
from app.extensions import db
from app.models import CommercialQuote, QuoteRequest
from app.services.communications import now

class QuoteTrashTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        self.app.config.update(TESTING=True, SECRET_KEY="isolated-test-key",
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
            SQLALCHEMY_TRACK_MODIFICATIONS=False, WTF_CSRF_ENABLED=False,
            LOGIN_DISABLED=True)
        db.init_app(self.app)
        self.app.register_blueprint(admin_bp)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        enquiry = QuoteRequest(customer_name="Test Customer", email="test@example.com",
            phone="1234567890", enquiry_type="custom", quantity=1,
            status="new", consent_at=now())
        db.session.add(enquiry)
        db.session.flush()
        original = CommercialQuote(enquiry_id=enquiry.id, status="issued",
            payload={"total":"100.00"}, issued_at=now())
        db.session.add(original)
        db.session.flush()
        revision = CommercialQuote(enquiry_id=enquiry.id, previous_id=original.id,
            status="draft", payload={"total":"200.00"})
        db.session.add(revision)
        db.session.commit()
        self.enquiry_id, self.original_id, self.revision_id = enquiry.id, original.id, revision.id
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def test_trash_preserves_number_status_and_revision_then_restore(self):
        url = f"/admin/quotations/{self.original_id}"
        with patch("app.admin.commercial_quotes.current_user", SimpleNamespace(id=1)):
            result = self.client.post(url+"/trash")
        self.assertEqual(result.status_code,302)
        db.session.expire_all()
        quote = db.session.get(CommercialQuote,self.original_id)
        self.assertIsNotNone(quote.archived_at)
        self.assertEqual(quote.archived_by,1)
        self.assertEqual(quote.status,"issued")
        self.assertEqual(quote.payload["total"],"100.00")
        self.assertEqual(db.session.get(CommercialQuote,self.revision_id).previous_id,self.original_id)
        self.assertIsNotNone(db.session.get(QuoteRequest,self.enquiry_id))
        self.assertEqual(self.client.post(url,data={"action":"send"}).status_code,409)
        self.assertEqual(self.client.get(url+"/trash").status_code,405)
        with patch("app.admin.commercial_quotes.render_template") as render:
            render.return_value="ok"
            self.assertEqual(self.client.get("/admin/quotations").status_code,200)
            self.assertEqual([q.id for q in render.call_args.kwargs["pagination"].items],[self.revision_id])
            self.assertEqual(self.client.get("/admin/quotations?view=trash").status_code,200)
            self.assertEqual([q.id for q in render.call_args.kwargs["pagination"].items],[self.original_id])
        self.assertEqual(self.client.post(url+"/restore").status_code,302)
        db.session.expire_all()
        quote = db.session.get(CommercialQuote,self.original_id)
        self.assertIsNone(quote.archived_at)
        self.assertIsNone(quote.archived_by)
        self.assertEqual(quote.status,"issued")
