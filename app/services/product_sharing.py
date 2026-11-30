"""Build product-specific WhatsApp enquiries from published catalogue content."""
import re
from urllib.parse import urlencode, urlsplit
from flask import current_app, request, url_for

LEGACY_FIELDS = (
    ("Voltage", "voltage"), ("Current", "current"),
    ("Power rating", "power_rating"), ("Frequency", "frequency"),
    ("Phase", "phase"), ("Cooling", "cooling_type"),
    ("Dimensions", "dimensions"), ("Weight", "weight"),
    ("Efficiency", "efficiency"), ("Warranty", "warranty"),
)

def site_origin():
    configured = str(current_app.config.get("PUBLIC_SITE_URL") or "").strip().rstrip("/")
    if configured:
        parts = urlsplit(configured)
        if (parts.scheme == "https" and parts.hostname and not parts.username
                and not parts.password and not parts.path and not parts.query and not parts.fragment):
            return configured
    # Development only: local URLs are not accessible to WhatsApp's preview crawler.
    if request.host.split(":")[0] in {"localhost", "127.0.0.1"}:
        return request.host_url.rstrip("/")
    return None

def product_summary(product):
    paragraphs = []
    for value in (product.short_description, product.description):
        value = (value or "").strip()
        if value and value not in paragraphs:
            paragraphs.append(value)
    return "\n\n".join(paragraphs)

def product_specs(product):
    rows = []
    seen = set()
    for spec in product.specifications:
        label = (spec.custom_name or (spec.specification.name if spec.specification else "Specification")).strip()
        value = (spec.value or "").strip()
        if label and value and (label.casefold(), value.casefold()) not in seen:
            rows.append((label, value))
            seen.add((label.casefold(), value.casefold()))
    for label, field in LEGACY_FIELDS:
        value = str(getattr(product, field, None) or "").strip()
        if value and (label.casefold(), value.casefold()) not in seen:
            rows.append((label, value))
            seen.add((label.casefold(), value.casefold()))
    return rows

def product_share_data(product):
    origin = site_origin()
    product_url = origin + url_for("website.product_detail", slug=product.slug) if origin else None
    image = next((item for item in product.gallery if item.is_primary), None)
    if image is None and product.gallery:
        image = product.gallery[0]
    filename = image.image if image else None
    image_path = url_for("static", filename="uploads/products/" + filename) if filename else None
    summary = product_summary(product)
    title = product.name + (f" | {product.model_number}" if product.model_number else "")
    return {
        "url": product_url,
        "image": origin + image_path if origin and image_path else None,
        "image_path": image_path,
        "image_alt": (image.alt_text or product.name) if image else product.name,
        "title": title,
        "description": (product.short_description or product.description or product.name).strip()[:300],
        "full_description": summary,
    }

def enquiry_message(product, share):
    lines = ["Hello BEST CONTROL, I would like a quotation for this transformer.", "",
             f"*Product:* {product.name}"]
    if product.model_number:
        lines.append(f"*Model:* {product.model_number}")
    if product.category:
        lines.append(f"*Category:* {product.category.name}")
    if share["url"]:
        lines += ["", f"*Product page:* {share['url']}"]
    if share["full_description"]:
        lines += ["", "*Product description:*", share["full_description"]]
    specs = product_specs(product)
    if specs:
        lines += ["", "*Technical specifications:*"]
        lines += [f"• {label}: {value}" for label, value in specs]
    industries = [item.name for item in product.industries if item.is_active]
    if industries:
        lines += ["", "*Applications:* " + ", ".join(industries)]
    lines += ["", "Please share pricing, availability and delivery details. Thank you."]
    return "\n".join(lines)

def whatsapp_enquiry(product, share):
    number = re.sub(r"[+ ()-]", "", str(current_app.config.get("BUSINESS_WHATSAPP_NUMBER") or "").strip())
    if not re.fullmatch(r"[1-9][0-9]{7,14}", number):
        return None
    message = enquiry_message(product, share)
    prefix = "https://wa.me/" + number + "?"
    link = prefix + urlencode({"text": message})
    # Very large URLs can fail in browsers or app handoff. Preserve the complete
    # message for copying; only shorten the prefilled text in this edge case.
    shortened = len(link) > 7500
    if shortened:
        compact = f"Hello BEST CONTROL, I would like a quotation for {share['title']}."
        if share["url"]:
            compact += "\n" + share["url"]
        compact += "\nPlease share pricing and availability."
        link = prefix + urlencode({"text": compact})
    return {"url": link, "message": message, "shortened": shortened}
