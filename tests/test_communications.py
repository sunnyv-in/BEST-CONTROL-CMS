"""Isolated communication service tests; never connect to a real mail server."""
import unittest
from unittest.mock import patch
from flask import Flask
from app.extensions import db
from app.models import ContactMessage, QuoteRequest, Communication
from app.services.communications import acknowledge, deliver, now, history_query


class CommunicationTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config.update(SQLALCHEMY_DATABASE_URI="sqlite:///:memory:", SQLALCHEMY_TRACK_MODIFICATIONS=False)
        db.init_app(app)
        self.ctx = app.app_context()
        self.ctx.push()
        db.create_all()
        self.contact = ContactMessage(name="Test Customer", email="test@example.com",
                                      subject="Test", message="Test request", consent_at=now(), status="new")
        self.quote = QuoteRequest(customer_name="Test Customer", email="test@example.com",
                                  phone="1234567890", enquiry_type="custom", quantity=1,
                                  status="new", consent_at=now())
        db.session.add_all([self.contact, self.quote])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    @patch("app.services.communications.mail_ready", return_value=False)
    @patch("app.services.communications.smtp_send")
    def test_unconfigured_acknowledgement_is_logged_without_sending(self, send, ready):
        acknowledge("messages", self.contact)
        entry = history_query("messages", self.contact).one()
        self.assertEqual(entry.state, "not_configured")
        self.assertIn("MSG-", entry.subject)
        send.assert_not_called()

    @patch("app.services.communications.mail_ready", return_value=True)
    @patch("app.services.communications.smtp_send", side_effect=OSError("test failure"))
    def test_smtp_failure_preserves_request(self, send, ready):
        acknowledge("enquiries", self.quote)
        self.assertEqual(history_query("enquiries", self.quote).one().state, "failed")
        self.assertEqual(db.session.get(QuoteRequest, self.quote.id).status, "new")

    @patch("app.services.communications.mail_ready", return_value=True)
    @patch("app.services.communications.smtp_send")
    def test_followup_updates_status_only_after_acceptance(self, send, ready):
        result = deliver("messages", self.contact, "follow_up", "Test reply", "Test message")
        self.assertEqual(result, "accepted")
        self.assertEqual(self.contact.status, "responded")
        entry = history_query("messages", self.contact).one()
        self.assertIsNotNone(entry.sent_at)
        send.assert_called_once_with("test@example.com", "Test reply", "Test message",
                                     attachment=None, purpose="follow_up", request_ref=f"MSG-{self.contact.id:06d}")

    @patch("app.services.communications.mail_ready", return_value=True)
    @patch("app.services.communications.smtp_send")
    def test_automatic_acknowledgements_are_limited_across_request_types(self, send, ready):
        for _ in range(5):
            acknowledge("messages", self.contact)
        acknowledge("enquiries", self.quote)
        self.assertEqual(send.call_count, 5)
        self.assertEqual(history_query("enquiries", self.quote).one().state, "rate_limited")
        self.assertEqual(Communication.query.count(), 6)


if __name__ == "__main__":
    unittest.main()
