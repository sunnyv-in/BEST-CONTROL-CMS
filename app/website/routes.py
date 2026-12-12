from flask import Blueprint, render_template, request, current_app, redirect, url_for, flash, session
from app.services.product_sharing import product_share_data, whatsapp_enquiry
import time
import re
from app.services.communications import acknowledge, queue_acknowledgement
from app.services.owner_alerts import queue_owner_alerts, dispatch_owner_alerts
from datetime import datetime, timezone
from urllib.parse import urlencode
from app.services.company_settings import company_settings, whatsapp_number
from app.services.website_settings import get_website_settings, palette, design_colors, client_names, banner_visible, CTA_ENDPOINTS
from app.models.company_settings import ContactMessage
from app.forms.company_settings_form import ContactForm
from app.models import CompanyCatalogue
from app.services.public_resources import MODELS, public_items, asset_file, eligible
from flask import abort, send_file
from app.extensions import db
from app.models.quote_request import QuoteRequest
from app.models.enquiry_attachment import EnquiryAttachment
from app.services.enquiry_attachments import (AttachmentError, attachments_enabled, store_attachments,
                                              discard_saved)
from app.forms.quote_request_form import QuoteRequestForm
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import or_, case
from sqlalchemy.orm import selectinload
from app.models.product import Product
from app.models.category import Category
from app.models.industry import Industry
from app.models.product_document import ProductDocument
from app.services.product_document_service import document_path, download_document, valid_pdf


# Create the website Blueprint
website_bp = Blueprint(
    "website",
    __name__
)


# ==========================================
# Homepage
# ==========================================

@website_bp.route("/")
def home():
    """Homepage"""

    # A bounded, featured-first range provides enough real cards to rotate.
    featured = card_products().order_by(
        Product.featured.desc(), Product.name, Product.id
    ).limit(12).all()
    design=get_website_settings()
    # Only genuine transparent-background product photos qualify for the hero.
    from pathlib import Path
    from app.services.home_showcase import select_showcase, transparent_photo
    query=card_products().filter(Product.gallery.any())
    chosen=design.get("showcase_ids") or []
    if chosen:
        query=query.filter(Product.id.in_(chosen))
    candidates=query.order_by(Product.featured.desc(),Product.name,Product.id).yield_per(40)
    root=Path(current_app.static_folder)/"uploads"/"products"
    slides=[dict(name=product.ratings.summary, model=product.model_number or product.name,alt=image.alt_text or product.name,
                 url=url_for("static",filename="uploads/products/"+image.image),
                 href=url_for("website.product_detail",slug=product.slug))
            for product,image in select_showcase(candidates,root,chosen)]
    fallback_showcase=transparent_photo(Path(current_app.static_folder)/"images"/"transformer.png")
    gallery=public_items("gallery") if (design["show_gallery"] or design["hero_media_id"] or design["cta_media_id"] or design["banner_media_id"] or design["show_clients"]) else []
    approved_media={item.id:item for item in gallery}
    certificates=public_items("certificate") if design["show_certificates"] else []
    certificates=[item for item in certificates if not item.expiry_date or item.expiry_date>=datetime.now(timezone.utc).date()]
    approved_clients=client_names(design)
    logos={item.title:item for item in gallery if (item.category or "").strip().lower()=="client-logo" and item.title in approved_clients}
    return render_template("website/index.html", featured_products=featured, showcase=slides, fallback_showcase=fallback_showcase, client_logos=logos,
                           cta_media=approved_media.get(design["cta_media_id"]) if design["show_gallery"] else None,
                           home_industries=active_industries()[:6],
                           home_gallery=gallery[:3] if design["show_gallery"] else [],
                           home_certificates=certificates[:6],
                           home_testimonials=public_items("testimonial")[:3] if design["show_testimonials"] else [],
                           home_clients=client_names(design), show_banner=banner_visible(design),
                           hero_media=approved_media.get(design["hero_media_id"]) if design["show_gallery"] else None,
                           banner_media=approved_media.get(design["banner_media_id"]),
                           hero_endpoint=CTA_ENDPOINTS.get(design["hero_cta"],"website.products"),
                           banner_endpoint=CTA_ENDPOINTS.get(design["banner_link"]))


# ==========================================
# About
# ==========================================

@website_bp.route("/about")
def about():
    """About BEST CONTROL"""

    design=get_website_settings()
    media=[item for item in public_items("gallery") if (item.category or "").strip().lower()!="client-logo"]
    image=next((item for item in media if item.featured),media[0] if media else None)
    certificates=[item for item in public_items("certificate") if not item.expiry_date or item.expiry_date>=datetime.now(timezone.utc).date()]
    return render_template("website/about.html", testimonials=public_items("testimonial") if design["show_testimonials"] else [],
                           about_image=image, about_gallery=[item for item in media if item!=image][:3],
                           about_certificates=certificates[:4], about_clients=client_names(design))

def public_products():
    return Product.query.join(Category).filter(
        Product.published.is_(True), Category.is_active.is_(True)
    )


def card_products():
    return public_products().options(selectinload(Product.gallery), selectinload(Product.specifications))


@website_bp.route("/products")
def products():
    q = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:120]
    industry = request.args.get("industry", "").strip()[:120]
    page = max(1, request.args.get("page", 1, type=int))
    query = card_products()
    if q:
        query = query.filter(or_(
            Product.name.icontains(q, autoescape=True),
            Product.model_number.icontains(q, autoescape=True),
            Product.short_description.icontains(q, autoescape=True)
        ))
    if category:
        query = query.filter(Category.slug == category)
    if industry:
        query = query.filter(Product.industries.any((Industry.slug == industry) & Industry.is_active.is_(True)))
    sort = request.args.get("sort", "name")
    if sort not in ("name","featured","model"):
        sort="name"
    order={"name":(Product.name,Product.id),"featured":(Product.featured.desc(),Product.name,Product.id),"model":(Product.model_number,Product.name,Product.id)}[sort]
    pagination = query.order_by(*order).paginate(
        page=page, per_page=12, error_out=True
    )
    categories = Category.query.filter_by(is_active=True).order_by(
        Category.display_order, Category.name
    ).all()
    return render_template("website/products.html", pagination=pagination,
                           categories=categories, q=q, category=category,
                           industries=active_industries(), industry=industry, sort=sort)


@website_bp.route("/products/<slug>")
def product_detail(slug):
    product = public_products().options(
        selectinload(Product.gallery), selectinload(Product.specifications), selectinload(Product.industries)
    ).filter(Product.slug == slug).first_or_404()
    industries = [industry for industry in product.industries if industry.is_active]
    same_category = Product.category_id == product.category_id
    shared_industry = Product.industries.any(
        Industry.id.in_([industry.id for industry in industries]) & Industry.is_active.is_(True)
    )
    related_products = card_products().filter(
        Product.id != product.id, or_(same_category, shared_industry)
    ).order_by(case((same_category & shared_industry, 0), (same_category, 1), else_=2),
               Product.featured.desc(), Product.name, Product.id).limit(8).all()
    documents = ProductDocument.query.filter_by(product_id=product.id, is_public=True).order_by(
        ProductDocument.display_order, ProductDocument.id).all()
    documents = [doc for doc in documents if valid_pdf(document_path(doc))]
    share = product_share_data(product)
    whatsapp = whatsapp_enquiry(product, share)
    return render_template("website/product_detail.html", product=product,
                           related_products=related_products, public_documents=documents,
                           product_industries=industries, share=share, whatsapp=whatsapp,
                           whatsapp_url=whatsapp['url'] if whatsapp else None)

@website_bp.route("/products/<slug>/documents/<int:document_id>/download")
def product_document_download(slug, document_id):
    product = public_products().filter(Product.slug == slug).first_or_404()
    document = ProductDocument.query.filter_by(
        id=document_id, product_id=product.id, is_public=True).first_or_404()
    return download_document(document)


def active_industries():
    return Industry.query.filter_by(is_active=True).order_by(Industry.display_order, Industry.name).all()

@website_bp.route("/industries")
def industries():
    industries=active_industries()
    from sqlalchemy import func
    from app.models.product_industry import product_industries
    counts=dict(db.session.query(product_industries.c.industry_id,func.count(Product.id))
                .select_from(product_industries).join(Product,Product.id==product_industries.c.product_id).join(Category,Product.category_id==Category.id)
                .filter(Product.published.is_(True),Category.is_active.is_(True))
                .group_by(product_industries.c.industry_id).all())
    return render_template("website/industries.html", industries=industries,industry_counts=counts)

@website_bp.route("/industries/<slug>")
def industry_detail(slug):
    industry = Industry.query.filter_by(slug=slug, is_active=True).first_or_404()
    page = max(1, request.args.get("page", 1, type=int))
    pagination = card_products().filter(
        Product.industries.any(Industry.id == industry.id)
    ).order_by(Product.featured.desc(), Product.name, Product.id).paginate(page=page, per_page=12, error_out=True)
    return render_template("website/industry_detail.html", industry=industry, pagination=pagination)

def notify_after_save(kind, record, ack_id):
    # Submit the customer's confirmation first. Avoid competing SMTP logins
    # and concurrent SQLite writes from the two owner notification workers.
    try:
        acknowledge(kind, record, queued_id=ack_id)
    finally:
        dispatch_owner_alerts()


def _requested_ratings(args):
    """Carry numeric hints into an editable draft. The quote POST remains authoritative."""
    values = []
    for key, label, unit in (("input_v", "Input voltage", "V"),
                             ("output_v", "Output voltage", "V"),
                             ("rating_va", "Power rating", "VA")):
        value = args.get(key, "").strip().replace(",", ".")
        if re.fullmatch(r"[0-9]{1,8}(?:[.][0-9]{1,4})?", value) and float(value) > 0:
            values.append(f"{label}: {value} {unit}")
    return "\n".join(values)


@website_bp.route("/request-quote", methods=["GET", "POST"])
def request_quote():
    # Application-level limits are set before global CSRF parsing.
    # Keep the same limits for isolated blueprint-only applications.
    from app.services.public_form_security import bound_public_form
    bound_public_form()
    attachment_error = None
    products = public_products().options(selectinload(Product.specifications)).order_by(Product.name, Product.id).all()
    form = QuoteRequestForm()
    form.product_id.choices = [(0, "Select a model")] + [
        (p.id, f"{p.model_number or p.name} — {p.ratings.summary}") for p in products
    ]
    if request.method == "GET":
        product = next((p for p in products if p.slug == request.args.get("product")), None)
        form.product_id.data = product.id if product else 0
        form.enquiry_type.data = "existing" if product else "custom"
        application=request.args.get("application","").strip()[:150]
        if application:
            form.application.data=application
        if not product:
            form.specifications.data = _requested_ratings(request.args)
        if request.args.get("purpose") == "documents":
            form.additional_requirements.data = "Please share the product datasheet and available technical documents."
    if form.validate_on_submit():
        product_id = form.product_id.data
        if form.enquiry_type.data != "custom" and not product_id:
            form.product_id.errors.append("Select the transformer you are enquiring about.")
        elif time.time() - session.get("last_quote_at", 0) < 15:
            flash("Please wait a few seconds before submitting another request.", "error")
        else:
            enquiry = QuoteRequest(
                customer_name=form.customer_name.data, company_name=form.company_name.data or None,
                email=form.email.data, phone=form.phone.data, contact_preference=form.contact_preference.data,
                enquiry_type=form.enquiry_type.data, product_id=product_id if form.enquiry_type.data != "custom" else None,
                quantity=form.quantity.data, application=form.application.data or None,
                specifications=form.specifications.data or None, additional_requirements=form.additional_requirements.data or None,
                status="new", consent_at=datetime.now(timezone.utc).replace(tzinfo=None)
            )
            saved_files = []
            try:
                saved_files = store_attachments(request.files.getlist("attachments"))
                from app.services.request_cleanup import reserve_request_reference
                enquiry.id = reserve_request_reference("enquiries")
                db.session.add(enquiry)
                db.session.flush()
                for metadata in saved_files:
                    db.session.add(EnquiryAttachment(enquiry_id=enquiry.id, **metadata))
                reference = f"BC-{enquiry.id:06d}"
                queue_owner_alerts("enquiries", enquiry)
                ack_id = queue_acknowledgement("enquiries", enquiry)
                db.session.commit()
            except AttachmentError as exc:
                db.session.rollback()
                discard_saved(saved_files)
                attachment_error = str(exc)
            except (SQLAlchemyError, OSError):
                db.session.rollback()
                discard_saved(saved_files)
                current_app.logger.exception("Unable to save quotation request and attachments")
                flash("Unable to save your request. Please try again.", "error")
            else:
                session["last_quote_at"] = time.time()
                notify_after_save("enquiries", enquiry, ack_id)
                flash(f"Request received. Your reference is {reference}. BEST CONTROL can now review your enquiry.", "success")
                return redirect(url_for("website.request_quote"))
    number=whatsapp_number()
    quote_whatsapp="https://wa.me/"+number+"?"+urlencode({"text":"Hello BEST CONTROL, I need help with a transformer quotation."}) if number else None
    return render_template("website/request_quote.html", form=form, attachment_error=attachment_error,
                           attachments_available=attachments_enabled(),quote_whatsapp=quote_whatsapp)

@website_bp.errorhandler(413)
def request_too_large(error):
    return render_template("website/request_too_large.html"), 413


@website_bp.context_processor
def public_company_context():
    design=get_website_settings()
    from app.services.business_discovery import discovery_context
    from app.services.policies import published_policy
    company=company_settings()
    return {"company":company,"site_design":design,"site_palette":palette(design),"site_colors":design_colors(design),"public_policy":published_policy(),**discovery_context(company)}


@website_bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if request.method == "GET" and request.args.get("purpose") == "catalogue":
        form.subject.data = "Request for the transformer catalogue"
    if form.validate_on_submit():
        if time.time() - session.get("last_contact_at", 0) < 20:
            flash("Please wait before sending another message.", "error")
        else:
            message = ContactMessage(
                name=form.name.data, email=form.email.data, company=form.company.data or None,
                phone=form.phone.data or None, subject=form.subject.data, message=form.message.data,
                consent_at=datetime.now(timezone.utc).replace(tzinfo=None), status="new"
            )
            try:
                from app.services.request_cleanup import reserve_request_reference
                message.id = reserve_request_reference("messages")
                db.session.add(message)
                db.session.flush()
                reference = f"MSG-{message.id:06d}"
                queue_owner_alerts("messages", message)
                ack_id = queue_acknowledgement("messages", message)
                db.session.commit()
            except SQLAlchemyError:
                db.session.rollback()
                current_app.logger.exception("Unable to save contact message")
                flash("Unable to save your message. Please try again.", "error")
            else:
                session["last_contact_at"] = time.time()
                notify_after_save("messages", message, ack_id)
                flash(f"Your message has been received. Reference: {reference}.", "success")
                return redirect(url_for("website.contact"))
    number = whatsapp_number()
    chat = "https://wa.me/" + number + "?" + urlencode({"text": "Hello BEST CONTROL, I have a general enquiry."}) if number else None
    return render_template("website/contact.html", form=form, contact_whatsapp=chat)


@website_bp.route("/resources")
def resources():
    catalogue = db.session.get(CompanyCatalogue, 1)
    if not catalogue or not catalogue.is_public or not valid_pdf(document_path(catalogue)):
        catalogue = None
    docs = ProductDocument.query.join(Product, ProductDocument.product_id == Product.id).join(
        Category, Product.category_id == Category.id
    ).filter(ProductDocument.is_public.is_(True), Product.published.is_(True),
             Category.is_active.is_(True)).options(selectinload(ProductDocument.product)).order_by(
        Product.name, ProductDocument.display_order, ProductDocument.id).all()
    docs = [doc for doc in docs if valid_pdf(document_path(doc))]
    q=request.args.get("q","").strip()[:100]
    total_documents=len(docs)
    if q:
        needle=q.casefold()
        docs=[doc for doc in docs if needle in " ".join((doc.display_name or "",doc.product.name or "",doc.product.model_number or "")).casefold()]
    return render_template("website/resources.html", catalogue=catalogue, documents=docs, resource_q=q,
                           total_documents=total_documents,
                           gallery=[item for item in public_items("gallery") if (item.category or "").strip().lower()!="client-logo"],
                           certificates=public_items("certificate"))


@website_bp.route("/resources/catalogue")
def company_catalogue_download():
    item = CompanyCatalogue.query.filter_by(id=1, is_public=True).first_or_404()
    return download_document(item)


@website_bp.route("/resources/<kind>/<int:id>/file")
def resource_file(kind, id):
    if kind not in ("gallery", "certificate"):
        abort(404)
    item = MODELS[kind].query.filter_by(id=id, is_public=True).first_or_404()
    if not eligible(kind, item):
        abort(404)
    path, mime = asset_file(kind, item)
    if not path:
        abort(404)
    response = send_file(path, mimetype=mime, as_attachment=mime == "application/pdf",
                         conditional=False, max_age=0)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


@website_bp.route("/robots.txt")
def robots():
    from flask import Response
    from app.services.release_checks import production_mode, public_origin
    origin = public_origin(current_app)
    if not production_mode() or not origin:
        return Response("User-agent: *\nDisallow: /\n", mimetype="text/plain")
    from app.services.business_discovery import image_crawl_rules
    products=public_products().options(selectinload(Product.gallery)).all()
    images=[("products", image.image) for product in products for image in product.gallery]
    images.extend(("industries", item.image) for item in active_industries() if item.image)
    rules=image_crawl_rules(images)
    return Response("User-agent: *\nDisallow: /admin/\nDisallow: /static/uploads/\n" + rules + "Sitemap: " + origin + "/sitemap.xml\n",
                    mimetype="text/plain")


@website_bp.route("/sitemap.xml")
def sitemap():
    from flask import Response
    from xml.etree.ElementTree import Element, SubElement, tostring
    from app.services.release_checks import public_origin
    origin = public_origin(current_app)
    if not origin:
        abort(404)
    root = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    paths = [url_for("website."+endpoint) for endpoint in
             ("home","products","industries","about","resources","contact","request_quote")]
    from app.services.policies import published_policy
    if published_policy():
        paths.extend((url_for("website.privacy"),url_for("website.terms")))
    paths.extend(url_for("website.product_detail",slug=p.slug) for p in public_products().all())
    paths.extend(url_for("website.industry_detail",slug=i.slug) for i in active_industries())
    for path in dict.fromkeys(paths):
        SubElement(SubElement(root,"url"),"loc").text = origin + path
    return Response(tostring(root,encoding="utf-8",xml_declaration=True),mimetype="application/xml")


@website_bp.route("/privacy",endpoint="privacy")
@website_bp.route("/terms",endpoint="terms")
def policy_page():
    from app.services.policies import published_policy
    policy=published_policy()
    if not policy:
        abort(404)
    privacy=request.endpoint=="website.privacy"
    return render_template("website/policy.html",heading="Privacy notice" if privacy else "Website terms of use",body=policy.privacy if privacy else policy.terms,policy=policy)

@website_bp.before_request
def require_production_policies():
    from app.services.release_checks import production_mode
    if request.method=="POST" and request.endpoint in ("website.contact","website.request_quote") and production_mode():
        from app.services.policies import published_policy
        if not published_policy():
            abort(503)
