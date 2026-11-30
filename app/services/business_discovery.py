"""Public company discovery: only configured public business information."""
from urllib.parse import urlencode
from flask import current_app, request, url_for
from app.services.release_checks import production_mode, public_origin

def map_directions(address):
    if not isinstance(address,str) or not address.strip():
        return None
    return "https://www.google.com/maps/dir/?"+urlencode({"api":1,"destination":address.strip()})

def locations(company):
    result=[]
    if company:
        for label,field in (("Office","office_address"),("Factory","factory_address")):
            address=getattr(company,field,None)
            if isinstance(address,str) and address.strip():
                result.append(dict(label=label,address=address.strip(),directions=map_directions(address)))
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
            item["location"]=[{"@type":"Place","name":place["label"],
                               "address":{"@type":"PostalAddress","streetAddress":place["address"]},
                               "hasMap":place["directions"]} for place in places]
            item["address"]={"@type":"PostalAddress","streetAddress":places[0]["address"]}
    return item

def discovery_context(company):
    origin=public_origin(current_app) if production_mode() else None
    result={"business_locations":locations(company),"canonical_url":None,"organization_schema":None}
    if not origin or request.method not in ("GET","HEAD"):
        return result
    endpoint=request.endpoint or ""
    public={"website.home","website.about","website.products","website.product_detail",
            "website.industries","website.industry_detail","website.resources","website.contact","website.request_quote"}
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
