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
        # Keep OS variables such as SYSTEMROOT for the Windows certificate store.
        # Isolate the CMS settings even when a developer has real credentials.
        self.enterContext(patch.dict(os.environ))
        for key in list(os.environ):
            if key.startswith(("SMTP_", "WHATSAPP_", "OWNER_ALERT_", "BUSINESS_WHATSAPP_")):
                del os.environ[key]
        os.environ.update(CONFIG)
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

    def test_sign_in_check_uses_gmail_tls_and_never_sends(self):
        os.environ.update(SMTP_HOST="smtp.gmail.com", SMTP_USERNAME="sender@example.org",
                          SMTP_PASSWORD="abcd efgh ijkl mnop", SMTP_PORT="587")
        with patch("app.services.communications.smtplib.SMTP") as smtp:
            client = smtp.return_value.__enter__.return_value
            result = self.app.test_cli_runner().invoke(args=["owner-alerts", "--check-smtp"])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn("sign-in succeeded", result.output)
            client.starttls.assert_called_once()
            client.login.assert_called_once_with("sender@example.org", "abcdefghijklmnop")
            client.send_message.assert_not_called()
            self.assertNotIn("abcd", result.output)
            self.assertNotIn("@example.org", result.output)
        self.http.assert_not_called()

    def test_rejected_sign_in_is_actionable_and_redacted(self):
        import smtplib
        os.environ.update(SMTP_HOST="smtp.gmail.com", SMTP_PORT="465", SMTP_PASSWORD="secret")
        with patch("app.services.communications.smtplib.SMTP_SSL") as smtp:
            client = smtp.return_value.__enter__.return_value
            client.login.side_effect = smtplib.SMTPAuthenticationError(535, b"private server detail")
            result = self.app.test_cli_runner().invoke(args=["owner-alerts", "--check-smtp"])
            self.assertNotEqual(result.exit_code, 0)
            self.assertIn("authentication rejected", result.output)
            self.assertNotIn("private server detail", result.output)
            self.assertNotIn("secret", result.output)
            client.send_message.assert_not_called()

    def test_missing_gmail_password_or_bad_reply_address_cannot_pass_settings_check(self):
        from app.services.communications import mail_ready
        os.environ.update(SMTP_HOST="smtp.gmail.com", SMTP_PASSWORD="")
        self.assertFalse(mail_ready())
        os.environ.update(SMTP_PASSWORD="test", SMTP_REPLY_TO="invalid")
        self.assertFalse(mail_ready())
        os.environ.update(SMTP_REPLY_TO="", SMTP_PORT="99999")
        self.assertFalse(mail_ready())

    def test_rejected_logins_do_not_exhaust_allowance_and_whatsapp_is_independent(self):
        import smtplib
        failure = smtplib.SMTPAuthenticationError(535, b"private server detail")
        self.customer.side_effect = self.mail.side_effect = failure
        with self.assertLogs(self.app.logger, "WARNING") as logs:
            for _ in range(5):
                self.app.test_client().post("/contact", data=CONTACT)
            self.drain()
        self.assertNotIn("private server detail", str(logs.output))
        result = self.app.test_cli_runner().invoke(args=["owner-alerts"])
        self.assertIn("Latest MSG-000005", result.output)
        self.assertIn("Customer email: auth_failed", result.output)
        self.assertIn("Owner email: auth_failed", result.output)
        self.assertIn("Owner WhatsApp: accepted", result.output)
        self.customer.side_effect = self.mail.side_effect = None
        self.app.test_client().post("/request-quote", data=QUOTE)
        self.drain()
        self.assertEqual(self.customer.call_count, 6)
        self.assertEqual(self.mail.call_count, 6)
        self.assertEqual(Communication.query.filter_by(quote_id=1, state="accepted").count(), 3)

    def test_crash_after_save_recovery_sends_each_queued_message_once(self):
        with patch("app.website.routes.acknowledge"), patch("app.website.routes.dispatch_owner_alerts"):
            self.app.test_client().post("/contact", data=CONTACT)
        self.assertEqual(Communication.query.filter_by(state="queued").count(), 3)
        runner = self.app.test_cli_runner()
        for _ in range(2):
            result = runner.invoke(args=["owner-alerts", "--drain"])
            self.assertEqual(result.exit_code, 0, result.output)
        self.customer.assert_called_once()
        self.mail.assert_called_once()
        self.http.assert_called_once()
        self.assertEqual(self.customer.call_args.args[0], CONTACT["email"])
        self.assertEqual(self.mail.call_args.args[0], "owner@example.org")

    def test_formatted_owner_number_routes_to_private_recipient(self):
        os.environ["OWNER_ALERT_WHATSAPP"] = "+91 (98765) 43210"
        self.app.test_client().post("/contact", data=CONTACT)
        self.drain()
        self.assertEqual(json.loads(self.conn.request.call_args.args[2])["to"], "919876543210")

    def test_local_setup_persists_owner_and_tests_both_mailboxes(self):
        from dotenv import dotenv_values
        with TemporaryDirectory() as folder, patch.object(self.app, "root_path", str(Path(folder) / "app")):
            env = Path(folder) / ".env"
            env.write_text("SECRET_KEY=keep-me\nOWNER_ALERT_EMAIL=old@example.org\n", encoding="utf-8")
            runner = self.app.test_cli_runner()
            result = runner.invoke(args=["setup-owner-alerts", "--email", "business@example.org",
                                         "--test-customer", "personal@example.org"])
            self.assertEqual(result.exit_code, 0, result.output)
            self.assertEqual(dotenv_values(env)["OWNER_ALERT_EMAIL"], "business@example.org")
            self.assertEqual(dotenv_values(env)["SECRET_KEY"], "keep-me")
            self.assertEqual([c.args[0] for c in self.customer.call_args_list],
                             ["personal@example.org", "business@example.org"])
            self.assertEqual([c.kwargs["purpose"] for c in self.customer.call_args_list],
                             ["acknowledgement", "owner_alert"])
            self.assertEqual(len(set(c.kwargs["request_ref"] for c in self.customer.call_args_list)), 1)
            self.assertNotIn("@example.org", result.output)
            self.assertNotIn("keep-me", result.output)
            self.assertEqual(Communication.query.count(), 0)
            self.http.assert_not_called()
            self.app.test_client().post("/contact", data=CONTACT)
            self.drain()
            self.assertEqual(self.mail.call_args.args[0], "business@example.org")

    def test_invalid_test_address_leaves_settings_unchanged(self):
        with TemporaryDirectory() as folder, patch.object(self.app, "root_path", str(Path(folder) / "app")):
            result = self.app.test_cli_runner().invoke(args=[
                "setup-owner-alerts", "--email", "owner@example.org", "--test-customer", "bad-address"])
            self.assertNotEqual(result.exit_code, 0)
            self.assertFalse((Path(folder) / ".env").exists())
            self.customer.assert_not_called()

    def test_customer_email_is_submitted_before_owner_workers_even_start(self):
        events = []
        self.customer.side_effect = lambda recipient, *a, **kw: events.append((recipient, kw["request_ref"]))
        with patch("app.website.routes.dispatch_owner_alerts", side_effect=lambda: events.append("owner")):
            client = self.app.test_client()
            self.assertEqual(client.post("/contact", data=CONTACT).status_code, 302)
            self.assertEqual(client.post("/request-quote", data=QUOTE).status_code, 302)
        self.assertEqual(events, [(CONTACT["email"], "MSG-000001"), "owner",
                                  (QUOTE["email"], "BC-000001"), "owner"])
        self.assertEqual(Communication.query.filter_by(purpose="acknowledgement",
                                                       state="accepted", admin_id=None).count(), 2)

    def test_manual_action_cannot_duplicate_active_customer_email(self):
        with patch("app.website.routes.acknowledge"):
            self.app.test_client().post("/contact", data=CONTACT)
        record = ContactMessage.query.one()
        entry = Communication.query.filter_by(purpose="acknowledgement").one()
        for state in ("queued", "pending"):
            entry.state = state
            db.session.commit()
            self.assertEqual(acknowledge("messages", record, admin_id=1), state)
        self.customer.assert_not_called()
        self.assertEqual(Communication.query.filter_by(purpose="acknowledgement").count(), 1)

    def test_automatic_result_remains_visible_after_manual_send(self):
        self.customer.side_effect = TimeoutError("simulated failure")
        with self.assertLogs(self.app.logger, "WARNING"):
            self.app.test_client().post("/contact", data=CONTACT)
        self.customer.side_effect = None
        acknowledge("messages", ContactMessage.query.one(), admin_id=Admin.query.one().id)
        output = self.app.test_cli_runner().invoke(args=["owner-alerts"]).output
        self.assertIn("Customer email: failed", output)
        self.assertIn("Latest manual acknowledgement: accepted", output)

    def test_history_by_reference_includes_first_result_and_is_read_only(self):
        self.app.test_client().post("/contact", data=CONTACT)
        acknowledge("messages", ContactMessage.query.one(), admin_id=Admin.query.one().id)
        self.app.test_client().post("/request-quote", data=QUOTE)
        self.customer.reset_mock()
        runner = self.app.test_cli_runner()
        result = runner.invoke(args=["owner-alerts", "--reference", "MSG-000001"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("First attempt", result.output)
        self.assertIn("Manual resend", result.output)
        self.assertEqual(result.output.count("Accepted by mail server at"), 2)
        self.assertNotIn("@example.org", result.output)
        self.assertNotIn("BC-000001", result.output)
        self.assertNotEqual(runner.invoke(args=["owner-alerts", "--reference", "bad"]).exit_code, 0)
        self.assertNotEqual(runner.invoke(args=["owner-alerts", "--reference", "BC-000001", "--drain"]).exit_code, 0)
        self.customer.assert_not_called()
        self.mail.assert_not_called()
        self.http.assert_not_called()

    def test_auto_receipt_does_not_relay_user_links_or_fetch_remote_content(self):
        os.environ["EMAIL_LOGO_URL"] = "https://assets.example.org/logo.png"
        for path, data, name_key in (("/contact", CONTACT, "name"),
                                     ("/request-quote", QUOTE, "customer_name")):
            form = {**data, name_key: "Visit https://untrusted.example.org"}
            response = self.app.test_client().post(path, data=form)
            self.assertEqual(response.status_code, 302)
            recipient, subject, body = self.customer.call_args.args
            ref = self.customer.call_args.kwargs["request_ref"]
            msg = build_email("sender@example.org", recipient, subject, body,
                              purpose="acknowledgement", reference=ref)
            self.assertEqual(msg["Auto-Submitted"], "auto-generated")
            for subtype in ("plain", "html"):
                content = msg.get_body((subtype,)).get_content()
                self.assertIn(ref, content)
                self.assertNotIn("https://", content)
                self.assertNotIn("<img", content)
                self.assertNotIn("WE KNIT THE POWER", content)
            self.assertFalse(list(msg.iter_attachments()))
