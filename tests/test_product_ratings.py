"""Published electrical specifications, catalogue filters and the quote handoff."""
import unittest
from unittest.mock import patch

from app import create_app
from app.extensions import db
from app.models import Category, Industry, Product, ProductSpecification, SpecificationLibrary


def spec(label, value, unit=None):
    if unit is None:
        return ProductSpecification(custom_name=label, value=value)
    library = SpecificationLibrary(name=label, group="Electrical", unit=unit)
    return ProductSpecification(specification=library, value=value)


class RatingTests(unittest.TestCase):
    def test_units_and_multiple_secondaries(self):
        p = Product(specifications=[
            spec("Frequency", "50", "Hz"), spec("Input Voltage", "230", "VAC"),
            spec("Output Voltage", "12 V", "VAC"), spec("Output voltage 2", "24"),
            spec("Output Voltage 3", "24 V"), spec("Power rating (kVA)", "1.5"),
        ], power_rating="100 VA")
        self.assertEqual(p.ratings.summary, "230 VAC → 12 V / 24 V")
        self.assertEqual(p.ratings.power, "1.5 kVA")
        self.assertEqual(p.ratings.frequency, "50 Hz")
        self.assertIn(("Output Voltage", "12 V"), p.ratings.specifications)
        self.assertNotIn(("Power rating", "100 VA"), p.ratings.specifications)

    def test_custom_labels_and_partial_ratings(self):
        p = Product(specifications=[
            spec("  primary_voltage ", "110 / 230 V"), spec("Output voltage", " "),
            spec("Output current", "5 A"), spec("Phase", "Single"),
        ])
        self.assertEqual(p.ratings.input, "110 / 230 V")
        self.assertEqual(p.ratings.output, "")
        self.assertEqual(p.ratings.summary, "Input 110 / 230 V")
        p.specifications.append(spec("O/P Voltage (V)", "12-0-12"))
        self.assertEqual(p.ratings.output, "12-0-12 V")

    def test_legacy_direction_must_be_explicit(self):
        p = Product(voltage="230 / 415 V")
        self.assertFalse(p.ratings.input or p.ratings.output)
        self.assertEqual(p.ratings.voltage, "230 / 415 V")
        for value in ("230 V to 24 V", "230 -> 24", "230V → 24V"):
            p.voltage = value
            self.assertEqual(p.ratings.summary.replace(" ", ""), "230V→24V")
        p.voltage = None
        self.assertEqual(p.ratings.summary, "Voltages on request")


class PublishedRatingsTests(unittest.TestCase):
    def setUp(self):
        with patch("config.Config.SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:"):
            app = create_app()
        app.config.update(TESTING=True, SECRET_KEY="test-only")
        self.enterContext(app.app_context())
        self.addCleanup(db.engine.dispose)
        self.addCleanup(db.session.remove)
        db.create_all()
        self.client = app.test_client()
        category = Category(name="Control transformers", slug="control")
        medical = Industry(name="Medical equipment", slug="medical")
        hidden = Industry(name="Private category", slug="private", is_active=False)
        db.session.add_all([
            Product(name="Medical transformer", slug="medical-transformer",
                    model_number="BC-200", category=category, industries=[medical, hidden],
                    specifications=[spec("Input Voltage", "230", "VAC"),
                                    spec("Output Voltage", "24 VAC", "VAC")]),
            Product(name="Power Transformers", slug="power-transformers", model_number="BC-300",
                    category=category, specifications=[spec("Input voltage", "415 V")]),
            Product(name="Draft", slug="draft", model_number="BC-400", published=False,
                    category=category, industries=[medical]),
        ])
        db.session.commit()

    def page(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, path)
        return response.get_data(as_text=True)

    def test_ratings_on_home_catalogue_detail_related_and_industry(self):
        for path in ("/", "/products", "/products/medical-transformer",
                     "/products/power-transformers", "/industries/medical"):
            with self.subTest(path=path):
                html = self.page(path)
                self.assertIn("<small>Input</small>230 VAC", html)
                self.assertIn("<small>Output</small>24 VAC", html)
                self.assertNotIn("BC-400", html)
                self.assertNotIn("Private category", html)
        html = self.page("/products")
        self.assertIn("<small>Output</small>On request", html)
        self.assertNotIn("<h2>Medical transformer</h2>", html)
        self.assertNotIn("<h2>Power Transformers</h2>", html)

    def test_industry_outside_filters_and_combined_search(self):
        html = self.page("/products?industry=medical&category=control&q=BC&sort=model")
        self.assertLess(html.index('id="product-industry"'), html.index('class="bc-filter-disclosure"'))
        self.assertIn('value="medical" selected', html)
        self.assertIn("BC-200", html)
        self.assertNotIn("BC-300", html)
        self.assertNotIn("BC-400", html)
        self.assertNotIn("BC-200", self.page("/products?industry=private"))
        self.assertIn("No matching models", self.page("/products?q=BC-300&industry=medical"))

    def test_model_ratings_and_catalogue_request_are_carried_through(self):
        html = self.page("/request-quote?product=medical-transformer")
        self.assertIn("BC-200 — 230 VAC → 24 VAC", html)
        self.assertIn("BC-300 — Input 415 V", html)
        self.assertNotIn("BC-400", html)
        self.assertIn("Request for the transformer catalogue", self.page("/contact?purpose=catalogue"))
