import smtplib
import unittest
from unittest.mock import patch
from app.services.communications import smtp_send,smtp_failure_reason

class SMTPSubmissionTests(unittest.TestCase):
    @patch("app.services.communications.smtplib.SMTP")
    @patch.dict("os.environ",{"SMTP_HOST":"smtp.example.com","SMTP_PORT":"587","SMTP_USERNAME":"sender@example.com","SMTP_PASSWORD":"test-only","SMTP_FROM":"sender@example.com","SMTP_REPLY_TO":""})
    def test_explicit_recipient_and_refusal(self,smtp):
        client=smtp.return_value.__enter__.return_value
        client.send_message.return_value={}
        smtp_send("employee@example.com","Security","Test",purpose="security")
        self.assertEqual(client.send_message.call_args.kwargs,dict(from_addr="sender@example.com",to_addrs=["employee@example.com"]))
        client.send_message.return_value={"employee@example.com":(550,b"private provider response")}
        with self.assertRaises(smtplib.SMTPRecipientsRefused) as error:
            smtp_send("employee@example.com","Security","Test",purpose="security")
        self.assertNotIn("private provider response",smtp_failure_reason(error.exception))
        self.assertIn("recipient",smtp_failure_reason(error.exception))
    def test_safe_authentication_diagnostic(self):
        exc=smtplib.SMTPAuthenticationError(535,b"private provider response")
        self.assertIn("authentication",smtp_failure_reason(exc))
        self.assertNotIn("private provider response",smtp_failure_reason(exc))


class AcknowledgementRetryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict("os.environ", dict(
            SMTP_HOST="smtp.example.org", SMTP_FROM="company@example.org", SMTP_PORT="587",
            SMTP_USERNAME="", SMTP_PASSWORD="", SMTP_REPLY_TO="")))
        self.smtp = self.enterContext(patch("app.services.communications.smtplib.SMTP"))
        self.client = self.smtp.return_value.__enter__.return_value
        self.sleep = self.enterContext(patch("app.services.communications.time.sleep"))
        from flask import Flask
        self.enterContext(Flask(__name__).app_context())

    def send(self):
        smtp_send("customer@example.org", "Received", "Thank you",
                  purpose="acknowledgement", request_ref="MSG-000123")

    def test_temporary_refusal_retries_same_message(self):
        self.client.send_message.side_effect = [smtplib.SMTPDataError(451, b"temporary"), {}]
        self.send()
        calls = self.client.send_message.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].args[0]["Message-ID"], calls[1].args[0]["Message-ID"])
        self.sleep.assert_called_once()

    def test_connection_timeout_retries_before_submission(self):
        self.smtp.side_effect = [TimeoutError(), self.smtp.return_value]
        self.client.send_message.return_value = {}
        self.send()
        self.assertEqual(self.smtp.call_count, 2)
        self.client.send_message.assert_called_once()

    def test_no_duplicate_when_connection_drops_during_send(self):
        self.client.send_message.side_effect = smtplib.SMTPServerDisconnected("ambiguous")
        with self.assertRaises(smtplib.SMTPServerDisconnected):
            self.send()
        self.client.send_message.assert_called_once()
        self.sleep.assert_not_called()

    def test_permanent_rejection_is_not_retried(self):
        self.client.send_message.side_effect = smtplib.SMTPDataError(550, b"permanent")
        with self.assertRaises(smtplib.SMTPDataError):
            self.send()
        self.client.send_message.assert_called_once()

    def test_quit_failure_after_acceptance_does_not_resend(self):
        self.client.send_message.return_value = {}
        self.smtp.return_value.__exit__.side_effect = smtplib.SMTPResponseException(421, b"closing")
        self.send()
        self.client.send_message.assert_called_once()
