import unittest
from types import SimpleNamespace
from pathlib import Path
from jinja2 import Environment, DictLoader, ChoiceLoader, FileSystemLoader
from app.services.quotation_pricing import calculate
from app.services.quotation_pdf import inr

class QuoteTemplateTests(unittest.TestCase):
    def test_single_summary_for_draft_and_issued(self):
        root=Path(__file__).resolve().parents[1]/"app"/"templates"
        env=Environment(loader=ChoiceLoader([DictLoader({"admin/layout.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}{% block scripts %}{% endblock %}"}),FileSystemLoader(root)]),autoescape=True)
        env.globals["url_for"]=lambda endpoint,**kwargs: "/"+endpoint
        p=calculate([dict(description="Test",model="TEST",hsn="8504",quantity=1,unit_price="100",discount="0",gst="18")],"intra")
        p.update(customer=dict(name="Test",company="Test Co",address="",gstin=""),seller=dict(address="",gstin=""),valid_until="2026-12-30",payment_terms="",delivery_terms="",notes="")
        for status in ("draft","issued"):
            quote=SimpleNamespace(id=1,number="BCQ-000001",enquiry_id=1,payload=p,status=status,previous=None,archived_at=None)
            html=env.get_template("admin/quotations/detail.html").render(quote=quote,form=SimpleNamespace(hidden_tag=lambda:""),successor=None,mail_ready=True,format_inr=inr)
            self.assertEqual(html.count('id="quote-summary"'),1)
            self.assertEqual(html.count('data-total="total"'),1)
            self.assertNotIn("Saved quotation totals",html)
            self.assertNotIn("Live calculation (unsaved preview)",html)
            if status=="draft":
                self.assertIn('form="quote-draft-form"',html)

            self.assertIn('data-quote-trash-form',html)
            self.assertIn('data-quote-trash-trigger',html)
            self.assertIn('id="quote-trash-dialog"',html)
            self.assertIn('Keep quotation',html)
            self.assertIn('Move to Trash',html)
            self.assertNotIn("return confirm('Move this quotation",html)

            self.assertNotIn("return confirm(",html)
            self.assertIn("Back to quotations",html)
            self.assertIn("Original enquiry",html)
            self.assertIn('data-quote-action-form',html)
            if status=="draft":
                self.assertIn('data-quote-action="issue"',html)
                self.assertNotIn('data-quote-action="send"',html)
            else:
                self.assertIn('data-quote-action="send"',html)
                self.assertIn('data-quote-action="accepted"',html)
                self.assertIn('data-quote-action="revision"',html)
                self.assertIn("Supplier and customer",html)
                self.assertIn("Commercial terms",html)
