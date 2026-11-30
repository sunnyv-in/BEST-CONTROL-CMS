import unittest
from types import SimpleNamespace
from urllib.parse import urlsplit, parse_qs
from app.services.business_discovery import locations, organization_data, map_directions, map_search, image_crawl_rules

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

    def test_short_footer_and_full_map_destination(self):
        address="J-432/B, Arpan Vihar Colony, Gali No. 22, Jaitpur Extension Part 1, Badarpur, New Delhi – 110044, Delhi, India."
        company=SimpleNamespace(office_address=address,factory_address=None)
        place=locations(company)[0]
        self.assertEqual(place["address"],address)
        self.assertEqual(place["short_address"],"Badarpur, New Delhi – 110044, Delhi, India.")
        self.assertEqual(parse_qs(urlsplit(place["map_url"]).query)["query"],[address])
        self.assertEqual(parse_qs(urlsplit(place["directions"]).query)["destination"],[address])
        self.assertEqual(urlsplit(place["map_url"]).hostname,"www.google.com")
        self.assertIsNone(map_search(" "))
        company.office_address="New address, India"
        updated=locations(company)[0]
        self.assertEqual(updated["short_address"],"New address, India")
        self.assertEqual(parse_qs(urlsplit(updated["map_url"]).query)["query"],[company.office_address])

    def test_crawl_rules_are_specific_and_safe(self):
        result=image_crawl_rules([("products","approved.png"),("products","approved.png"),("industries","machine.jpg"),("documents","secret.pdf"),("products","../private.png"),("products","bad\nAllow:.png")])
        self.assertEqual(result,"Allow: /static/uploads/products/approved.png$\nAllow: /static/uploads/industries/machine.jpg$\n")

    def test_identical_office_and_factory_are_combined(self):
        company=SimpleNamespace(office_address="Plot 2, India",factory_address="  Plot 2, India  ")
        places=locations(company)
        self.assertEqual(len(places),1)
        self.assertEqual(places[0]["label"],"Office & Factory")
        self.assertEqual(places[0]["address"],"Plot 2, India")
