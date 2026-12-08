"""Real public form submissions, isolated SQLite, no live provider traffic."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sqlalchemy.exc import SQLAlchemyError

from app import create_app
from app.extensions import db
from app.models import Admin, Category, Communication, ContactMessage, Product, QuoteRequest
from app.services import owner_alerts as alerts
from app.services.communications import acknowledge, now
from app.services.email_design import build_email
from app.services.request_cleanup import cleanup_reason


CONFIG = dict(APP_ENV="development", PUBLIC_SITE_URL="https://cms.example.org",
              SMTP_HOST="smtp.example.org", SMTP_FROM="sender@example.org",
              OWNER_ALERT_WHATSAPP="+919876543210", WHATSAPP_PHONE_NUMBER_ID="123456789",
              WHATSAPP_API_VERSION="v25.0", WHATSAPP_ACCESS_TOKEN="fake-test-only",
              WHATSAPP_ALERT_TEMPLATE="owner_request", WHATSAPP_ALERT_LANGUAGE="en_US")
CONTACT = dict(name="Private Customer", email="visitor@example.org", subject="Private subject",
               message="Private customer message", consent="y")
QUOTE = dict(customer_name=CONTACT["name"], email=CONTACT["email"], phone="1234567890",
             contact_preference="phone", product_id="0", enquiry_type="custom", quantity="12",
             specifications="Confidential drawing details", consent="y")


class OwnerAlertsTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.dict(os.environ, CONFIG, clear=True))
        with patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///" + str(Path(folder.name)/"test.db")):
            self.app = create_app()
        self.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False, SECRET_KEY="test-only")
        self.enterContext(self.app.app_context())
        self.addCleanup(self.dispose)
        db.create_all()
        self.add_admin("owner")
        self.customer = self.enterContext(patch("app.services.communications.smtp_send"))
        self.mail = self.enterContext(patch.object(alerts, "smtp_send"))
        self.http = self.enterContext(patch.object(alerts, "HTTPSConnection"))
        self.conn = self.http.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = b'{"messages":[{"id":"wamid.test"}]}'

    def dispose(self):
        db.session.remove()
        db.engine.dispose()

    def add_admin(self, name, role="owner", verified=True, active=True):
        db.session.add(Admin(username=name, full_name=name, password_hash="unused",
                             role=role, email=name+"@example.org", is_active=active,
                             email_verified_at=now() if verified else None))
        db.session.commit()

    def drain(self):
        for channel in alerts.CHANNELS:
            alerts.drain_alerts(channel)
        db.session.expire_all()

    def states(self):
        return {x.channel: x.state for x in Communication.query.filter_by(purpose="owner_alert")}

    def test_contact_only_alerts_owner_and_keeps_acknowledgement_separate(self):
        self.add_admin("sales", role="sales")
        self.add_admin("inactive", active=False)
        self.add_admin("unverified", verified=False)
        response = self.app.test_client().post("/contact", data=CONTACT, base_url="https://untrusted.example")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.states(), {"email":"queued", "whatsapp":"queued"})
        self.drain()
        self.drain()
        self.mail.assert_called_once()
        address, subject, body = self.mail.call_args.args
        self.assertEqual(address, "owner@example.org")
        self.assertIn("MSG-000001", subject)
        self.assertIn("https://cms.example.org/admin/messages/1", body)
        self.assertNotIn("untrusted", body)
        message = build_email("sender@example.org", address, subject, body, purpose="owner_alert")
        html = message.get_body(preferencelist=("html",)).get_content()
        self.assertIn('href="https://cms.example.org/admin/messages/1"', html)
        self.assertIn("New website request", html)
        self.assertNotIn("reply directly", html)
        self.assertEqual(self.customer.call_args.args[0], CONTACT["email"])
        self.assertEqual(self.states(), {"email":"accepted", "whatsapp":"accepted"})
        self.assertEqual(ContactMessage.query.one().status, "new")
        self.http.assert_called_once_with("graph.facebook.com", timeout=8)
        method, path, data, headers = self.conn.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v25.0/123456789/messages"))
        self.assertEqual(headers["Authorization"], "Bearer fake-test-only")
        payload = json.loads(data)
        self.assertEqual(payload["to"], "919876543210")
        self.assertEqual(payload["template"]["name"], "owner_request")
        self.assertEqual([p["text"] for p in payload["template"]["components"][0]["parameters"]],
                         ["Contact message", "MSG-000001"])
        for private in ("Private", CONTACT["email"], "fake-test-only"):
            self.assertNotIn(private, data + body + subject)
        acknowledge("messages", ContactMessage.query.one())
        self.drain()
        self.assertEqual(self.customer.call_count, 2)
        self.assertEqual(self.mail.call_count, 1)
        self.assertEqual(self.conn.request.call_count, 1)

    def test_all_quote_types_and_document_request(self):
        db.session.add(Product(name="Transformer", slug="transformer",
                               category=Category(name="Control", slug="control")))
        db.session.commit()
        for number, kind in enumerate(("custom", "modified", "existing", "existing"), 1):
            data = dict(QUOTE, enquiry_type=kind, product_id="0" if kind=="custom" else "1")
            if number == 4:
                data["additional_requirements"] = "Please share the product datasheet and available technical documents."
            response = self.app.test_client().post("/request-quote", data=data)
            self.assertEqual(response.status_code, 302)
            self.drain()
            _, subject, body = self.mail.call_args.args
            self.assertIn(f"BC-{number:06d}", subject)
            self.assertIn(f"/admin/enquiries/{number}", body)
            self.assertIn("Quantity requested: 12", body)
            self.assertNotIn(QUOTE["specifications"], body + self.conn.request.call_args.args[2])
        self.assertEqual(self.mail.call_count, 4)
        self.assertEqual(self.conn.request.call_count, 4)
        self.assertEqual(QuoteRequest.query.filter_by(status="new").count(), 4)

    def test_rollback_and_rejected_forms_never_send(self):
        client = self.app.test_client()
        with patch("app.website.routes.render_template", return_value="form"), \
             patch("app.website.routes.dispatch_owner_alerts") as wake:
            client.post("/contact", data=dict(CONTACT, consent=""))
            client.post("/request-quote", data=dict(QUOTE, quantity=0))
            with patch("app.services.public_form_security.db.session.commit",
                       side_effect=[None, SQLAlchemyError("simulated rollback")]):
                client.post("/contact", data=CONTACT)
            wake.assert_not_called()
        self.drain()
        self.assertFalse(Communication.query.count())
        self.assertFalse(ContactMessage.query.count())
        self.customer.assert_not_called()
        self.mail.assert_not_called()
        self.http.assert_not_called()

    def test_missing_settings_do_not_use_public_number_or_guess_owner(self):
        self.add_admin("other")
        os.environ.update(OWNER_ALERT_WHATSAPP="", BUSINESS_WHATSAPP_NUMBER="919999999999")
        self.app.test_client().post("/contact", data=CONTACT)
        self.drain()
        self.assertEqual(self.states(), {"email":"not_configured", "whatsapp":"not_configured"})
        self.mail.assert_not_called()
        self.http.assert_not_called()
        self.customer.assert_called_once()

    def test_no_smtp_whatsapp_still_works(self):
        os.environ["SMTP_HOST"] = ""
        self.app.test_client().post("/contact", data=CONTACT)
        self.drain()
        self.assertEqual(self.states(), {"email":"not_configured", "whatsapp":"accepted"})
        self.mail.assert_not_called()
        self.customer.assert_not_called()

    def test_explicit_email_and_whatsapp_failure(self):
        os.environ["OWNER_ALERT_EMAIL"] = "alerts@example.org"
        self.response.status = 401
        self.response.read.return_value = b'{"error":"fake-test-only"}'
        self.app.test_client().post("/contact", data=CONTACT)
        with self.assertLogs(self.app.logger, "WARNING") as logs:
            self.drain()
        self.assertNotIn("fake-test-only", str(logs.output))
        self.assertEqual(self.states(), {"email":"accepted", "whatsapp":"failed"})
        self.assertEqual(self.mail.call_args.args[0], "alerts@example.org")
        self.assertEqual(ContactMessage.query.one().status, "new")

    def test_ambiguous_provider_result_is_not_retried(self):
        self.response.read.return_value = b'{}'
        self.mail.side_effect = TimeoutError("fake-test-only")
        self.app.test_client().post("/request-quote", data=QUOTE)
        with self.assertLogs(self.app.logger, "WARNING") as logs:
            self.drain()
            self.drain()
        self.assertNotIn("fake-test-only", str(logs.output))
        self.assertEqual(self.states(), {"email":"failed", "whatsapp":"failed"})
        self.mail.assert_called_once()
        self.http.assert_called_once()
        self.assertEqual(QuoteRequest.query.one().status, "new")

    def test_concurrent_workers_and_failed_email(self):
        from concurrent.futures import ThreadPoolExecutor
        self.app.config["TEST_OWNER_ALERTS"] = True
        self.mail.side_effect = OSError("offline")
        with ThreadPoolExecutor(max_workers=4) as pool, patch.object(alerts, "_workers", pool):
            self.assertEqual(self.app.test_client().post("/contact", data=CONTACT).status_code, 302)
            alerts.dispatch_owner_alerts()
        self.assertEqual(self.states(), {"email":"failed", "whatsapp":"accepted"})
        self.mail.assert_called_once()
        self.http.assert_called_once()
        self.customer.assert_called_once()

    def test_cli_is_read_only_until_drain_requested(self):
        self.app.test_client().post("/contact", data=CONTACT)
        runner = self.app.test_cli_runner()
        result = runner.invoke(args=["owner-alerts"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("WhatsApp: configured", result.output)
        for value in ("fake-test-only", "919876543210", "@example.org"):
            self.assertNotIn(value, result.output)
        self.mail.assert_not_called()
        self.http.assert_not_called()
        result = runner.invoke(args=["owner-alerts", "--drain"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("whatsapp accepted: 1", result.output)
        self.mail.assert_called_once()
        self.http.assert_called_once()

    def test_queued_alert_blocks_cleanup_until_processed(self):
        self.app.test_client().post("/contact", data=CONTACT)
        record = ContactMessage.query.one()
        record.status = "closed"
        db.session.commit()
        self.assertIn("queued", cleanup_reason("messages", record))
        self.drain()
        self.assertIsNone(cleanup_reason("messages", record))

    def test_invalid_settings_and_no_public_domain(self):
        self.app.config["PUBLIC_SITE_URL"] = ""
        os.environ.update(WHATSAPP_API_VERSION="v25.0/redirect", OWNER_ALERT_EMAIL="invalid")
        self.app.test_client().post("/contact", data=CONTACT)
        self.drain()
        self.assertEqual(self.states(), {"email":"not_configured", "whatsapp":"not_configured"})
        entry = Communication.query.filter_by(purpose="owner_alert", channel="email").one()
        self.assertIn("search for the reference", entry.body)
        self.assertNotIn("http", entry.body)
        self.http.assert_not_called()
        self.mail.assert_not_called()

    def test_customer_limit_does_not_suppress_owner_alerts(self):
        for _ in range(6):
            response = self.app.test_client().post("/contact", data=CONTACT)
            self.assertEqual(response.status_code, 302)
        self.drain()
        self.assertEqual(self.customer.call_count, 5)
        self.assertEqual(self.mail.call_count, 6)
        self.assertEqual(self.conn.request.call_count, 6)
