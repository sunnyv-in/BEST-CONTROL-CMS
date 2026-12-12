"""Website studio settings and homepage publication regression tests."""
import unittest
from datetime import date
from unittest.mock import patch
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
        fields=MultiDict((key, "y" if value is True else str(value)) for key,value in data.items() if value is not False and key!="showcase_ids")
        for value in data["showcase_ids"]:
            fields.add("showcase_ids",str(value))
        f=WebsiteSettingsForm(formdata=fields,meta={"csrf":False})
        f.hero_media_id.choices=[(0,"Default"),(1,"Approved image")]
        f.banner_media_id.choices=f.hero_media_id.choices
        f.cta_media_id.choices=f.hero_media_id.choices
        f.showcase_ids.choices=[(1,"Product one"),(2,"Product two")]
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
        self.assertNotIn("Customer references",html)
        self.assertNotIn("Our clients",template.render(**dict(ctx,site_design=dict(DEFAULTS,show_clients=False),home_clients=["Hidden"])))
        self.assertNotIn("Our certificates",html)
        self.assertNotIn("A MESSAGE FROM BEST CONTROL",html)
        ctx.update(site_design=dict(DEFAULTS,show_clients=True,banner_title="Greetings <test>"),show_banner=True,home_clients=["Approved <client>"])
        html=template.render(**ctx)
        self.assertIn("Our clients",html)
        self.assertIn("Approved &lt;client&gt;",html)
        self.assertIn("Greetings &lt;test&gt;",html)
        self.assertNotIn("Approved <client>",html)

    def test_catalogue_copy_preserves_custom_headings_and_links(self):
        from app.services.website_settings import get_website_settings, PREVIOUS_COPY
        app = Flask(__name__)

        def read(**edits):
            record = SimpleNamespace(payload={**DEFAULTS, **PREVIOUS_COPY, **edits})
            with app.test_request_context(), patch("app.services.website_settings.db") as database:
                database.session.get.return_value = record
                return get_website_settings()

        stock = read()
        for key in PREVIOUS_COPY:
            self.assertEqual(stock[key], DEFAULTS[key])
        last_stock = read(hero_title="Industrial", hero_highlight="transformers")
        for key in ("hero_title", "hero_highlight"):
            self.assertEqual(last_stock[key], DEFAULTS[key])
        edited = read(hero_title="Industrial", hero_highlight="control systems")
        self.assertEqual(edited["hero_title"], "Industrial")
        self.assertEqual(edited["hero_highlight"], "control systems")
        custom = read(hero_title="Wound to order", hero_cta="quote", products_heading="Our models")
        self.assertEqual(custom["hero_title"], "Wound to order")
        self.assertEqual(custom["hero_highlight"], PREVIOUS_COPY["hero_highlight"])
        self.assertEqual(custom["hero_cta_text"], PREVIOUS_COPY["hero_cta_text"])
        self.assertEqual(custom["products_heading"], "Our models")

    def test_industrial_theme_and_carousel(self):
        from app.services.website_settings import design_colors
        self.assertEqual(palette(DEFAULTS)[1],"#1b1e23")
        data=dict(DEFAULTS,theme="custom",navbar_color="#ffffff",secondary_color="#ffa500",footer_color="#16283b")
        self.assertEqual(palette(data)[1],"#ffffff")
        self.assertEqual(design_colors(data)["nav_ink"],"#111111")
        self.assertEqual(design_colors(data)["secondary"],"#ffa500")
        self.assertEqual(design_colors(data)["footer"],"#16283b")
        app=Flask(__name__); app.config["SECRET_KEY"]="test-only"
        with app.test_request_context():
            self.assertTrue(self.form(theme="custom",navbar_color="#ffffff",showcase_ids=[1,2]).validate())
            self.assertFalse(self.form(showcase_ids=[999]).validate())
            self.assertFalse(self.form(rotation_seconds=1).validate())

    def test_theme_control_ids_and_scroll_aware_navigation(self):
        root=Path(__file__).resolve().parents[1]/"app"
        settings=(root/"templates/admin/settings/website.html").read_text(encoding="utf-8")
        css=(root/"static/css/navbar.css").read_text(encoding="utf-8")
        self.assertIn('id="theme-settings"',settings)
        self.assertNotIn('id="theme"',settings)
        self.assertIn('.site-header{position:sticky;top:0;',css)
        self.assertIn('.site-header:has(.navbar:hover){box-shadow:',css)
        self.assertNotIn('.site-header.is-scrolled .navbar',css)
        js=(root/"static/js/main.js").read_text(encoding="utf-8")
        self.assertIn('header.classList.toggle("is-scroll-hidden", direction > 0)',js)
        self.assertNotIn('classList.toggle("is-scrolled"',js)
        self.assertIn(".site-header.is-scroll-hidden:not(:focus-within)",css)
        self.assertNotIn("-70vw",css)
        self.assertIn('data-color-for',settings)

    def test_shared_admin_palette(self):
        from app.services.website_settings import admin_palette
        for key,colors in PALETTES.items():
            actual=admin_palette(dict(DEFAULTS,theme=key))
            self.assertEqual((actual["accent"],actual["nav"],actual["paper"]),colors)
        actual=admin_palette(dict(DEFAULTS,theme="custom",accent_color="#244c79",navbar_color="#ffffff",secondary_color="#ffa500",footer_color="#16283b"))
        self.assertEqual(actual["accent"],"#244c79")
        self.assertEqual(actual["accent_rgb"],"36,76,121")
        self.assertEqual(actual["nav_ink"],"#111111")
        self.assertEqual(actual["secondary"],"#ffa500")
        self.assertEqual(actual["footer"],"#16283b")
        self.assertEqual(admin_palette(dict(DEFAULTS,theme="custom",accent_color="red;display:none"))["accent"],PALETTES["forest"][0])
        root=Path(__file__).resolve().parents[1]/"app"
        layout=(root/"templates/admin/layout.html").read_text(encoding="utf-8")
        self.assertIn("--admin-accent:{{ management_palette.accent }}",layout)
        self.assertIn("css/admin/theme.css",layout)
        self.assertIn("management_theme",(root/"admin/__init__.py").read_text(encoding="utf-8"))
