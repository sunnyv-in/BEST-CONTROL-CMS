"""Public company discovery: only configured public business information."""
import re
from urllib.parse import urlencode
from werkzeug.utils import secure_filename
from flask import current_app, request, url_for
from app.services.release_checks import production_mode, public_origin


# Public customer gate supplied by BEST CONTROL. The postal address alone resolves
# to a nearby business. Never reuse this pin for an unrelated office or factory.
JAITPUR_GATE = (28.5051849, 77.3324292)


def entrance_pin(address):
    """Match the Jaitpur premises despite line breaks, punctuation or case changes."""
    if not address:
        return None
    text = " ".join(address.casefold().split())
    text = re.sub(r"[‐‑–—]", "-", text)
    if not re.search(r"\bj[ -]*432[ /-]*b\b(?![/-]\w)", text):
        return None
    if not (re.search(r"\barpan vihar\b", text) and re.search(r"\bjaitpur\b", text)):
        return None
    street = re.search(r"\b(?:gali|street)\s*(?:no\.?|number|#)?[\s:-]*(\d+)\b", text)
    postcode = re.search(r"\b\d{6}\b", text)
    if (street and street[1] != "22") or (postcode and postcode[0] != "110044"):
        return None
    return JAITPUR_GATE


def map_directions(address):
    if not isinstance(address,str) or not address.strip():
        return None
    return "https://www.google.com/maps/dir/?"+urlencode({"api":1,"destination":address.strip()})

def map_search(address):
    if not isinstance(address,str) or not address.strip():
        return None
    return "https://www.google.com/maps/search/?"+urlencode({"api":1,"query":address.strip()})

def short_address(address):
    """Keep the locality, city/PIN, region and country when comma-separated."""
    parts=[part.strip() for part in address.split(",") if part.strip()]
    return ", ".join(parts[-4:])

def image_crawl_rules(images):
    # Permit only specific public-facing filenames, not entire upload folders.
    # Robots is advisory, not authorization. Bound response below crawler limits.
    lines=[]
    size=0
    seen=set()
    for folder,name in images:
        if folder not in ("products","industries") or not isinstance(name,str) or not name or name!=secure_filename(name):
            continue
        line=f"Allow: /static/uploads/{folder}/{name}$\n"
        if line in seen:
            continue
        size+=len(line.encode("utf-8"))
        if size>450_000:
            break
        seen.add(line)
        lines.append(line)
    return "".join(lines)

def locations(company):
    result = []
    if not company:
        return result
    for label, field in (("Office", "office_address"), ("Factory", "factory_address")):
        address = getattr(company, field, None)
        if not isinstance(address, str) or not address.strip():
            continue
        address = address.strip()
        pin = entrance_pin(address)
        if result and ((pin and pin == result[0]["pin"]) or
                       address.casefold().split() == result[0]["address"].casefold().split()):
            result[0]["label"] = "Office & Factory"
            continue
        destination = f"{pin[0]},{pin[1]}" if pin else address
        result.append(dict(label=label, address=address, short_address=short_address(address),
                           pin=pin, map_url=map_search(destination),
                           directions=map_directions(destination)))
    return result


def organization_data(company,origin):
    item={"@context":"https://schema.org","@type":"Organization","@id":origin+"/#organization",
          "name":"BEST CONTROL","url":origin+"/","logo":origin+"/static/images/logo-icon.png",
          "description":"Industrial and custom transformer manufacturing for control panels, automation and OEM equipment."}
    if company:
        for key,field in (("telephone","sales_phone"),("email","sales_email")):
            value=getattr(company,field,None)
            if value:
                item[key]=value
        places=locations(company)
        if places:
            item["location"] = []
            for place in places:
                location = {"@type": "Place", "name": place["label"],
                            "address": {"@type": "PostalAddress", "streetAddress": place["address"]},
                            "hasMap": place["map_url"]}
                if place["pin"]:
                    latitude, longitude = place["pin"]
                    location["geo"] = {"@type": "GeoCoordinates", "latitude": latitude,
                                       "longitude": longitude}
                item["location"].append(location)
            item["address"]={"@type":"PostalAddress","streetAddress":places[0]["address"]}
    return item

def discovery_context(company):
    origin=public_origin(current_app) if production_mode() else None
    result={"business_locations":locations(company),"canonical_url":None,"organization_schema":None}
    if not origin or request.method not in ("GET","HEAD"):
        return result
    endpoint=request.endpoint or ""
    public={"website.home","website.about","website.products","website.product_detail",
            "website.industries","website.industry_detail","website.resources","website.contact","website.request_quote","website.privacy","website.terms"}
    if endpoint not in public:
        return result
    # Do not collapse filtered catalogue results onto an unrelated canonical URL.
    filtered=(endpoint=="website.products" and any(request.args.get(k) for k in ("q","category","industry","sort"))) or (endpoint=="website.resources" and request.args.get("q"))
    if not filtered:
        args=dict(request.view_args or {})
        if endpoint in ("website.products","website.industry_detail"):
            page=request.args.get("page",1,type=int)
            if page>1:
                args["page"]=page
        result["canonical_url"]=origin+url_for(endpoint,**args)
    if endpoint=="website.home":
        result["organization_schema"]=organization_data(company,origin)
    return result
