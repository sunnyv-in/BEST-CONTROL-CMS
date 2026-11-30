import unittest
import re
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

    def test_typical_two_item_quote_fits_one_page(self):
        payload=calculate([
            dict(description="TEST - 230V to 24V AC Control Transformer, 30VA",model="TEST-BC3024",hsn="8504",quantity=100,unit_price="250",discount="5",gst="18"),
            dict(description="TEST - 230V to 12V AC Transformer, 50VA",model="TEST-BC5012",hsn="8504",quantity=50,unit_price="400",discount="10",gst="18"),
        ],"intra")
        payload.update(
            seller=dict(address="TEST - Industrial Area, New Delhi, Delhi, India",gstin="TEST-ONLY"),
            customer=dict(name="Test customer",company="TEST - Apex Automation Pvt. Ltd.",address="TEST - Okhla Industrial Area, New Delhi, Delhi, India",email="test@example.com",phone="+91 0000000000"),
            valid_until="2026-12-30",
            payment_terms="50% advance with purchase order and remaining 50% before dispatch.",
            delivery_terms="Dispatch within 15-20 working days after receipt of confirmed purchase order, advance payment and technical approval. Transportation charges are excluded.",
            notes="TEST QUOTATION - NOT A VALID COMMERCIAL OFFER.\n\n1. Sample approval is required before bulk production.\n2. Sample warranty: 12 months against manufacturing defects.\n3. Final technical specifications are subject to mutual approval.\n4. Prices are valid for the quantities mentioned.\n5. Packaging and transportation charges are excluded.",
        )
        quote=SimpleNamespace(number="BCQ-000003",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        data=quotation_pdf(quote)
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b",data)),1)
        self.assertEqual(payload["total"],"49265.00")

    def test_hsn_has_dedicated_pdf_column(self):
        from unittest.mock import patch
        from reportlab.platypus import Table
        payload=calculate([dict(description="Test transformer",model="TEST-001",hsn="85043100",quantity=1,unit_price="100",discount="0",gst="18")],"intra")
        payload.update(seller=dict(address="Test"),customer=dict(name="Test"),valid_until="2026-12-30")
        quote=SimpleNamespace(number="BCQ-000006",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        with patch("app.services.quotation_pdf.Table", wraps=Table) as table:
            quotation_pdf(quote)
        pricing = next(call.args[0] for call in table.call_args_list if len(call.args[0][0]) == 9)
        self.assertEqual(pricing[0][2].getPlainText(),"HSN code")
        self.assertEqual(pricing[1][2].getPlainText(),"85043100")
        self.assertNotIn("85043100",pricing[1][1].getPlainText())

    def test_indian_currency_formatting(self):
        from app.services.quotation_pdf import inr
        self.assertEqual(inr("1234567.89"),"12,34,567.89")
        self.assertEqual(inr("49265.00"),"49,265.00")

    def test_pricing_headers_align_with_values(self):
        from unittest.mock import patch
        from reportlab.platypus import Table
        from reportlab.lib.enums import TA_RIGHT, TA_CENTER
        payload=calculate([dict(description="Test",hsn="8504",quantity=1,unit_price="100",discount="0",gst="18")],"intra")
        payload.update(seller=dict(address="Test"),customer=dict(name="Test"),valid_until="2026-12-30")
        quote=SimpleNamespace(number="BCQ-000001",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        with patch("app.services.quotation_pdf.Table", wraps=Table) as table:
            quotation_pdf(quote)
        rows=next(c.args[0] for c in table.call_args_list if len(c.args[0][0])==9)
        for i in (0,2,3,4,5,6,7,8):
            expected=TA_CENTER if i in (0,2) else TA_RIGHT
            self.assertEqual(rows[0][i].style.alignment,expected)
            self.assertEqual(rows[1][i].style.alignment,expected)

    def test_price_notice_is_snapshot_not_retroactive(self):
        from app.services.quotation_terms import MARKET_PRICE_NOTICE, price_notice
        self.assertEqual(price_notice({}, "draft"), MARKET_PRICE_NOTICE)
        self.assertEqual(price_notice({}, "issued"), "")
        self.assertEqual(price_notice({"market_price_notice":"Original terms"}, "issued"), "Original terms")

    def test_long_commercial_terms_flow_on_a4(self):
        from app.services.quotation_terms import MARKET_PRICE_NOTICE
        payload=calculate([dict(description="Long model "*30,hsn="85043100",quantity=1,unit_price="100",discount="0",gst="18")],"intra")
        payload.update(seller=dict(address="Test"),customer=dict(name="Test"),valid_until="2026-12-30",
                       payment_terms="Payment conditions "*95,delivery_terms="Delivery conditions "*95,
                       notes="\n".join(f"{i}. Conditions apply to the agreed specifications." for i in range(1,40)),
                       market_price_notice=MARKET_PRICE_NOTICE)
        quote=SimpleNamespace(number="BCQ-000001",enquiry_id=1,status="draft",issued_at=None,payload=payload)
        data=quotation_pdf(quote)
        self.assertGreater(len(re.findall(rb"/Type\s*/Page\b",data)),1)

    def test_section_order_and_warning_preserve_issued_terms(self):
        from unittest.mock import patch
        from app.services.quotation_terms import MARKET_PRICE_NOTICE, price_notice
        from reportlab.platypus import Table
        payload=calculate([dict(description="Test",quantity=1,unit_price="100",discount="0",gst="18")],"inter")
        payload.update(seller=dict(address="Test"),customer=dict(name="Test"),valid_until="2026-12-30",
                       payment_terms="Advance",market_price_notice="Original agreed terms")
        quote=SimpleNamespace(number="BCQ-000008",enquiry_id=1,status="issued",issued_at=None,payload=payload)
        with patch("app.services.quotation_pdf.Table", wraps=Table) as table:
            quotation_pdf(quote)
        headings=[call.args[0][0][0].getPlainText() for call in table.call_args_list
                  if hasattr(call.args[0][0][0],"getPlainText")]
        self.assertLess(headings.index("#"),headings.index("FINANCIAL SUMMARY (INR)"))
        self.assertLess(headings.index("FINANCIAL SUMMARY (INR)"),headings.index("COMMERCIAL TERMS"))
        self.assertLess(headings.index("COMMERCIAL TERMS"),headings.index("PRICE VALIDITY / MARKET CONDITIONS"))
        self.assertEqual(price_notice(payload,"issued"),"Original agreed terms")
        self.assertEqual(price_notice(payload,"draft"),MARKET_PRICE_NOTICE)
