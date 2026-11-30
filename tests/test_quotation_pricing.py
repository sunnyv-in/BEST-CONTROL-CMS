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
