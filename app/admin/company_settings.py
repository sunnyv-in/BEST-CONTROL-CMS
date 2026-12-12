from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from sqlalchemy.exc import SQLAlchemyError
from app.admin import admin_bp
from app.extensions import db
from app.models.company_settings import CompanySettings, ContactMessage
from app.forms.company_settings_form import CompanySettingsForm
from app.admin.communications import inbox
from app.services.business_discovery import locations

STATUSES = ("new", "read", "in_progress", "responded", "closed")


@admin_bp.route("/settings", methods=["GET", "POST"])
@login_required
def company_settings():
    settings = db.session.get(CompanySettings, 1)
    form = CompanySettingsForm(obj=settings)
    if form.validate_on_submit():
        try:
            if settings is None:
                settings = CompanySettings(id=1)
                db.session.add(settings)
            for name in ("sales_email", "sales_phone", "whatsapp_number", "office_address", "factory_address", "business_hours", "hero_intro", "about_text",):
                setattr(settings, name, getattr(form, name).data or None)
            settings.gstin = form.gstin.data or None
            settings.show_gstin = bool(form.show_gstin.data and settings.gstin)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to save settings. Please try again.", "danger")
        else:
            flash("Public company settings updated.", "success")
            return redirect(url_for("admin.company_settings"))
    return render_template("admin/settings/index.html", form=form, saved_locations=locations(settings))


@admin_bp.route("/messages")
@login_required
def contact_messages():
    return inbox('messages')


@admin_bp.route("/messages/<int:id>/update", methods=["POST"])
@login_required
def update_contact_message(id):
    if not FlaskForm().validate_on_submit():
        abort(400)
    message = ContactMessage.query.get_or_404(id)
    status = request.form.get("status")
    notes = request.form.get("notes", "").strip()
    if status not in STATUSES or len(notes) > 4000:
        abort(400)
    try:
        message.status = status
        message.admin_notes = notes or None
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to save follow-up.", "danger")
    else:
        flash("Message updated.", "success")
    return redirect(url_for("admin.communication_detail", kind="messages", id=id))


@admin_bp.route("/settings/website", methods=["GET","POST"])
@login_required
def website_settings():
    if not current_user.is_active:
        abort(403)
    from datetime import date
    from app.models.website_settings import WebsiteSettings
    from app.forms.website_settings_form import WebsiteSettingsForm
    from app.services.website_settings import get_website_settings, DEFAULTS, PALETTES
    from app.services.public_resources import public_items
    data=dict(get_website_settings())
    for key in ("banner_start","banner_end"):
        try:
            data[key]=date.fromisoformat(data[key]) if data[key] else None
        except (TypeError,ValueError):
            data[key]=None
    form=WebsiteSettingsForm(data=data)
    choices=[(0,"Default / no image")]+[(item.id,item.title) for item in public_items("gallery")]
    form.hero_media_id.choices=choices
    form.banner_media_id.choices=choices
    form.cta_media_id.choices=choices
    from app.models import Product, Category
    products=Product.query.join(Category).filter(Product.published.is_(True),Category.is_active.is_(True),Product.gallery.any()).order_by(Product.name,Product.id).all()
    from pathlib import Path
    from flask import current_app
    from app.services.home_showcase import showcase_image
    root=Path(current_app.static_folder)/"uploads"/"products"
    form.showcase_ids.choices=[(p.id,p.name+(" · "+p.model_number if p.model_number else "")) for p in products if showcase_image(p,root)]
    # Retain previously configured selections in the form so saving unrelated settings
    # cannot silently reset them to automatic mode. Ineligible products never render.
    if request.method=="GET":
        retained=set(data.get("showcase_ids") or ())
        available=dict(form.showcase_ids.choices)
        form.showcase_ids.choices += [(p.id,p.name+" (no transparent photo; hidden in hero)") for p in products
                                     if p.id in retained and p.id not in available]
    elif request.method=="POST":
        retained=set(data.get("showcase_ids") or ())
        available=dict(form.showcase_ids.choices)
        form.showcase_ids.choices += [(p.id,p.name+" (no transparent photo; hidden in hero)") for p in products
                                     if p.id in retained and p.id not in available]
    if request.method=="GET":
        form.showcase_ids.data=[i for i in (form.showcase_ids.data or []) if i in dict(form.showcase_ids.choices)]
        for field in (form.hero_media_id,form.banner_media_id,form.cta_media_id):
            if field.data not in dict(choices):
                field.data=0
    if form.validate_on_submit():
        payload={key:getattr(form,key).data for key in DEFAULTS}
        payload["client_section_v2"]=True
        for key in ("banner_start","banner_end"):
            payload[key]=payload[key].isoformat() if payload[key] else ""
        try:
            settings=db.session.get(WebsiteSettings,1)
            if settings is None:
                settings=WebsiteSettings(id=1)
                db.session.add(settings)
            from app.services.theme_library import theme_library
            payload["custom_themes"]=theme_library(settings.payload)
            settings.payload=payload
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to save website settings. Please try again.","danger")
        else:
            flash("Website design and homepage settings saved.","success")
            return redirect(url_for("admin.website_settings"))
    from app.services.theme_library import theme_library, current_colors
    record=db.session.get(WebsiteSettings,1)
    return render_template("admin/settings/website.html",form=form,palettes=PALETTES,
                           theme_library=theme_library(record.payload if record else {}),
                           active_colors=current_colors(get_website_settings()),theme_form=FlaskForm())


@admin_bp.route("/settings/website/themes",methods=["POST"])
@login_required
def website_themes():
    if not current_user.is_active:
        abort(403)
    if not FlaskForm().validate_on_submit():
        abort(400)
    from app.models.website_settings import WebsiteSettings
    from app.services.website_settings import get_website_settings
    from app.services.theme_library import change_library
    action=request.form.get("action","")
    try:
        record=db.session.get(WebsiteSettings,1)
        # Materialize current effective defaults while preserving existing metadata.
        payload=dict(record.payload or {}) if record else {}
        payload.update(get_website_settings())
        payload["client_section_v2"]=True
        updated=change_library(payload,action,request.form)
        if record is None:
            record=WebsiteSettings(id=1)
            db.session.add(record)
        record.payload=updated
        db.session.commit()
    except ValueError as exc:
        flash(str(exc),"danger")
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to save theme. Please try again.","danger")
    else:
        flash({"save":"Custom theme created and applied.","apply":"Saved theme applied.","delete":"Saved theme removed. Active colors are unchanged."}[action],"success")
    return redirect(url_for("admin.website_settings",_anchor="theme-library"))
