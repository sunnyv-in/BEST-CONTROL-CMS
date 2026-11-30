import unittest
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs
from app.services.business_discovery import locations, organization_data, map_directions, image_crawl_rules

class BusinessDiscoveryTests(unittest.TestCase):
    def test_no_invented_locations(self):
        self.assertEqual(locations(None),[])
        self.assertIsNone(map_directions(" "))
        schema=organization_data(None,"https://example.com")
        self.assertNotIn("address",schema)
        self.assertNotIn("location",schema)

    def test_public_addresses_and_encoded_directions(self):
        company=SimpleNamespace(office_address="Plot 2, A & B, India",factory_address="Factory, India",sales_phone="+91 1234567890",sales_email="sales@example.com")
        places=locations(company)
        self.assertEqual(len(places),2)
        url=urlsplit(places[0]["directions"])
        self.assertEqual(url.hostname,"www.google.com")
        self.assertEqual(parse_qs(url.query)["destination"],[company.office_address])
        schema=organization_data(company,"https://example.com")
        self.assertEqual(schema["address"]["streetAddress"],company.office_address)
        self.assertEqual(schema["location"][1]["address"]["streetAddress"],company.factory_address)
        self.assertEqual(schema["telephone"],company.sales_phone)

    def test_crawl_rules_are_specific_and_safe(self):
        result=image_crawl_rules([("products","approved.png"),("products","approved.png"),("industries","machine.jpg"),("documents","secret.pdf"),("products","../private.png"),("products","bad\nAllow:.png")])
        self.assertEqual(result,"Allow: /static/uploads/products/approved.png$\nAllow: /static/uploads/industries/machine.jpg$\n")
