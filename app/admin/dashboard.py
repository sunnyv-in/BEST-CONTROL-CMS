from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from flask import render_template
from flask_login import login_required
from sqlalchemy import func, exists, select
from sqlalchemy.orm import aliased
from app.admin import admin_bp
from app.extensions import db
from app.models import (Category, Product, ProductImage, CompanyMedia, ContactMessage,
                        QuoteRequest, CommercialQuote, EnquiryAttachment, Certificate)
from app.services.communications import mail_ready
from app.services.quotation_pdf import inr

def status_counts(model, *filters):
    return dict(db.session.query(model.status, func.count(model.id)).filter(*filters).group_by(model.status).all())

def latest_quote_values():
    # Only current revision-chain leaves; never count draft or superseded offers as revenue.
    child = aliased(CommercialQuote)
    rows = CommercialQuote.query.filter(CommercialQuote.archived_at.is_(None),
        CommercialQuote.status.in_(("issued","sent","accepted")),
        ~exists(select(child.id).where(child.previous_id==CommercialQuote.id))).all()
    amounts = {"open":Decimal("0"),"accepted":Decimal("0")}
    invalid = 0
    today = datetime.now().date().isoformat()
    for quote in rows:
        try:
            amount = Decimal(str(quote.payload["total"]))
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid amount")
            if quote.status=="accepted":
                amounts["accepted"] += amount
            elif quote.payload["valid_until"] >= today:
                amounts["open"] += amount
        except (KeyError, TypeError, ValueError, InvalidOperation):
            invalid += 1
    return amounts, invalid

@admin_bp.route("/")
@login_required
def dashboard():
    enquiries = status_counts(QuoteRequest)
    messages = status_counts(ContactMessage)
    quotes = status_counts(CommercialQuote,CommercialQuote.archived_at.is_(None))
    amounts, invalid = latest_quote_values()
    stats = dict(products=Product.query.count(),published=Product.query.filter_by(published=True).count(),
                 categories=Category.query.count(),gallery=ProductImage.query.count(),
                 company_media=CompanyMedia.query.count(),certificates=Certificate.query.filter_by(is_public=True,is_active=True).count(),
                 attachments=EnquiryAttachment.query.count(),new_enquiries=enquiries.get("new",0),
                 new_messages=messages.get("new",0),drafts=quotes.get("draft",0),
                 accepted=quotes.get("accepted",0),open_quotes=quotes.get("issued",0)+quotes.get("sent",0))
    recent=[]
    for kind,model in (("enquiries",QuoteRequest),("messages",ContactMessage)):
        for item in model.query.order_by(model.created_at.desc(),model.id.desc()).limit(6):
            recent.append(dict(kind=kind,id=item.id,created=item.created_at,status=item.status,
                reference=("BC-" if kind=="enquiries" else "MSG-")+f"{item.id:06d}",
                name=item.customer_name if kind=="enquiries" else item.name,
                subject=(item.product.name if item.product else "Custom transformer") if kind=="enquiries" else item.subject))
    recent.sort(key=lambda item:item["created"],reverse=True)
    # Seven calendar days, UTC, based on incoming requests.
    today=datetime.utcnow().date()
    days=[today-timedelta(days=n) for n in range(6,-1,-1)]
    trend=[]
    for day in days:
        start=datetime.combine(day,datetime.min.time())
        end=start+timedelta(days=1)
        trend.append(dict(label=day.strftime("%a"),enquiries=QuoteRequest.query.filter(QuoteRequest.created_at>=start,QuoteRequest.created_at<end).count(),
                          messages=ContactMessage.query.filter(ContactMessage.created_at>=start,ContactMessage.created_at<end).count()))
    peak=max([1]+[max(d["enquiries"],d["messages"]) for d in trend])
    return render_template("admin/dashboard/index.html",stats=stats,enquiries=enquiries,messages=messages,quotes=quotes,
        recent=recent[:8],trend=trend,peak=peak,amounts=amounts,invalid_amounts=invalid,format_inr=inr,mail_ready=mail_ready())
