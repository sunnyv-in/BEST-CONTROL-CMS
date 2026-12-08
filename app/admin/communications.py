import re
import os
from urllib.parse import urlencode
from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFError
from sqlalchemy import or_, func
from sqlalchemy.exc import SQLAlchemyError
from app.admin import admin_bp
from app.extensions import db
from app.models import ContactMessage, QuoteRequest, Communication, EnquiryAttachment, CommercialQuote
from app.services.enquiry_attachments import download_attachment
from app.services.release_checks import production_mode
from app.services.communications import deliver, acknowledge, history_query, reference, record_communication, mail_ready
from app.services.request_cleanup import cleanup_reason, purge_request, CleanupBlocked

STATUSES = ("new", "read", "in_progress", "responded", "closed")
MODELS = {"messages": ContactMessage, "enquiries": QuoteRequest}


def inbox(kind):
    model = MODELS[kind]
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()[:150]
    counts = dict(db.session.query(model.status, func.count(model.id)).group_by(model.status).all())
    query = model.query
    if status in STATUSES:
        query = query.filter_by(status=status)
    if q:
        columns = (model.name, model.company, model.subject, model.message, model.email) if kind == "messages" else (
            model.customer_name, model.company_name, model.email, model.phone, model.application, model.additional_requirements
        )
        criteria = [col.icontains(q, autoescape=True) for col in columns]
        match = re.fullmatch(r"(?:MSG-|BC-)?([0-9]{1,10})", q, re.I)
        if match:
            criteria.append(model.id == int(match.group(1)))
        query = query.filter(or_(*criteria))
    pagination = query.order_by(model.created_at.desc(), model.id.desc()).paginate(
        page=max(1, request.args.get("page", 1, type=int)), per_page=20
    )
    return render_template("admin/communications/inbox.html", kind=kind, pagination=pagination,
                           statuses=STATUSES, status=status, counts=counts, q=q, mail_ready=mail_ready())


def get_record(kind, id):
    if kind not in MODELS:
        abort(404)
    return MODELS[kind].query.get_or_404(id)


@admin_bp.route("/<any(messages,enquiries):kind>/<int:id>")
@login_required
def communication_detail(kind, id):
    record = get_record(kind, id)
    history = history_query(kind, record)
    if getattr(current_user, "role", None) != "owner":
        history = history.filter(Communication.purpose != "owner_alert")
    return render_template("admin/communications/detail.html", kind=kind, record=record,
                           statuses=STATUSES, form=FlaskForm(), mail_ready=mail_ready(),
                           history=history.order_by(Communication.id.desc()).all(),
                           reference=reference(kind, record),
                           cleanup_block=cleanup_reason(kind, record) if getattr(current_user, "role", None) == "owner" else None,
                           development_cleanup=os.getenv('APP_ENV','').strip().lower()=='development',
                           linked_quotes=CommercialQuote.query.filter_by(enquiry_id=id).order_by(CommercialQuote.id.desc()).all() if kind == "enquiries" and getattr(current_user, "role", None) == "owner" else [],
                           attachments=EnquiryAttachment.query.filter_by(enquiry_id=id).order_by(EnquiryAttachment.id).all()
                           if kind == "enquiries" else [], production_uploads=production_mode())


@admin_bp.route("/enquiries/<int:id>/attachments/<int:attachment_id>/download")
@login_required
def enquiry_attachment_download(id, attachment_id):
    if not current_user.is_active:
        abort(403)
    attachment = EnquiryAttachment.query.filter_by(id=attachment_id, enquiry_id=id).first_or_404()
    return download_attachment(attachment)


@admin_bp.route("/<any(messages,enquiries):kind>/<int:id>/reply", methods=["POST"])
@login_required
def communication_reply(kind, id):
    record = get_record(kind, id)
    if not FlaskForm().validate_on_submit():
        abort(400)
    action = request.form.get("action")
    target = url_for("admin.communication_detail", kind=kind, id=id)
    body = request.form.get("body", "").strip()
    subject = request.form.get("subject", "").strip()
    ref = reference(kind, record)
    try:
        if action == "acknowledge":
            # Manual resend uses the same fixed acknowledgement text and limits.
            result = acknowledge(kind, record, admin_id=current_user.id)
            if result == "accepted":
                flash("The mail server accepted the acknowledgement.", "success")
            elif result in ("pending", "queued"):
                flash("An acknowledgement is already queued or in progress. No duplicate was sent.", "info")
            elif result == "rate_limited":
                flash("The acknowledgement limit has been reached. No email was sent.", "warning")
            else:
                flash("Email acceptance was not confirmed. Check the communication history.", "warning")
        elif action == "email":
            if not body or len(body) > 8000 or not subject or len(subject) > 180 or "\n" in subject or "\r" in subject:
                flash("Enter a subject and message within the permitted length.", "danger")
            elif not mail_ready():
                flash("Configure SMTP before sending email. No email was sent.", "warning")
            else:
                state = deliver(kind, record, "follow_up", subject, body, current_user.id)
                flash("Email accepted by the mail server." if state == "accepted" else
                      "Email was not confirmed accepted. Review history before retrying.",
                      "success" if state == "accepted" else "danger")
        elif action == "whatsapp":
            number = re.sub(r"[+ ()-]", "", request.form.get("number", "").strip())
            if not re.fullmatch(r"[1-9][0-9]{7,14}", number) or not body or len(body) > 2000:
                flash("Enter the customer's confirmed international number and a message of up to 2,000 characters.", "danger")
            else:
                link = "https://wa.me/" + number + "?" + urlencode({"text": body})
                if len(link) > 7500:
                    flash("Shorten the WhatsApp message before opening chat.", "danger")
                else:
                    record_communication(kind, record, "whatsapp", "follow_up", number, ref,
                                         body, "prepared", current_user.id)
                    return redirect(link)
        else:
            abort(400)
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to save the communication record. Check history before retrying.", "danger")
    return redirect(target)


@admin_bp.route("/<any(messages,enquiries):kind>/<int:id>/history/<int:entry_id>/confirm", methods=["POST"])
@login_required
def confirm_whatsapp(kind, id, entry_id):
    record = get_record(kind, id)
    if not FlaskForm().validate_on_submit():
        abort(400)
    entry = history_query(kind, record).filter_by(id=entry_id, channel="whatsapp", state="prepared").first_or_404()
    entry.state = "manual_sent"
    if record.status != "closed":
        record.status = "responded"
    db.session.commit()
    flash("WhatsApp follow-up marked sent by you. Delivery is not verified.", "success")
    return redirect(url_for("admin.communication_detail", kind=kind, id=id))


@admin_bp.route("/<any(messages,enquiries):kind>/<int:id>/purge", methods=["POST"])
@login_required
def communication_purge(kind, id):
    if getattr(current_user, "role", None) != "owner":
        abort(403)
    target = url_for("admin.communication_detail", kind=kind, id=id, _anchor="request-cleanup")
    if not FlaskForm().validate_on_submit():
        flash("Your confirmation session expired. Refresh and confirm deletion again.", "warning")
        return redirect(target, code=303)
    record = get_record(kind, id)
    if request.form.get("confirmation", "").strip() != reference(kind, record):
        flash("The request reference did not match. Nothing was deleted. Please confirm again.", "warning")
        return redirect(target, code=303)
    if request.form.get("retention_confirmed") != "yes":
        flash("Confirm that required business records have been retained before deleting.", "warning")
        return redirect(target, code=303)
    try:
        files_failed = purge_request(kind, id)
    except CleanupBlocked as exc:
        db.session.rollback()
        flash(str(exc), "warning")
        return redirect(url_for("admin.communication_detail", kind=kind, id=id))
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to delete the request. Refresh and check its current state.", "danger")
        return redirect(url_for("admin.communication_detail", kind=kind, id=id))
    flash("Request and CMS conversation permanently deleted." if not files_failed else
          "Request removed from the CMS, but private file cleanup failed. Owner storage review required.",
          "success" if not files_failed else "warning")
    return redirect(url_for("admin.enquiry_list" if kind == "enquiries" else "admin.contact_messages"))


@admin_bp.errorhandler(CSRFError)
def communication_csrf_error(error):
    # Global CSRF protection runs before the route; never bypass its rejection.
    if (request.endpoint == "admin.communication_purge"
            and current_user.is_authenticated and current_user.is_active
            and getattr(current_user, "role", None) == "owner"):
        flash("Your security token expired or was invalid. Nothing was deleted. Confirm again.", "warning")
        return redirect(url_for("admin.communication_detail", **request.view_args,
                                _anchor="request-cleanup"), code=303)
    return error
