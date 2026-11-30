"""The public catalogue filters are optional and retain submitted values."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, ChoiceLoader, DictLoader, FileSystemLoader, select_autoescape

class CatalogueFilterTests(unittest.TestCase):
    def render_catalogue(self, **overrides):
        root=Path(__file__).resolve().parents[1]/"app/templates"
        env=Environment(loader=ChoiceLoader([DictLoader({"base.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}"}),FileSystemLoader(str(root))]),autoescape=select_autoescape(["html"]))
        env.globals["url_for"]=lambda endpoint, **kwargs: "/"+endpoint
        context=dict(q="",category="",industry="",sort="name",
            categories=[SimpleNamespace(slug="control",name="Control transformers")],
            industries=[SimpleNamespace(slug="automation",name="Automation")],
            pagination=SimpleNamespace(total=0,items=[],pages=1))
        context.update(overrides)
        return env.get_template("website/products.html").render(**context)

    def test_filters_collapsed_by_default(self):
        html=self.render_catalogue()
        self.assertIn('<details class="bc-filter-disclosure">',html)
        self.assertIn('Filter products',html)
        self.assertIn('Apply filters',html)
        self.assertNotIn('class="bc-filter-count"',html)
        self.assertLess(html.index('</details>'),html.index('class="bc-results"'))

    def test_active_filters_retained_without_forcing_panel_open(self):
        html=self.render_catalogue(q="230 V",category="control",industry="automation",sort="model")
        self.assertIn('<details class="bc-filter-disclosure">',html)
        self.assertIn('4 active',html)
        self.assertIn('value="230 V"',html)
        self.assertIn('value="control" checked',html)
        self.assertIn('value="automation" selected',html)
        self.assertIn('value="model" selected',html)
        self.assertIn('Clear filters',html)
