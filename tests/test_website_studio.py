"""Website studio settings and homepage publication regression tests."""
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from flask import Flask
from werkzeug.datastructures import MultiDict
from jinja2 import Environment, DictLoader, ChoiceLoader, FileSystemLoader
from app.forms.website_settings_form import WebsiteSettingsForm
from app.services.website_settings import DEFAULTS, PALETTES, palette, client_names, banner_visible

class WebsiteStudioTests(unittest.TestCase):
    def form(self,**overrides):
        data=dict(DEFAULTS,**overrides)
        fields=MultiDict((key, "y" if value is True else str(value)) for key,value in data.items() if value is not False)
        f=WebsiteSettingsForm(formdata=fields,meta={"csrf":False})
        f.hero_media_id.choices=[(0,"Default"),(1,"Approved image")]
        f.banner_media_id.choices=f.hero_media_id.choices
        return f

    def test_defaults_and_valid_custom_palette(self):
        self.assertEqual(palette(DEFAULTS),PALETTES["forest"])
        self.assertEqual(palette(dict(DEFAULTS,theme="custom",accent_color="#244c79",navbar_color="#16283b"))[:2],("#244c79","#16283b"))
        self.assertEqual(palette(dict(DEFAULTS,theme="custom",accent_color="#ffffff")),PALETTES["forest"])
        self.assertEqual(palette(dict(DEFAULTS,theme="custom",accent_color="red; color:blue")),PALETTES["forest"])

    def test_banner_schedule_is_inclusive_and_opt_in(self):
        settings=dict(DEFAULTS,banner_enabled=True,banner_title="Festive greetings",banner_start="2026-12-01",banner_end="2026-12-03")
        self.assertFalse(banner_visible(settings,date(2026,11,30)))
        self.assertTrue(banner_visible(settings,date(2026,12,1)))
        self.assertTrue(banner_visible(settings,date(2026,12,3)))
        self.assertFalse(banner_visible(settings,date(2026,12,4)))
        self.assertFalse(banner_visible(dict(settings,banner_enabled=False),date(2026,12,1)))
        self.assertFalse(banner_visible(dict(settings,banner_start="invalid"),date(2026,12,1)))

    def test_client_names_require_review_and_visibility(self):
        data=dict(DEFAULTS,clients="Approved A\nApproved B\nApproved A",show_clients=True)
        self.assertEqual(client_names(data),[])
        self.assertEqual(client_names(dict(data,clients_reviewed=True)),["Approved A","Approved B"])
        self.assertEqual(client_names(dict(data,clients_reviewed=True,show_clients=False)),[])

    def test_settings_form_validates_conditional_fields_and_approved_media(self):
        app=Flask(__name__)
        app.config["SECRET_KEY"]="test-only"
        with app.test_request_context():
            f=self.form()
            self.assertTrue(f.validate(),f.errors)
            for kwargs,field in [
                (dict(banner_enabled=True,banner_title=""),"banner_title"),
                (dict(show_clients=True,clients="",clients_reviewed=True),"clients"),
                (dict(show_clients=True,clients="Company",clients_reviewed=False),"clients"),
                (dict(banner_start="2026-12-03",banner_end="2026-12-01"),"banner_end"),
                (dict(hero_media_id=999),"hero_media_id"),
                (dict(accent_color="#ffffff"),"accent_color"),
            ]:
                f=self.form(**kwargs)
                self.assertFalse(f.validate(),kwargs)
                self.assertIn(field,f.errors)
            f=self.form(banner_enabled=True,banner_title="Happy festival",show_clients=True,clients="Approved company",clients_reviewed=True,hero_media_id=1)
            self.assertTrue(f.validate(),f.errors)

    def test_homepage_only_renders_supplied_approved_content(self):
        root=Path(__file__).resolve().parents[1]/"app"/"templates"
        env=Environment(loader=ChoiceLoader([DictLoader({"base.html":"{% block title %}{% endblock %}{% block content %}{% endblock %}"}),FileSystemLoader(root)]),autoescape=True)
        env.globals["url_for"]=lambda endpoint,**kwargs:"/"+endpoint
        template=env.get_template("website/index.html")
        ctx=dict(site_design=dict(DEFAULTS),company=None,show_banner=False,hero_media=None,banner_media=None,hero_endpoint="website.products",banner_endpoint=None,featured_products=[],home_industries=[],home_clients=[],home_certificates=[],home_gallery=[],home_testimonials=[])
        html=template.render(**ctx)
        self.assertNotIn("Our clients",html)
        self.assertNotIn("Our certificates",html)
        self.assertNotIn("A MESSAGE FROM BEST CONTROL",html)
        ctx.update(site_design=dict(DEFAULTS,show_clients=True,banner_title="Greetings <test>"),show_banner=True,home_clients=["Approved <client>"])
        html=template.render(**ctx)
        self.assertIn("Approved &lt;client&gt;",html)
        self.assertIn("Greetings &lt;test&gt;",html)
        self.assertNotIn("Approved <client>",html)
