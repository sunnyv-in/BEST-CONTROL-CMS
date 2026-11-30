"""Explicit least-privilege route policy and persistent login throttling."""
import hashlib
import hmac
import time
from flask import current_app, request, abort, redirect, url_for, g
from flask_login import current_user
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError
from app.extensions import db, login_manager
from app.models.admin_security import LoginBucket, AdminActivity

SALES=frozenset("""enquiry_list update_enquiry contact_messages update_contact_message communication_detail enquiry_attachment_download communication_reply confirm_whatsapp commercial_quotes new_commercial_quote commercial_quote_detail commercial_quote_trash commercial_quote_restore commercial_quote_pdf""".split())
CATALOGUE=frozenset("""product_list new_product create_product edit_product update_product_route delete_product gallery category_list create_category edit_category delete_category industry_list create_industry edit_industry delete_industry company_media_list create_company_media edit_company_media delete_company_media certificate_list create_certificate edit_certificate delete_certificate testimonial_list create_testimonial edit_testimonial delete_testimonial manage_product_documents download_product_document create_specification delete_specification specification_list create_specification_library edit_specification_library delete_specification_library""".split())
COMMON=frozenset(("dashboard","logout","account_security"))
ROLES={"owner":"Owner / full access","sales":"Sales & quotations","catalogue":"Catalogue & content"}

def allowed(role,endpoint):
    name=(endpoint or "").removeprefix("admin.")
    return role=="owner" or name in COMMON or (role=="sales" and name in SALES) or (role=="catalogue" and name in CATALOGUE)

def landing(role):
    return {"sales":"admin.enquiry_list","catalogue":"admin.product_list"}.get(role,"admin.dashboard")

def guard():
    g.security_actor=None
    if current_app.testing and current_app.config.get("LOGIN_DISABLED"):
        return None
    if request.endpoint in ("admin.login","admin.staff_enroll") or request.endpoint is None:
        return None
    if not current_user.is_authenticated or not current_user.is_active:
        return login_manager.unauthorized()
    if not allowed(current_user.role,request.endpoint):
        abort(403)
    if request.endpoint=="admin.dashboard" and current_user.role!="owner":
        return redirect(url_for(landing(current_user.role)))
    g.security_actor=current_user.id

def log_event(event,actor=None,target="",status=None):
    db.session.add(AdminActivity(actor_id=actor,event=event,target=str(target)[:200],status=status))
    db.session.commit()

def audit_response(response):
    # Request-level trace, not a claim that a business transaction succeeded.
    actor=getattr(g,"security_actor",None)
    if actor and request.method=="POST" and request.endpoint not in ("admin.logout","admin.account_security","admin.manage_accounts"):
        try:
            # IDs only; no request bodies, passwords, customer data or query strings.
            ids=" ".join(f"{k}={v}" for k,v in (request.view_args or {}).items() if isinstance(v,int))
            # Close the route transaction without persisting any forgotten changes.
            db.session.rollback()
            with db.engine.begin() as connection:
                connection.execute(AdminActivity.__table__.insert().values(actor_id=actor,event="admin_post",target=((request.endpoint or "")+" "+ids)[:200],status=response.status_code))
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Unable to persist admin request trace")
    return response

WINDOW_SECONDS=900

def retry_seconds(now=None):
    """Seconds until the fixed window resets, without disclosing account state."""
    return WINDOW_SECONDS-int(time.time() if now is None else now)%WINDOW_SECONDS

def reserve_attempt(username,now=None,scope="login"):
    """Atomically reserve one attempt across IP, account and pair buckets.
    A returned ticket can be refunded once by the caller after full MFA succeeds.
    Failed or interrupted verification keeps the reservation.
    """
    if scope not in ("login","owner","password","enrollment"):
        raise ValueError("Unknown authentication scope")
    window=int((time.time() if now is None else now)//WINDOW_SECONDS)
    ip=request.remote_addr or "unknown"
    secret=str(current_app.secret_key).encode()
    name=username.strip().casefold()[:80]
    keys=[("ip:"+ip,20),("pair:"+ip+"|"+name,5),("account:"+name,15)]
    ticket=[]
    try:
        for raw,limit in keys:
            key=hmac.new(secret,(scope+":"+raw).encode(),hashlib.sha256).hexdigest()
            stmt=insert(LoginBucket).values(key=key,window=window,count=1)
            stmt=stmt.on_conflict_do_update(index_elements=["key","window"],set_={"count":LoginBucket.count+1},where=LoginBucket.count<limit).returning(LoginBucket.count)
            if db.session.execute(stmt).scalar_one_or_none() is None:
                db.session.rollback()
                return None
            ticket.append((key,window))
        db.session.query(LoginBucket).filter(LoginBucket.window<window-1).delete()
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Authentication rate limiter unavailable")
        return None
    return ticket

def refund_verified_attempt(ticket):
    """Release only this successful reservation, not other concurrent failures."""
    from sqlalchemy import update
    if not ticket:
        return
    try:
        for key,window in ticket:
            db.session.execute(update(LoginBucket).where(LoginBucket.key==key,
                LoginBucket.window==window,LoginBucket.count>0)
                .values(count=LoginBucket.count-1).execution_options(synchronize_session=False))
        db.session.commit()
        ticket.clear()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception("Unable to refund verified authentication attempt")

def login_budget(username,now=None):
    """Strict non-refundable budget for invitation proof attempts and legacy tests."""
    scope="enrollment" if username.startswith(("staff-invite:","staff-setup:")) else "login"
    return reserve_attempt(username,now,scope) is not None
