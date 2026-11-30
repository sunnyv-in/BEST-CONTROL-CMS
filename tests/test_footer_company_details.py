"""Footer uses saved public company information."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, FileSystemLoader, select_autoescape

class FooterCompanyDetailsTests(unittest.TestCase):
    def render_footer(self, company):
        env=Environment(loader=FileSystemLoader(str(Path(__file__).resolve().parents[1]/"app/templates")),autoescape=select_autoescape(["html"]))
        return env.get_template("components/footer.html").render(
            company=company, business_locations=[], current_user=SimpleNamespace(is_authenticated=False),
            url_for=lambda endpoint, **kwargs: "/"+endpoint)
    def test_saved_hours_and_optional_gstin(self):
        company=SimpleNamespace(business_hours="Monday–Saturday, 9 AM–7 PM IST",gstin="07ABCDE1234F1Z5",show_gstin=True,sales_phone=None,sales_email=None)
        html=self.render_footer(company)
        self.assertIn("Business hours",html)
        self.assertIn(company.business_hours,html)
        self.assertIn(company.gstin,html)
        company.show_gstin=False
        company.business_hours=None
        html=self.render_footer(company)
        self.assertNotIn("Business hours",html)
        self.assertNotIn(company.gstin,html)
    def test_missing_company(self):
        self.assertNotIn("Business hours",self.render_footer(None))
