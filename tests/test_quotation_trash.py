"""Isolated route tests for reversible quotation deletion."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from flask import Flask
from app.admin import admin_bp
from app.extensions import db, login_manager
from app.models.commercial_quote import CommercialQuoteCounter
from app.services.quotation_numbering import reserve_quote_number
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
        login_manager.init_app(self.app)
        self.app.register_blueprint(admin_bp)
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        db.session.add(CommercialQuoteCounter(id=1,last_id=0))
        db.session.commit()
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
        db.engine.dispose()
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

    def test_permanent_delete_only_standalone_trashed_draft_and_never_reuses_id(self):
        draft=CommercialQuote(id=reserve_quote_number(),enquiry_id=self.enquiry_id,status="draft",
                              payload={"total":"0.00"},archived_at=now())
        db.session.add(draft)
        db.session.commit()
        id=draft.id
        number=draft.number
        url=f"/admin/quotations/{id}/purge"
        self.assertEqual(self.client.get(url).status_code,405)
        self.assertEqual(self.client.post(url,data={"confirmation":"wrong"}).status_code,400)
        self.assertEqual(self.client.post(url,data={"confirmation":number}).status_code,302)
        db.session.expire_all()
        self.assertIsNone(db.session.get(CommercialQuote,id))
        self.assertGreater(reserve_quote_number(),id)
        db.session.rollback()
        self.assertIsNotNone(db.session.get(QuoteRequest,self.enquiry_id))

    def test_permanent_delete_protects_issued_and_linked_and_active_drafts(self):
        for id in (self.original_id,self.revision_id):
            q=db.session.get(CommercialQuote,id)
            q.archived_at=now()
            db.session.commit()
            self.assertEqual(self.client.post(f"/admin/quotations/{id}/purge",data={"confirmation":q.number}).status_code,409)
            self.assertIsNotNone(db.session.get(CommercialQuote,id))
        q=CommercialQuote(id=reserve_quote_number(),enquiry_id=self.enquiry_id,status="draft",payload={})
        db.session.add(q)
        db.session.commit()
        self.assertEqual(self.client.post(f"/admin/quotations/{q.id}/purge",data={"confirmation":q.number}).status_code,409)

    def test_new_quotation_uses_configured_gstin_without_changing_older_quotes(self):
        from app.models.company_settings import CompanySettings
        db.session.add(CompanySettings(id=1,gstin="07ABCDE1234F1Z5"))
        db.session.commit()
        response=self.client.post(f"/admin/enquiries/{self.enquiry_id}/quotation")
        self.assertEqual(response.status_code,302)
        created=CommercialQuote.query.order_by(CommercialQuote.id.desc()).first()
        self.assertEqual(created.payload["seller"]["gstin"],"07ABCDE1234F1Z5")
        self.assertEqual(db.session.get(CommercialQuote,self.original_id).payload,{"total":"100.00"})
