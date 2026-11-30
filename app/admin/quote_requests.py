from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required
from flask_wtf import FlaskForm
from app.admin import admin_bp
from app.extensions import db
from app.models.quote_request import QuoteRequest
from app.admin.communications import inbox

STATUSES = ("new", "read", "in_progress", "responded", "closed")

@admin_bp.route("/enquiries")
@login_required
def enquiry_list():
    return inbox('enquiries')

@admin_bp.route("/enquiries/<int:id>/update", methods=["POST"])
@login_required
def update_enquiry(id):
    if not FlaskForm().validate_on_submit():
        abort(400)
    enquiry = QuoteRequest.query.get_or_404(id)
    status = request.form.get("status")
    notes = request.form.get("notes", "").strip()
    if status not in STATUSES or len(notes) > 4000:
        abort(400)
    enquiry.status = status
    enquiry.admin_notes = notes or None
    db.session.commit()
    flash("Enquiry updated.", "success")
    return redirect(url_for("admin.communication_detail", kind="enquiries", id=id))
