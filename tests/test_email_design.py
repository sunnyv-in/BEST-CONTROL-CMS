import unittest
from unittest.mock import patch
from app.services.email_design import build_email

class EmailDesignTests(unittest.TestCase):
    @patch.dict("os.environ", {"EMAIL_LOGO_URL": "https://assets.example.com/logo.png"})
    def test_plain_html_logo_and_pdf(self):
        message=build_email("sender@example.com","customer@example.com","Quotation","Hello <customer>\n\nPlease review.",reply_to="reply@example.com",attachment=("BCQ-000001.pdf",b"%PDF-test"),purpose="quotation",reference="BC-000001")
        self.assertEqual(message["Reply-To"],"reply@example.com")
        self.assertIn("Hello <customer>", message.get_body(preferencelist=("plain",)).get_content())
        html=message.get_body(preferencelist=("html",)).get_content()
        self.assertIn("Hello &lt;customer&gt;",html)
        self.assertIn("Your quotation is ready",html)
        self.assertIn("BC-000001",html)
        self.assertIn("BCQ-000001.pdf",html)
        self.assertIn("https://assets.example.com/logo.png",html)
        self.assertFalse(any(p.get_content_maintype()=="image" for p in message.walk()))
        self.assertEqual([p.get_filename() for p in message.iter_attachments()],["BCQ-000001.pdf"])
        attachment=next(p for p in message.iter_attachments() if p.get_content_type()=="application/pdf")
        self.assertEqual(attachment.get_payload(decode=True),b"%PDF-test")

    def test_acknowledgement_and_followup_branding(self):
        for purpose,title in [("acknowledgement","Thank you for contacting us"),("follow_up","An update from BEST CONTROL")]:
            msg=build_email("sender@example.com","customer@example.com","Test & subject","Hello\n\n<script>alert(1)</script>",purpose=purpose,reference="MSG-000001")
            html=msg.get_body(preferencelist=("html",)).get_content()
            self.assertIn(title,html)
            self.assertIn("Test &amp; subject",html)
            self.assertNotIn("<script>",html)
            self.assertIn("&lt;script&gt;",html)

    @patch.dict("os.environ", {"EMAIL_LOGO_URL": ""})
    def test_text_branding_and_summary_without_image_attachment(self):
        summary = {"number":"BCQ-000008","customer":"Test & Co","total":"19,617.50","valid_until":"2026-12-30"}
        body = "Hello Test,\n\nQuotation total: INR 19,617.50\nValid until: 2026-12-30\n\nPlease review."
        msg = build_email("sender@example.com","customer@example.com","Quotation",body,
                          attachment=("BCQ-000008.pdf",b"%PDF-test"),purpose="quotation",quotation_summary=summary)
        html = msg.get_body(preferencelist=("html",)).get_content()
        self.assertIn("Test &amp; Co",html)
        self.assertIn("BEST CONTROL",html)
        self.assertIn("19,617.50",html)
        self.assertEqual(html.count("19,617.50"),1)
        self.assertIn("Quotation total: INR 19,617.50",msg.get_body(preferencelist=("plain",)).get_content())
        self.assertNotIn("<img ",html)
        self.assertEqual([p.get_filename() for p in msg.iter_attachments()],["BCQ-000008.pdf"])

    def test_unsafe_logo_urls_fall_back_to_text_branding(self):
        from app.services.email_design import hosted_logo_url
        for url in ("http://example.com/logo.png","https://127.0.0.1/logo.png",
                    "https://user:pass@example.com/logo.png","https://site.local/logo.png"):
            self.assertEqual(hosted_logo_url(url),"")


    @patch.dict("os.environ", {"EMAIL_LOGO_URL":"https://assets.example.com/logo.png"})
    def test_security_email_plain_and_identifiable(self):
        msg=build_email("sender@example.com","employee@example.com","Enrollment","Test security message",purpose="security")
        self.assertEqual(msg.get_content_type(),"text/plain")
        self.assertIn("Test security message",msg.get_content())
        self.assertIsNotNone(msg["Date"])
        self.assertTrue(msg["Message-ID"].endswith("@example.com>"))
        self.assertNotIn("assets.example.com",msg.as_string())
