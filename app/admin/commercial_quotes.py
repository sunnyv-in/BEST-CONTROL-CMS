import copy
import os
from datetime import date, timedelta
from io import BytesIO
from flask import render_template, request, redirect, url_for, flash, abort, send_file, current_app
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import or_, delete, exists, select
from sqlalchemy.orm import aliased
from app.admin import admin_bp
from app.extensions import db
from app.models import CommercialQuote, QuoteRequest
from app.services.company_settings import company_settings
from app.services.quotation_pricing import calculate, validate_validity
from app.services.quotation_pdf import quotation_pdf, inr
from app.services.quotation_terms import MARKET_PRICE_NOTICE, price_notice
from app.services.quotation_numbering import reserve_quote_number
from app.services.communications import deliver, mail_ready, now

def csrf():
    if not FlaskForm().validate_on_submit():
        abort(400)

def detail_url(quote):
    return url_for("admin.commercial_quote_detail", id=quote.id)

def save():
    try:
        db.session.commit()
        return True
    except SQLAlchemyError:
        db.session.rollback()
        flash("Unable to save quotation. Refresh and check its current state.", "danger")
        return False

def purge_conditions():
    child = aliased(CommercialQuote)
    return (CommercialQuote.archived_at.is_not(None), CommercialQuote.status == "draft",
            CommercialQuote.issued_at.is_(None), CommercialQuote.previous_id.is_(None),
            ~exists(select(child.id).where(child.previous_id == CommercialQuote.id)))

def eligible_for_purge(id):
    return db.session.query(CommercialQuote.id).filter(CommercialQuote.id == id, *purge_conditions()).first() is not None

@admin_bp.route("/quotations")
@login_required
def commercial_quotes():
    statuses = ("draft", "issued", "sent", "accepted", "rejected", "expired")
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip()[:150]
    view = "trash" if request.args.get("view") == "trash" else "active"
    active_count = CommercialQuote.query.filter(CommercialQuote.archived_at.is_(None)).count()
    trash_count = CommercialQuote.query.filter(CommercialQuote.archived_at.is_not(None)).count()
    query = CommercialQuote.query.filter(CommercialQuote.archived_at.is_not(None) if view == "trash" else CommercialQuote.archived_at.is_(None))
    if status in statuses:
        query = query.filter_by(status=status)
    if search:
        fields = [CommercialQuote.payload["customer"]["name"].as_string(),
                  CommercialQuote.payload["customer"]["company"].as_string()]
        conditions = [field.icontains(search, autoescape=True) for field in fields]
        ref = search.upper().removeprefix("BCQ-")
        if ref.isascii() and ref.isdigit() and len(ref) <= 9:
            conditions.append(CommercialQuote.id == int(ref))
        query = query.filter(or_(*conditions))
    pagination = query.order_by(CommercialQuote.id.desc()).paginate(
        page=max(1, request.args.get("page", 1, type=int)), per_page=25)
    return render_template("admin/quotations/index.html", pagination=pagination,
                           statuses=statuses, status=status, q=search, format_inr=inr,
                           development_cleanup=os.getenv('APP_ENV','').strip().lower()=='development',
                           view=view, active_count=active_count, trash_count=trash_count, form=FlaskForm(),
                           purge_ids={row.id for row in db.session.query(CommercialQuote.id).filter(*purge_conditions()).all()} if view=="trash" else set())

@admin_bp.route("/enquiries/<int:id>/quotation", methods=["POST"])
@login_required
def new_commercial_quote(id):
    csrf()
    enquiry = db.get_or_404(QuoteRequest, id)
    seller = company_settings()
    data = calculate([dict(description=enquiry.product.name if enquiry.product else "Custom transformer",
                          model=enquiry.product.model_number or "" if enquiry.product else "",
                          quantity=enquiry.quantity, unit_price="0", discount="0", gst="0", hsn="")], "none")
    data.update(customer=dict(name=enquiry.customer_name, company=enquiry.company_name or "", email=enquiry.email,
                              phone=enquiry.phone, address="", gstin=""),
                seller=dict(address=(seller.office_address or seller.factory_address or "") if seller else "",
                            email=seller.sales_email or "" if seller else "", phone=seller.sales_phone or "" if seller else "", gstin=(seller.gstin or "") if seller else ""),
                payment_terms="", delivery_terms="", notes="", market_price_notice=MARKET_PRICE_NOTICE, valid_until=(date.today()+timedelta(days=30)).isoformat())
    number = reserve_quote_number()
    if db.session.query(QuoteRequest.id).filter_by(id=id).scalar() is None:
        db.session.rollback()
        abort(404)
    quote = CommercialQuote(id=number, enquiry_id=id, payload=data, status="draft")
    db.session.add(quote)
    if save():
        return redirect(detail_url(quote))
    return redirect(url_for("admin.communication_detail",kind="enquiries",id=id))

@admin_bp.route("/quotations/<int:id>", methods=["GET","POST"])
@login_required
def commercial_quote_detail(id):
    quote = db.get_or_404(CommercialQuote, id)
    if request.method == "POST":
        csrf()
        if quote.archived_at is not None:
            abort(409)
        action = request.form.get("action")
        if action == "save":
            if quote.status != "draft":
                abort(409)
            try:
                names = ["description","model","hsn","quantity","unit_price","discount","gst"]
                columns = [request.form.getlist(name) for name in names]
                if len({len(c) for c in columns}) != 1:
                    raise ValueError("Invalid line item data.")
                payload = calculate([dict(zip(names,row)) for row in zip(*columns)],request.form.get("tax_mode"))
                payload["valid_until"] = validate_validity(request.form.get("valid_until"))
                def bounded(name, length):
                    val = request.form.get(name,"").strip()
                    if len(val)>length:
                        raise ValueError(f"{name.replace('_',' ')} is too long.")
                    return val
                for name in ("payment_terms","delivery_terms","notes"):
                    payload[name] = bounded(name,2000)
                payload["customer"] = dict(quote.payload["customer"], address=bounded("customer_address",500), gstin=bounded("customer_gstin",15))
                payload["seller"] = dict(quote.payload["seller"], address=bounded("seller_address",500), gstin=bounded("seller_gstin",15))
                payload["market_price_notice"] = MARKET_PRICE_NOTICE
                quote.payload = payload
                if save():
                    flash("Draft saved and totals recalculated.", "success")
            except ValueError as exc:
                flash(str(exc), "danger")
                # Keep the last valid saved draft.
        elif action == "issue":
            if quote.status != "draft":
                abort(409)
            try:
                validate_validity(quote.payload["valid_until"])
                if any(float(row["unit_price"]) <= 0 for row in quote.payload["items"]):
                    raise ValueError("Enter a positive price for every item before issuing.")
                if not quote.payload["seller"]["address"] or not quote.payload["payment_terms"] or not quote.payload["delivery_terms"]:
                    raise ValueError("Complete supplier address, payment terms and delivery terms before issuing.")
                if quote.payload["tax_mode"] != "none" and not quote.payload["seller"]["gstin"]:
                    raise ValueError("Enter supplier GSTIN when charging GST.")
                quote.payload = dict(quote.payload, market_price_notice=MARKET_PRICE_NOTICE)
                quote.issued_at = now()
                quote.status = "issued"
                if save():
                    flash("Quotation issued. Its commercial details are now locked.", "success")
            except ValueError as exc:
                flash(str(exc), "danger")
        elif action == "revision":
            if quote.status == "draft" or CommercialQuote.query.filter_by(previous_id=quote.id).first():
                abort(409)
            new = CommercialQuote(id=reserve_quote_number(), enquiry_id=quote.enquiry_id,previous_id=quote.id,
                                  payload=dict(copy.deepcopy(quote.payload), market_price_notice=MARKET_PRICE_NOTICE),status="draft")
            db.session.add(new)
            if save():
                return redirect(detail_url(new))
        elif action == "send":
            if quote.status not in ("issued","sent") or not mail_ready():
                abort(409)
            if quote.payload["customer"]["email"] != quote.enquiry.email:
                flash("Customer email has changed. Create a reviewed replacement quotation.", "danger")
            elif quote.payload["valid_until"] < date.today().isoformat():
                flash("This quotation has expired. Create a revision.", "danger")
            else:
                try:
                    state = deliver("enquiries",quote.enquiry,"quotation",f"BEST CONTROL | Quotation {quote.number}",
                                    f"Hello {quote.payload['customer']['name']},\n\nPlease find attached our commercial quotation {quote.number}.\n\nQuotation total: INR {inr(quote.payload['total'])}\nValid until: {quote.payload['valid_until']}\n\n{price_notice(quote.payload, quote.status)}\n\nPlease reply to this email if you have questions or would like to discuss your requirements.\n\nRegards,\nBEST CONTROL\nWe Knit the Power",
                                    current_user.id, attachment=(quote.number+".pdf",quotation_pdf(quote)),
                                    quotation_summary={"number": quote.number, "customer": quote.payload["customer"]["company"] or quote.payload["customer"]["name"],
                                                       "total": inr(quote.payload["total"]), "valid_until": quote.payload["valid_until"]})
                    if state == "accepted":
                        quote.status = "sent"
                        save()
                        flash("Quotation accepted by the mail server.", "success")
                    else:
                        flash("Email not confirmed. Check enquiry history before retrying.", "danger")
                except (SQLAlchemyError,ValueError,OSError):
                    db.session.rollback()
                    current_app.logger.warning("Quotation send failed for %s",id)
                    flash("Could not confirm sending. Check history before retrying.", "danger")
        elif action in ("accepted","rejected","expired"):
            if quote.status not in ("issued","sent"):
                abort(409)
            if action == "expired" and quote.payload["valid_until"] >= date.today().isoformat():
                flash("Quotation validity has not ended.", "warning")
            else:
                quote.status = action
                save()
        else:
            abort(400)
        return redirect(detail_url(quote))
    return render_template("admin/quotations/detail.html",quote=quote,form=FlaskForm(),mail_ready=mail_ready(),
                           successor=CommercialQuote.query.filter_by(previous_id=id).first(), format_inr=inr,
                           can_purge=eligible_for_purge(id), market_notice=price_notice(quote.payload, quote.status))

@admin_bp.route("/quotations/<int:id>/trash", methods=["POST"])
@login_required
def commercial_quote_trash(id):
    csrf()
    quote = db.get_or_404(CommercialQuote, id)
    if quote.archived_at is None:
        quote.archived_at = now()
        quote.archived_by = current_user.id
        if save():
            flash(f"{quote.number} moved to Trash. Original enquiry and revisions retained.", "success")
    return redirect(url_for("admin.commercial_quotes"))

@admin_bp.route("/quotations/<int:id>/restore", methods=["POST"])
@login_required
def commercial_quote_restore(id):
    csrf()
    quote = db.get_or_404(CommercialQuote, id)
    if quote.archived_at is not None:
        quote.archived_at = None
        quote.archived_by = None
        if save():
            flash(f"{quote.number} restored with its original status.", "success")
    return redirect(url_for("admin.commercial_quotes", view="trash"))

@admin_bp.route("/quotations/<int:id>/purge", methods=["POST"])
@login_required
def commercial_quote_purge(id):
    csrf()
    quote = db.get_or_404(CommercialQuote, id)
    number = quote.number
    if request.form.get("confirmation") != number:
        abort(400)
    # Advance the high-water mark before any deletion, serializing with allocations.
    reserve_quote_number(increment=0)
    result = db.session.execute(delete(CommercialQuote).where(
        CommercialQuote.id == id, *purge_conditions()).execution_options(synchronize_session=False))
    if result.rowcount != 1:
        db.session.rollback()
        abort(409)
    if save():
        flash(f"{number} permanently deleted. Its reference number will not be reused.", "success")
    return redirect(url_for("admin.commercial_quotes", view="trash"))

@admin_bp.route("/quotations/<int:id>/pdf")
@login_required
def commercial_quote_pdf(id):
    quote = db.get_or_404(CommercialQuote, id)
    response = send_file(BytesIO(quotation_pdf(quote)),mimetype="application/pdf",as_attachment=True,
                         download_name=quote.number+".pdf",max_age=0)
    response.headers["Cache-Control"]="private, no-store"
    return response
