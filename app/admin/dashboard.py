from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from flask import render_template
from flask_login import login_required
from sqlalchemy import func
from app.admin import admin_bp
from app.extensions import db
from app.models import (Category, Product, ProductImage, CompanyMedia, ContactMessage,
                        QuoteRequest, CommercialQuote, EnquiryAttachment, Certificate)
from app.services.communications import mail_ready
from app.services.quotation_pdf import inr

def status_counts(model, *filters):
    return dict(db.session.query(model.status, func.count(model.id)).filter(*filters).group_by(model.status).all())

def quotation_summary():
    """One effective accepted amount per revision chain; drafts/rejections do not cancel acceptance."""
    rows = CommercialQuote.query.order_by(CommercialQuote.id).all()
    by_id = {q.id: q for q in rows}
    chains = {}
    for quote in rows:
        root = quote
        visited = {root.id}
        while root.previous_id in by_id and root.previous_id not in visited:
            root = by_id[root.previous_id]
            visited.add(root.id)
        chains.setdefault(root.id, []).append(quote)
    amounts = {"open": Decimal("0"), "accepted": Decimal("0"), "archived_accepted": Decimal("0")}
    counts = {"open": 0, "accepted": 0, "archived_accepted": 0}
    invalid = 0
    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    def add(bucket, quote):
        nonlocal invalid
        counts[bucket] += 1
        try:
            amount = Decimal(str(quote.payload["total"]))
            if not amount.is_finite() or amount < 0:
                raise ValueError("invalid amount")
            amounts[bucket] += amount
        except (KeyError, TypeError, ValueError, InvalidOperation):
            invalid += 1
    for chain in chains.values():
        accepted = [q for q in chain if q.status == "accepted"]
        if accepted:
            latest = accepted[-1]
            add("archived_accepted" if latest.archived_at is not None else "accepted", latest)
        effective = [q for q in chain if q.status != "draft"]
        if effective:
            latest = effective[-1]
            if latest.archived_at is None and latest.status in ("issued", "sent"):
                validity = latest.payload.get("valid_until") if isinstance(latest.payload, dict) else None
                if isinstance(validity, str) and validity >= today:
                    add("open", latest)
                elif not isinstance(validity, str):
                    invalid += 1
    return amounts, counts, invalid

def latest_quote_values():
    amounts, _, invalid = quotation_summary()
    return {key: amounts[key] for key in ("open", "accepted")}, invalid

@admin_bp.route("/")
@login_required
def dashboard():
    enquiries = status_counts(QuoteRequest)
    messages = status_counts(ContactMessage)
    quotes = status_counts(CommercialQuote,CommercialQuote.archived_at.is_(None))
    amounts, value_counts, invalid = quotation_summary()
    archived = status_counts(CommercialQuote, CommercialQuote.archived_at.is_not(None))
    stats = dict(products=Product.query.count(),published=Product.query.filter_by(published=True).count(),
                 categories=Category.query.count(),gallery=ProductImage.query.count(),
                 company_media=CompanyMedia.query.count(),certificates=Certificate.query.filter_by(is_public=True,is_active=True).count(),
                 attachments=EnquiryAttachment.query.count(),new_enquiries=enquiries.get("new",0),
                 new_messages=messages.get("new",0),total_enquiries=sum(enquiries.values()),total_messages=sum(messages.values()),
                 closed_enquiries=enquiries.get("closed",0),closed_messages=messages.get("closed",0),
                 active_quotes=sum(quotes.values()),trash_quotes=sum(archived.values()),drafts=quotes.get("draft",0),
                 accepted=value_counts["accepted"],open_quotes=value_counts["open"])
    recent=[]
    for kind,model in (("enquiries",QuoteRequest),("messages",ContactMessage)):
        for item in model.query.order_by(model.created_at.desc(),model.id.desc()).limit(6):
            recent.append(dict(kind=kind,id=item.id,created=item.created_at,status=item.status,
                reference=("BC-" if kind=="enquiries" else "MSG-")+f"{item.id:06d}",
                name=item.customer_name if kind=="enquiries" else item.name,
                subject=(item.product.name if item.product else "Custom transformer") if kind=="enquiries" else item.subject))
    recent.sort(key=lambda item:item["created"],reverse=True)
    # Seven calendar days in Indian business time; timestamps remain UTC in storage.
    local_zone=timezone(timedelta(hours=5, minutes=30))
    today=datetime.now(local_zone).date()
    days=[today-timedelta(days=n) for n in range(6,-1,-1)]
    trend=[]
    for day in days:
        start=datetime.combine(day,datetime.min.time(),tzinfo=local_zone).astimezone(timezone.utc).replace(tzinfo=None)
        end=start+timedelta(days=1)
        trend.append(dict(label=day.strftime("%a"),enquiries=QuoteRequest.query.filter(QuoteRequest.created_at>=start,QuoteRequest.created_at<end).count(),
                          messages=ContactMessage.query.filter(ContactMessage.created_at>=start,ContactMessage.created_at<end).count()))
    peak=max([1]+[max(d["enquiries"],d["messages"]) for d in trend])
    return render_template("admin/dashboard/index.html",stats=stats,enquiries=enquiries,messages=messages,quotes=quotes,
        recent=recent[:8],trend=trend,peak=peak,amounts=amounts,invalid_amounts=invalid,archived=archived,value_counts=value_counts,format_inr=inr,mail_ready=mail_ready())
