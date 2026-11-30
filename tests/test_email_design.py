import unittest
from app.services.email_design import build_email

class EmailDesignTests(unittest.TestCase):
    def test_plain_html_logo_and_pdf(self):
        message=build_email("sender@example.com","customer@example.com","Quotation","Hello <customer>\n\nPlease review.",reply_to="reply@example.com",attachment=("BCQ-000001.pdf",b"%PDF-test"),purpose="quotation",reference="BC-000001")
        self.assertEqual(message["Reply-To"],"reply@example.com")
        self.assertIn("Hello <customer>", message.get_body(preferencelist=("plain",)).get_content())
        html=message.get_body(preferencelist=("html",)).get_content()
        self.assertIn("Hello &lt;customer&gt;",html)
        self.assertIn("Your quotation is ready",html)
        self.assertIn("BC-000001",html)
        self.assertIn("BCQ-000001.pdf",html)
        self.assertIn("cid:",html)
        self.assertTrue(any(p.get_content_type()=="image/png" and p.get_content_disposition()=="inline" for p in message.walk()))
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
