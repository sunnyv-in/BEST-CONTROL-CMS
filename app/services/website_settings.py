"""Validated shared website and CMS design settings. No arbitrary CSS, HTML or URLs."""
from datetime import datetime, date, timezone, timedelta
import re
from flask import g
from app.extensions import db
from app.models.website_settings import WebsiteSettings

PALETTES = {
    "forest": ("#164b3a", "#1b1e23", "#f9faf9"),
    "navy": ("#244c79", "#16283b", "#f4f7fb"),
    "purple": ("#563187", "#251c35", "#f8f5fa"),
    "graphite": ("#3e4b50", "#202629", "#f6f7f7"),
}
DEFAULTS = dict(theme="forest", accent_color="#164b3a", navbar_color="#1b1e23", secondary_color="#f28b22", background_color="#f9faf9", footer_color="#12382e",
    hero_title="We knit the", hero_highlight="power.",
    hero_media_id=0, cta_media_id=0, showcase_ids=[], rotation_seconds=5, hero_cta="products", hero_cta_text="View catalogue",
    show_about=True, show_products=True, show_industries=True, show_clients=True,
    show_certificates=True, show_gallery=True, show_testimonials=True, show_process=True,
    clients="", clients_reviewed=False, banner_enabled=False, banner_title="", banner_message="",
    banner_style="celebration", banner_start="", banner_end="", banner_media_id=0, banner_link="none",
    about_heading="Custom transformers", products_heading="Product range",
    clients_heading="Our clients", certificates_heading="Our certificates",
    cta_heading="Request a quotation", cta_text="Send your drawing or tell us the input voltage, output voltage, power rating and quantity you need.")
PREVIOUS_COPY = {
    "hero_title": "Powering industries.",
    "hero_highlight": "Engineering possibilities.",
    "products_heading": "Transformer solutions for diverse applications.",
    "hero_cta_text": "Explore products",
    "about_heading": "From design to delivery.",
    "cta_heading": "Request a commercial quotation.",
    "cta_text": "Share your technical specifications, drawings or application details and get a detailed quotation from our team.",
}
CTA_ENDPOINTS={"products":"website.products","quote":"website.request_quote","contact":"website.contact","about":"website.about"}
BANNER_STYLES=("celebration","brand","notice")

def contrast_with_white(value):
    if not isinstance(value,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",value):
        return 0
    rgb=[int(value[i:i+2],16)/255 for i in (1,3,5)]
    linear=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in rgb]
    return 1.05/(sum(a*b for a,b in zip(linear,(0.2126,0.7152,0.0722)))+0.05)

def valid_hex(value):
    return isinstance(value,str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}",value))

def readable_ink(value):
    white=contrast_with_white(value)
    if white>=4.5:
        return "#ffffff"
    # Prefer near-black on light colors; use pure black at the narrow contrast crossover.
    return "#111111" if 1.05/white/(0.00561+0.05)>=4.5 else "#000000"

def palette(data):
    name=data.get("theme","forest")
    if name=="custom":
        accent=data.get("accent_color")
        navbar=data.get("navbar_color")
        # 5:1 provides headroom for dark accent text on the off-white background.
        paper=data.get("background_color",DEFAULTS["background_color"])
        if contrast_with_white(accent)>=5 and valid_hex(navbar) and valid_hex(paper) and contrast_with_white(paper)<=1.35 and contrast_with_white(accent)>=4.5*contrast_with_white(paper):
            return accent.lower(),navbar.lower(),paper.lower()
    return PALETTES.get(name,PALETTES["forest"])

def design_colors(data):
    accent,nav,paper=palette(data)
    custom=data.get("theme")=="custom"
    secondary=data.get("secondary_color") if custom else "#f28b22"
    footer=data.get("footer_color") if custom else ("#12382e" if data.get("theme")=="forest" else accent)
    if not valid_hex(secondary):
        secondary=DEFAULTS["secondary_color"]
    if not valid_hex(footer) or contrast_with_white(footer)<5:
        footer=DEFAULTS["footer_color"]
    return dict(secondary=secondary,secondary_ink=readable_ink(secondary),nav_ink=readable_ink(nav),footer=footer)

def admin_palette(data):
    accent,nav,paper=palette(data)
    colors=design_colors(data)
    rgb=",".join(str(int(accent[i:i+2],16)) for i in (1,3,5))
    return dict(accent=accent,accent_rgb=rgb,nav=nav,paper=paper,nav_ink=colors["nav_ink"],
                secondary=colors["secondary"],footer=colors["footer"])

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
            # Enable the dedicated client section for pre-upgrade records once.
            if not record.payload.get("client_section_v2"):
                data["show_clients"]=True
            # Refresh only the exact previous stock copy; retain custom company wording.
            if "secondary_color" not in record.payload:
                for key,old in {"hero_title":"Engineered to","hero_highlight":"power your industry.","about_heading":"Engineering power.","products_heading":"Featured transformers.","cta_heading":"Have a specific requirement?","cta_text":"Tell us about your application or share your transformer specifications."}.items():
                    if data[key]==old:
                        data[key]=DEFAULTS[key]
            # A saved pair may form a single sentence. Keep both halves if either was edited.
            stock_heading = all(data[k] == PREVIOUS_COPY[k] for k in ("hero_title", "hero_highlight"))
            for key, old in PREVIOUS_COPY.items():
                if key in ("hero_title", "hero_highlight") and not stock_heading:
                    continue
                if data[key] == old and (key != "hero_cta_text" or data["hero_cta"] == "products"):
                    data[key] = DEFAULTS[key]
            if (data["hero_title"], data["hero_highlight"]) == ("Industrial", "transformers"):
                data["hero_title"] = DEFAULTS["hero_title"]
                data["hero_highlight"] = DEFAULTS["hero_highlight"]
        g.website_design=data
    return g.website_design
