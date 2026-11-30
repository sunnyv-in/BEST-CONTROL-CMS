from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import login_required
from flask_wtf import FlaskForm
from sqlalchemy.exc import SQLAlchemyError
from app.admin import admin_bp
from app.extensions import db
from app.models.company_settings import CompanySettings, ContactMessage
from app.forms.company_settings_form import CompanySettingsForm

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
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            flash("Unable to save settings. Please try again.", "danger")
        else:
            flash("Public company settings updated.", "success")
            return redirect(url_for("admin.company_settings"))
    return render_template("admin/settings/index.html", form=form)


@admin_bp.route("/messages")
@login_required
def contact_messages():
    status = request.args.get("status", "")
    query = ContactMessage.query
    if status in STATUSES:
        query = query.filter_by(status=status)
    pagination = query.order_by(ContactMessage.created_at.desc(), ContactMessage.id.desc()).paginate(
        page=max(1, request.args.get("page", 1, type=int)), per_page=20
    )
    return render_template("admin/messages/index.html", pagination=pagination, statuses=STATUSES,
                           status=status, form=FlaskForm())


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
    return redirect(url_for("admin.contact_messages"))
