from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required
from flask_wtf import FlaskForm
from app.admin import admin_bp
from app.extensions import db
from app.models.quote_request import QuoteRequest

STATUSES = ("new", "read", "in_progress", "responded", "closed")

@admin_bp.route("/enquiries")
@login_required
def enquiry_list():
    status = request.args.get("status", "")
    query = QuoteRequest.query
    if status in STATUSES:
        query = query.filter_by(status=status)
    page = max(1, request.args.get("page", 1, type=int))
    pagination = query.order_by(QuoteRequest.created_at.desc(), QuoteRequest.id.desc()).paginate(page=page, per_page=20)
    return render_template("admin/enquiries/index.html", pagination=pagination, statuses=STATUSES, status=status, form=FlaskForm())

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
    return redirect(url_for("admin.enquiry_list"))
