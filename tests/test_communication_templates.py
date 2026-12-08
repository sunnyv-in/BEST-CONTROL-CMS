"""Presentation regression coverage: both request kinds and private attachments."""
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, DictLoader, ChoiceLoader, FileSystemLoader
from markupsafe import Markup

class CommunicationTemplateTests(unittest.TestCase):
    def setUp(self):
        root=Path(__file__).resolve().parents[1]/"app"/"templates"
        self.env=Environment(loader=ChoiceLoader([DictLoader({"admin/layout.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}"}),FileSystemLoader(root)]),autoescape=True)
        self.env.globals["url_for"]=lambda endpoint,**kwargs: "/"+endpoint
        self.env.globals["can_admin"]=lambda endpoint: False
        self.record=SimpleNamespace(id=3,customer_name="Test <customer>",company_name="Test company",name="Test contact",company="Test company",subject="Question",message="Message <script>",created_at=datetime(2026,11,30),status="responded",email="test@example.com",phone="+911234567890",contact_preference="email",consent_at=datetime(2026,11,30),admin_notes="Private",product=None,enquiry_type="custom",quantity=100,application="Panel",specifications="Input 230V",additional_requirements=None)
        self.file=SimpleNamespace(id=1,original_name="drawing <test>.pdf",file_size=1024,mime_type="application/pdf",scan_state="dev_unscanned")
        self.entry=SimpleNamespace(id=1,channel="whatsapp",purpose="follow_up",state="prepared",created_at=datetime(2026,11,30),recipient="test",subject="Test",body="Hello")

    def render(self,kind="enquiries",production=False,mail=True,files=None):
        return self.env.get_template("admin/communications/detail.html").render(
            kind=kind,record=self.record,reference="BC-000003" if kind=="enquiries" else "MSG-000003",
            statuses=("new","read","in_progress","responded","closed"),
            form=SimpleNamespace(hidden_tag=lambda:Markup('<input type="hidden" name="csrf_token" value="test">')),
            mail_ready=mail,history=[self.entry],attachments=[self.file] if files is None else files,
            production_uploads=production)

    def test_enquiry_layout_and_actions(self):
        html=self.render()
        for item in ("Back to quotation enquiries","Customer requirements","Technical attachments","Customer details","Manage request","Reply to customer","Communication history","Create commercial quotation","View quotations","drawing &lt;test&gt;.pdf","/admin.enquiry_attachment_download",'/admin.new_commercial_quote','/admin.update_enquiry','/admin.communication_reply','/admin.confirm_whatsapp','name="csrf_token"','value="email"','value="whatsapp"','value="acknowledge"'):
            self.assertIn(item,html)
        self.assertNotIn("Test <customer>",html)

    def test_production_blocks_unscanned_file_link(self):
        html=self.render(production=True)
        self.assertIn("Blocked · scan required",html)
        self.assertNotIn("/admin.enquiry_attachment_download",html)
        self.file.scan_state="scanned_clean"
        self.assertIn("/admin.enquiry_attachment_download",self.render(production=True))

    def test_contact_message_has_no_quotation_actions_or_attachments(self):
        html=self.render(kind="messages",mail=False)
        self.assertIn("Back to contact messages",html)
        self.assertIn("Message &lt;script&gt;",html)
        self.assertIn("/admin.update_contact_message",html)
        self.assertNotIn("Technical attachments",html)
        self.assertNotIn("/admin.new_commercial_quote",html)
        self.assertIn('value="email" disabled',html)

    def test_empty_attachment_state(self):
        self.assertIn("No technical files were submitted",self.render(files=[]))

    def test_cleanup_form_supplies_exact_reference_and_requires_approval(self):
        self.env.globals["can_admin"]=lambda endpoint: True
        html=self.render(kind="messages")
        self.assertIn('name="confirmation" value="MSG-000003"',html)
        self.assertIn('name="retention_confirmed" value="yes" required',html)
        self.assertIn('/admin.communication_purge',html)

    def test_accepted_automatic_acknowledgement_is_not_a_manual_task(self):
        self.entry.channel = "email"
        self.entry.purpose = "acknowledgement"
        self.entry.admin_id = None
        self.entry.state = "accepted"
        html = self.render(kind="messages")
        self.assertIn("No manual send is needed", html)
        self.assertIn("Resend acknowledgement", html)
        self.assertNotIn("> Send acknowledgement", html)
        self.entry.state = "queued"
        self.assertNotIn('value="acknowledge"', self.render())
        self.entry.state = "pending"
        self.assertNotIn('value="acknowledge"', self.render())
