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
