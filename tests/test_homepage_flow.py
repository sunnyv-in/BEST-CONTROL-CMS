"""Homepage section order and product carousel markup regression checks."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, FileSystemLoader, DictLoader, ChoiceLoader
from app.services.website_settings import DEFAULTS

class HomepageFlowTests(unittest.TestCase):
    def test_product_card_only_displays_available_ratings(self):
        root = Path(__file__).resolve().parents[1] / "app/templates"
        env = Environment(loader=FileSystemLoader(root), autoescape=True)
        env.globals["url_for"] = lambda endpoint, **kwargs: "/" + endpoint
        card = env.get_template("components/product_card.html").module.product_card
        item = SimpleNamespace(name="Control transformer", slug="control", gallery=[],
                               model_number="BC-01", power_rating="100 VA", voltage="24 V", frequency=None)
        html = card(item)
        self.assertIn("<span>100 VA</span>", html)
        self.assertIn("<span>24 V</span>", html)
        self.assertNotIn("None", html)
        item.voltage = item.power_rating = None
        self.assertNotIn("card-ratings", card(item))

    def test_separate_product_range_and_section_order(self):
        root=Path(__file__).resolve().parents[1]/"app"
        env=Environment(loader=ChoiceLoader([DictLoader({"base.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}"}),FileSystemLoader(root/"templates")]),autoescape=True)
        env.globals["url_for"]=lambda endpoint,**kwargs:"/"+endpoint
        products=[SimpleNamespace(name="Product "+str(i),slug="product-"+str(i),gallery=[],short_description="Description",model_number="BC-"+str(i)) for i in range(4)]
        html=env.get_template("website/index.html").render(site_design=DEFAULTS,company=None,show_banner=False,hero_media=None,banner_media=None,cta_media=None,hero_endpoint="website.products",banner_endpoint=None,showcase=[],fallback_showcase=False,featured_products=products,home_industries=[SimpleNamespace(name="Automation",slug="automation")],home_clients=["Approved client"],home_certificates=[],home_testimonials=[])
        anchors=['id="homepage-heading"','id="home-products"','id="home-capabilities"','id="applications"','id="home-clients"','id="home-quotation"','id="home-contact"']
        positions=[html.index(anchor) for anchor in anchors]
        self.assertEqual(positions,sorted(positions))
        self.assertIn('href="#home-products"',html)
        self.assertIn("data-product-track",html)
        self.assertIn("data-range-pause",html)
        self.assertIn("Product 3",html)
        self.assertIn("BC-3",html)
        self.assertIn("Approved client",html)
        self.assertNotIn("Customer references",html)
        css=(root/"static/css/industrial-home.css").read_text(encoding="utf-8")
        self.assertIn("100svh - var(--home-header-height",css)
        self.assertIn("overscroll-behavior-inline:contain",css)
        self.assertNotIn("-70vw",css)
        js=(root/"static/js/home-showcase.js").read_text(encoding="utf-8")
        self.assertIn("setInterval(()=>step(1),delay)",js)
        self.assertIn("prefers-reduced-motion",js)
