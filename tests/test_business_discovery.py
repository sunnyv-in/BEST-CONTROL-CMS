import re
import unittest
from html import unescape
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from app.services.business_discovery import locations, organization_data, map_directions, map_search, image_crawl_rules

JAITPUR = "J-432/B, Arpan Vihar Colony, Gali No. 22, Jaitpur Extension Part 1, Badarpur, New Delhi – 110044, Delhi, India."
ENTRANCE = "28.5051849,77.3324292"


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
        address="Plot 27, Industrial Lane, Badarpur, New Delhi – 110044, Delhi, India."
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

    def test_customer_gate_preserves_postal_address_and_exact_coordinates(self):
        alternate = JAITPUR.upper().replace(", ", "\n").replace("J-432", "J‑432")
        company = SimpleNamespace(office_address=JAITPUR, factory_address=alternate)
        place, = locations(company)
        self.assertEqual(place["label"], "Office & Factory")
        self.assertEqual(place["address"], JAITPUR)
        self.assertEqual(place["short_address"], "Badarpur, New Delhi – 110044, Delhi, India.")
        self.assertEqual(parse_qs(urlsplit(place["directions"]).query),
                         {"api": ["1"], "destination": [ENTRANCE]})
        self.assertEqual(parse_qs(urlsplit(place["map_url"]).query),
                         {"api": ["1"], "query": [ENTRANCE]})
        schema = organization_data(company, "https://example.com")
        self.assertEqual(schema["address"]["streetAddress"], JAITPUR)
        self.assertEqual(schema["location"][0]["hasMap"], place["map_url"])
        self.assertEqual(schema["location"][0]["geo"],
                         {"@type": "GeoCoordinates", "latitude": 28.5051849, "longitude": 77.3324292})

    def test_other_addresses_do_not_inherit_the_gate(self):
        for before, after in (("J-432/B", "J-432/B-2"), ("J-432/B", "J-433/B"),
                              ("No. 22", "No. 23"), ("No. 22", "No-23"), ("110044", "110001"),
                              ("Jaitpur", "Another town")):
            other = JAITPUR.replace(before, after)
            with self.subTest(address=other):
                company = SimpleNamespace(office_address=other, factory_address=JAITPUR)
                office, factory = locations(company)
                self.assertEqual(parse_qs(urlsplit(office["directions"]).query)["destination"], [other])
                self.assertEqual(parse_qs(urlsplit(factory["directions"]).query)["destination"], [ENTRANCE])
                self.assertNotIn("geo", organization_data(company, "https://example.com")["location"][0])

    def test_public_maps_links_target_the_same_gate_on_every_page(self):
        from app import create_app
        from app.extensions import db
        from app.models.company_settings import CompanySettings

        with patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"):
            app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="test-only")
        self.enterContext(app.app_context())
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)
        db.create_all()
        db.session.add(CompanySettings(id=1, office_address=JAITPUR, factory_address=JAITPUR))
        db.session.commit()
        client = app.test_client()
        for route in ("/", "/about", "/contact", "/products"):
            with self.subTest(route=route):
                response = client.get(route)
                self.assertEqual(response.status_code, 200)
                html = response.get_data(as_text=True)
                links = re.findall(r'href="(https://www[.]google[.]com/maps/[^"]+)"', html)
                self.assertTrue(links)
                for link in links:
                    url = urlsplit(unescape(link))
                    key = "destination" if url.path == "/maps/dir/" else "query"
                    self.assertEqual(parse_qs(url.query), {"api": ["1"], key: [ENTRANCE]})
                if route in ("/about", "/contact"):
                    self.assertEqual(html.count("Get directions"), 1)
                    self.assertIn("View entrance pin", html)

    def test_crawl_rules_are_specific_and_safe(self):
        result=image_crawl_rules([("products","approved.png"),("products","approved.png"),("industries","machine.jpg"),("documents","secret.pdf"),("products","../private.png"),("products","bad\nAllow:.png")])
        self.assertEqual(result,"Allow: /static/uploads/products/approved.png$\nAllow: /static/uploads/industries/machine.jpg$\n")

    def test_identical_office_and_factory_are_combined(self):
        company=SimpleNamespace(office_address="Plot 2, India",factory_address="  Plot 2, India  ")
        places=locations(company)
        self.assertEqual(len(places),1)
        self.assertEqual(places[0]["label"],"Office & Factory")
        self.assertEqual(places[0]["address"],"Plot 2, India")
