"""Isolated deletion regression tests; never use production records."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch
from flask import Flask
from app.admin import admin_bp
from app.extensions import db, login_manager
from app.models import ContactMessage, QuoteRequest, CommercialQuote, Communication, EnquiryAttachment
from app.services.communications import now, acknowledge, acknowledgement_recipient_key
from app.models.communication import DeletedAcknowledgementBudget
from app.services.request_cleanup import reserve_request_reference

class RequestCleanupTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(TESTING=True, SECRET_KEY="test-key", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
                          WTF_CSRF_ENABLED=False, LOGIN_DISABLED=True)
        db.init_app(app)
        login_manager.init_app(app)
        app.register_blueprint(admin_bp)
        self.ctx = app.app_context()
        self.ctx.push()
        db.create_all()
        self.client = app.test_client()
        old = now() - timedelta(days=2)
        self.message = ContactMessage(name="Test",email="test@example.com",subject="Test",message="Test",
                                      consent_at=old,created_at=old,status="closed")
        self.enquiry = QuoteRequest(customer_name="Test",email="test@example.com",phone="1234567890",
                                   enquiry_type="custom",quantity=1,status="closed",created_at=old)
        db.session.add_all([self.message,self.enquiry])
        db.session.flush()
        self.mid,self.qid = self.message.id,self.enquiry.id
        db.session.add(Communication(contact_id=self.mid,channel="email",purpose="acknowledgement",
            recipient="test@example.com",subject="Test",body="Test",state="accepted",created_at=old))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def post(self,kind,id,role="owner",confirmation=None,retention="yes"):
        ref = ("MSG-" if kind=="messages" else "BC-")+f"{id:06d}"
        with patch("app.admin.communications.current_user",SimpleNamespace(role=role)):
            return self.client.post(f"/admin/{kind}/{id}/purge",data={
                "confirmation":ref if confirmation is None else confirmation,"retention_confirmed":retention})

    def test_owner_removes_closed_message_and_history_without_reusing_id(self):
        self.assertEqual(self.post("messages",self.mid).status_code,302)
        self.assertIsNone(db.session.get(ContactMessage,self.mid))
        self.assertEqual(Communication.query.count(),0)
        self.assertIsNotNone(db.session.get(QuoteRequest,self.qid))
        self.assertGreater(reserve_request_reference("messages"),self.mid)

    def test_sales_and_incorrect_confirmation_blocked(self):
        self.assertEqual(self.post("messages",self.mid,role="sales").status_code,403)
        self.assertEqual(self.post("messages",self.mid,confirmation="wrong").status_code,303)
        self.assertEqual(self.post("messages",self.mid,retention="").status_code,303)
        self.assertIsNotNone(db.session.get(ContactMessage,self.mid))

    def test_linked_quote_protected_even_in_trash(self):
        db.session.add(CommercialQuote(enquiry_id=self.qid,payload={},status="issued",archived_at=now()))
        db.session.commit()
        self.assertEqual(self.post("enquiries",self.qid).status_code,302)
        self.assertIsNotNone(db.session.get(QuoteRequest,self.qid))
        self.assertEqual(CommercialQuote.query.count(),1)

    def test_recent_history_can_be_removed_without_resetting_email_budget(self):
        Communication.query.update({"created_at":now()})
        for _ in range(4):
            db.session.add(Communication(contact_id=self.mid,channel="email",purpose="acknowledgement",
                recipient="test@example.com",subject="Test",body="Test",state="accepted",created_at=now()))
        db.session.commit()
        self.assertEqual(self.post("messages",self.mid).status_code,302)
        self.assertIsNone(db.session.get(ContactMessage,self.mid))
        self.assertEqual(Communication.query.count(),0)
        self.assertEqual(DeletedAcknowledgementBudget.query.filter_by(
            recipient_key=acknowledgement_recipient_key("test@example.com")).count(),5)
        with patch("app.services.communications.smtp_send") as send:
            acknowledge("enquiries",self.enquiry)
            send.assert_not_called()
        self.assertEqual(Communication.query.one().state,"rate_limited")

    def test_cleanup_skips_unsent_acknowledgements(self):
        for state in ("not_configured", "rate_limited", "auth_failed"):
            db.session.add(Communication(contact_id=self.mid, channel="email", purpose="acknowledgement",
                recipient="test@example.com", subject="Test", body="Test", state=state, created_at=now()))
        db.session.commit()
        self.assertEqual(self.post("messages", self.mid).status_code, 302)
        self.assertEqual(DeletedAcknowledgementBudget.query.count(), 0)

    def test_pending_email_still_blocks_deletion(self):
        Communication.query.update({"state":"pending"})
        db.session.commit()
        self.assertEqual(self.post("messages",self.mid).status_code,302)
        self.assertIsNotNone(db.session.get(ContactMessage,self.mid))

    def test_open_request_cannot_be_purged(self):
        self.message.status="new"
        db.session.commit()
        self.assertEqual(self.post("messages",self.mid).status_code,302)
        self.assertIsNotNone(db.session.get(ContactMessage,self.mid))

    def test_unlinked_closed_enquiry_can_be_removed(self):
        self.assertEqual(self.post("enquiries",self.qid).status_code,302)
        self.assertIsNone(db.session.get(QuoteRequest,self.qid))
        self.assertGreater(reserve_request_reference("enquiries"),self.qid)

    def test_enquiry_removes_private_file_after_commit(self):
        with TemporaryDirectory() as folder:
            name = "a"*32+".pdf"
            path = Path(folder)/name
            path.write_bytes(b"test")
            db.session.add(EnquiryAttachment(enquiry_id=self.qid,original_name="test.pdf",
                stored_name=name,mime_type="application/pdf",file_size=4,sha256="a"*64,scan_state="scanned_clean"))
            db.session.commit()
            with patch("app.services.request_cleanup.private_root",return_value=Path(folder)):
                self.assertEqual(self.post("enquiries",self.qid).status_code,302)
            self.assertFalse(path.exists())
            self.assertEqual(EnquiryAttachment.query.count(),0)

    def test_csrf_enabled_submission_requires_real_token(self):
        from flask_wtf.csrf import CSRFProtect, generate_csrf
        app = self.ctx.app
        app.config["WTF_CSRF_ENABLED"] = True
        CSRFProtect(app)
        path = f"/admin/messages/{self.mid}/purge"
        data = {"confirmation":f"MSG-{self.mid:06d}","retention_confirmed":"yes"}
        owner = SimpleNamespace(role="owner",is_authenticated=True,is_active=True)
        with patch("app.admin.communications.current_user",owner):
            self.assertEqual(self.client.post(path,data=data).status_code,303)
            self.assertIsNotNone(db.session.get(ContactMessage,self.mid))
            with app.test_request_context():
                from flask import session
                token = generate_csrf()
                raw = session["csrf_token"]
            with self.client.session_transaction() as sess:
                sess["csrf_token"] = raw
            self.assertEqual(self.client.post(path,data={**data,"csrf_token":token}).status_code,302)
        self.assertIsNone(db.session.get(ContactMessage,self.mid))
