import unittest
from app.services.quotation_pricing import calculate

class PricingTests(unittest.TestCase):
    def item(self, **kwargs):
        return dict(description="Transformer", quantity=2, unit_price="100", discount="10", gst="18", **kwargs)
    def test_intra(self):
        result=calculate([self.item()], "intra")
        self.assertEqual(result["taxable_total"],"180.00")
        self.assertEqual(result["cgst"],"16.20")
        self.assertEqual(result["sgst"],"16.20")
        self.assertEqual(result["total"],"212.40")
    def test_inter(self):
        result=calculate([self.item()], "inter")
        self.assertEqual(result["igst"],"32.40")
        self.assertEqual(result["total"],"212.40")
    def test_no_tax(self):
        self.assertEqual(calculate([self.item()],"none")["total"],"180.00")
    def test_invalid(self):
        for value in ("NaN","Infinity","-1","100000001"):
            with self.assertRaises(ValueError):
                calculate([dict(self.item(),unit_price=value)],"inter")

    def test_no_tax_preserves_entered_rate_for_later_selection(self):
        result=calculate([self.item()],"none")
        self.assertEqual(result["items"][0]["gst"],"0.00")
        self.assertEqual(result["items"][0]["gst_rate"],"18.00")
        self.assertEqual(calculate(result["items"],"intra")["total"],"212.40")

    def test_sample_two_line_totals(self):
        items=[dict(self.item(),quantity=100,unit_price="250",discount="5"),
               dict(self.item(),quantity=50,unit_price="400",discount="10")]
        result=calculate(items,"intra")
        self.assertEqual(result["subtotal"],"45000.00")
        self.assertEqual(result["discount_total"],"3250.00")
        self.assertEqual(result["cgst"],"3757.50")
        self.assertEqual(result["sgst"],"3757.50")
        self.assertEqual(result["total"],"49265.00")
        self.assertEqual(calculate(items,"inter")["igst"],"7515.00")
        self.assertEqual(calculate(items,"none")["total"],"41750.00")
