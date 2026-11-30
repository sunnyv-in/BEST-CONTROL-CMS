import unittest
from types import SimpleNamespace
from app.services.quotation_pricing import calculate
from app.services.quotation_pdf import quotation_pdf, LOGO

class QuotePdfTests(unittest.TestCase):
    def test_logo_exists(self):
        self.assertTrue(LOGO.is_file())

    def test_draft_and_issued_pdf_render(self):
        payload=calculate([dict(description="Control transformer",model="TEST-BC3024",hsn="8504",quantity=100,unit_price="250",discount="5",gst="18")],"intra")
        payload.update(seller=dict(address="Test supplier"),customer=dict(name="Test customer",email="test@example.com"),
                       valid_until="2026-12-30",payment_terms="50% advance",delivery_terms="15 working days",notes="TEST ONLY")
        quote=SimpleNamespace(number="BCQ-000001",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        data=quotation_pdf(quote)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertIn(b"/Subtype /Image",data)
        quote.status="issued"
        self.assertTrue(quotation_pdf(quote).startswith(b"%PDF-"))

    def test_long_quote_renders_multiple_items(self):
        items=[dict(description="Control transformer & winding specification "+("detail "*40),quantity=1,unit_price="100",discount="0",gst="18") for _ in range(30)]
        payload=calculate(items,"inter")
        payload.update(seller=dict(address="Test supplier"),customer=dict(name="Test customer"),valid_until="2026-12-30",
                       payment_terms="Test terms",delivery_terms="Test delivery",notes="TEST ONLY")
        quote=SimpleNamespace(number="BCQ-000002",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        self.assertTrue(quotation_pdf(quote).startswith(b"%PDF-"))
