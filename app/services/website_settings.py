"""Validated, public-only design settings. No arbitrary CSS, HTML or URLs."""
from datetime import datetime, date, timezone, timedelta
import re
from flask import g
from app.extensions import db
from app.models.website_settings import WebsiteSettings

PALETTES = {
    "forest": ("#285c46", "#1b1e23", "#f6f8f6"),
    "navy": ("#244c79", "#16283b", "#f4f7fb"),
    "purple": ("#563187", "#251c35", "#f8f5fa"),
    "graphite": ("#3e4b50", "#202629", "#f6f7f7"),
}
DEFAULTS = dict(theme="forest", accent_color="#285c46", navbar_color="#1b1e23",
    hero_title="Engineered to", hero_highlight="power your industry.",
    hero_media_id=0, hero_cta="products", hero_cta_text="Explore products",
    show_about=True, show_products=True, show_industries=True, show_clients=False,
    show_certificates=True, show_gallery=True, show_testimonials=True, show_process=True,
    clients="", clients_reviewed=False, banner_enabled=False, banner_title="", banner_message="",
    banner_style="celebration", banner_start="", banner_end="", banner_media_id=0, banner_link="none",
    about_heading="Engineering power.", products_heading="Featured transformers.",
    clients_heading="Our clients", certificates_heading="Our certificates",
    cta_heading="Have a specific requirement?", cta_text="Tell us about your application or share your transformer specifications.")
CTA_ENDPOINTS={"products":"website.products","quote":"website.request_quote","contact":"website.contact","about":"website.about"}
BANNER_STYLES=("celebration","brand","notice")

def contrast_with_white(value):
    if not isinstance(value,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",value):
        return 0
    rgb=[int(value[i:i+2],16)/255 for i in (1,3,5)]
    linear=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in rgb]
    return 1.05/(sum(a*b for a,b in zip(linear,(0.2126,0.7152,0.0722)))+0.05)

def palette(data):
    name=data.get("theme","forest")
    if name=="custom":
        accent=data.get("accent_color")
        navbar=data.get("navbar_color")
        # 5:1 provides headroom for dark accent text on the off-white background.
        if contrast_with_white(accent)>=5 and contrast_with_white(navbar)>=5:
            return accent.lower(),navbar.lower(),PALETTES["forest"][2]
    return PALETTES.get(name,PALETTES["forest"])

def client_names(data):
    if not data.get("show_clients") or not data.get("clients_reviewed"):
        return []
    names=[]
    for line in str(data.get("clients") or "").splitlines():
        name=line.strip()
        if name and name not in names:
            names.append(name[:100])
    return names[:24]

def banner_visible(data,today=None):
    if not data.get("banner_enabled") or not data.get("banner_title"):
        return False
    today=today or datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
    try:
        start=date.fromisoformat(data["banner_start"]) if data.get("banner_start") else None
        end=date.fromisoformat(data["banner_end"]) if data.get("banner_end") else None
    except (TypeError,ValueError):
        return False
    return (start is None or start<=today) and (end is None or today<=end)

def get_website_settings():
    if "website_design" not in g:
        record=db.session.get(WebsiteSettings,1)
        data=dict(DEFAULTS)
        if record and isinstance(record.payload,dict):
            data.update({k:v for k,v in record.payload.items() if k in DEFAULTS})
        g.website_design=data
    return g.website_design
