from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import current_user, login_required, login_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField
from wtforms.validators import DataRequired, Length, Email, Regexp, EqualTo
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from app.services.staff_management import change_staff, STAFF_ROLES
from app.admin import admin_bp
from app.extensions import db
from app.models import Admin
from app.models.admin_security import AdminActivity
from app.services.admin_security import ROLES, reserve_attempt, refund_verified_attempt, retry_seconds, log_event
from app.services.admin_mfa import consume_code, start_session
from app.services.staff_invites import issue, eligible, digest
from app.models.staff_invitation import StaffInvitation
from app.services.communications import mail_ready, smtp_send, email_address, smtp_failure_reason
from app.services.release_checks import production_mode, public_origin
from app.admin.staff_enrollment import private_page, enrollment_transport
from flask import current_app
import secrets
import smtplib
import time
from sqlalchemy import delete, update

class NewAccount(FlaskForm):
    username=StringField("Username",validators=[DataRequired(),Length(3,80),Regexp(r"^[A-Za-z0-9_.-]+$")])
    email=StringField("Email",validators=[DataRequired(),Email(),Length(max=120)])
    full_name=StringField("Full name",validators=[DataRequired(),Length(max=120)])
    role=SelectField("Role",choices=[("sales",ROLES["sales"]),("catalogue",ROLES["catalogue"])],validators=[DataRequired()])


class PasswordChange(FlaskForm):
    current=PasswordField("Current password",validators=[DataRequired(),Length(max=256)])
    password=PasswordField("New password",validators=[DataRequired(),Length(12,128)])
    confirm=PasswordField("Confirm new password",validators=[DataRequired(),EqualTo("password")])
    otp=PasswordField("Fresh authenticator code",validators=[DataRequired(),Regexp(r"^[0-9]{6}$")])

def send_invitation(admin):
    if not enrollment_transport() or not mail_ready():
        flash("Invitation delivery requires a trusted local connection or HTTPS and configured SMTP.","danger")
        return redirect(url_for("admin.manage_accounts"))
    origin=public_origin(current_app) if production_mode() else "http://127.0.0.1:5000"
    if not origin:
        abort(503)
    try:
        token,otp=issue(admin)
    except ValueError as exc:
        flash(str(exc),"danger")
        return redirect(url_for("admin.manage_accounts"))
    activity("staff_invitation_issued",f"admin_id={admin.id}")
    db.session.commit()
    try:
        smtp_send(admin.email,"BEST CONTROL CMS | Staff enrollment code",
            "Your staff enrollment code is "+otp+". It expires in 30 minutes. Your owner will provide a separate invitation link. Never share this code.",purpose="security")
    except (OSError,smtplib.SMTPException,ValueError) as exc:
        db.session.execute(delete(StaffInvitation).where(StaffInvitation.token_hash==digest(token)))
        activity("staff_invitation_delivery_failed",f"admin_id={admin.id}")
        db.session.commit()
        reason=smtp_failure_reason(exc)
        current_app.logger.warning("Staff invitation SMTP failure for account %s: %s",admin.id,reason)
        flash(reason+" The invitation was revoked. Retry after correcting the issue.","danger")
        return redirect(url_for("admin.manage_accounts"))
    activity("staff_invitation_email_accepted",f"admin_id={admin.id}")
    db.session.commit()
    current_app.logger.info("Staff invitation email accepted by SMTP for account %s; inbox delivery unconfirmed",admin.id)
    return private_page("admin/security/invitation.html",link=origin+url_for("admin.staff_enroll")+"#"+token,employee=admin.full_name,recipient=admin.email)

def activity(event,target=""):
    db.session.add(AdminActivity(actor_id=current_user.id,event=event,target=target))

@admin_bp.route("/security/accounts",methods=["GET","POST"])
@login_required
def manage_accounts():
    if current_user.role!="owner":
        abort(403)
    form=NewAccount()
    if request.method=="POST":
        action=request.form.get("action")
        if action not in ("create","disable","enable","role","invite","revoke_invite","email","remove"):
            abort(400)
        target_id=request.form.get("id",type=int)
        retry=url_for("admin.manage_accounts",view="create") if action=="create" else url_for("admin.manage_accounts",member=target_id,view=action)
        if not FlaskForm().validate_on_submit():
            abort(400)
        password=request.form.get("owner_password","")
        ticket=reserve_attempt(current_user.username,scope="owner")
        if ticket is None:
            flash(f"Too many verification attempts or verification temporarily unavailable. Try again in {retry_seconds()} seconds.","warning")
            return redirect(retry)
        if len(password)>256 or not current_user.check_password(password) or not consume_code(current_user,request.form.get("owner_otp","")):
            log_event("step_up_failed",current_user.id,"account management")
            flash("Use your own owner password and a new code from your authenticator app. A code already used for login or another action cannot be reused.","danger")
            return redirect(retry)
        refund_verified_attempt(ticket)
        if action=="create" and form.validate_on_submit():
            if form.username.data.lower().startswith("removed-"):
                flash("This username prefix is reserved.","danger")
                return redirect(url_for("admin.manage_accounts"))
            try:
                address=email_address(form.email.data)
            except ValueError:
                flash("Enter a valid email address.","danger")
                return redirect(url_for("admin.manage_accounts"))
            if len(address)>120 or Admin.query.filter(db.func.lower(Admin.email)==address.lower()).first():
                flash("Email is too long or already assigned.","danger")
                return redirect(url_for("admin.manage_accounts"))
            admin=Admin(username=form.username.data,email=address,full_name=form.full_name.data,role=form.role.data)
            admin.set_password(secrets.token_urlsafe(48))
            try:
                db.session.add(admin)
                db.session.flush()
                activity("account_created",f"admin_id={admin.id};role={admin.role}")
                db.session.commit()
                return send_invitation(admin)
            except IntegrityError:
                db.session.rollback()
                flash("Username or email already exists.","danger")
            return redirect(url_for("admin.manage_accounts"))
        if action in ("disable","enable","role","invite","revoke_invite","email","remove"):
            if not FlaskForm().validate_on_submit():
                abort(400)
            admin=db.get_or_404(Admin,request.form.get("id",type=int) or 0)
            # Existing owner accounts are never modified by another account in this UI.
            if admin.id==current_user.id or admin.role not in STAFF_ROLES:
                abort(403)
            if action in ("email","remove"):
                ident=admin.id
                try:
                    change_staff(admin,action,request.form.get("new_email" if action=="email" else "confirm_username",""))
                    activity("staff_email_changed" if action=="email" else "staff_removed",f"admin_id={ident}; credentials revoked")
                    db.session.commit()
                except ValueError as exc:
                    db.session.rollback()
                    flash(str(exc),"danger")
                    return redirect(retry)
                except SQLAlchemyError:
                    db.session.rollback()
                    flash("Account update could not be saved. Reload and retry.","danger")
                    return redirect(retry)
                else:
                    flash("Email corrected. Enable if needed and issue a new invitation." if action=="email" else "Employee login permanently removed. Business history retained.","success")
                return redirect(url_for("admin.manage_accounts"))
            if action=="invite":
                return send_invitation(admin)
            if action=="revoke_invite":
                db.session.execute(delete(StaffInvitation).where(StaffInvitation.admin_id==admin.id))
                activity("staff_invitation_revoked",f"admin_id={admin.id}")
                db.session.commit()
                flash("Invitation revoked.","success")
                return redirect(url_for("admin.manage_accounts"))
            if action=="role":
                role=request.form.get("role")
                if role not in STAFF_ROLES:
                    abort(400)
                values={"role":role}
            else:
                values={"is_active":action=="enable"}
            # A stale enable or role change must never resurrect a removed account.
            ident=admin.id
            changed=db.session.execute(update(Admin).where(Admin.id==ident,Admin.role.in_(STAFF_ROLES),Admin.auth_version==admin.auth_version).values(**values,auth_version=Admin.auth_version+1).execution_options(synchronize_session=False))
            if changed.rowcount!=1:
                db.session.rollback()
                flash("Account changed. Reload and try again.","danger")
                return redirect(url_for("admin.manage_accounts"))
            db.session.execute(delete(StaffInvitation).where(StaffInvitation.admin_id==ident))
            activity("account_"+action,f"admin_id={ident}")
            db.session.commit()
            flash("Account updated. Existing sessions revoked.","success")
            return redirect(url_for("admin.manage_accounts"))
        if action!="create":
            abort(400)
    accounts=Admin.query.filter(Admin.role!="removed").order_by(Admin.id).all()
    now=int(time.time())
    versions={user.id:user.auth_version for user in accounts}
    pending={item.admin_id for item in StaffInvitation.query.filter(StaffInvitation.expires>now).all()
             if versions.get(item.admin_id)==item.version and (item.proof_hash or item.attempts<5) and item.mfa_attempts<5}
    def state(user):
        if not user.is_active:
            return "disabled"
        if user.mfa_secret and user.email_verified_at:
            return "ready"
        return "invited" if user.id in pending else "pending"
    states={user.id:state(user) for user in accounts}
    counts={"all":len(accounts),"ready":sum(v=="ready" for v in states.values()),
            "pending":sum(v in ("invited","pending") for v in states.values()),"disabled":sum(v=="disabled" for v in states.values())}
    view=request.args.get("view","")
    selected=None
    if view in ("role","enable","disable","invite","revoke_invite","email","remove"):
        selected=db.get_or_404(Admin,request.args.get("member",type=int) or 0)
        if selected.role not in STAFF_ROLES or selected.id==current_user.id:
            abort(403)
    elif view not in ("","create"):
        abort(404)
    if request.method=="POST" and action=="create":
        view="create"
    search=request.args.get("q","").strip()[:120]
    status=request.args.get("status","all")
    if status not in counts:
        status="all"
    shown=[user for user in accounts if (not search or search.casefold() in " ".join((user.full_name,user.username,user.email)).casefold())
           and (status=="all" or states[user.id]==status or status=="pending" and states[user.id]=="invited")]
    return render_template("admin/security/accounts.html",form=form,accounts=shown,roles=ROLES,
                           states=states,counts=counts,view=view,selected=selected,search=search,status=status)

@admin_bp.route("/security/account",methods=["GET","POST"])
@login_required
def account_security():
    form=PasswordChange()
    if form.validate_on_submit():
        ticket=reserve_attempt(current_user.username,scope="password")
        if ticket is None:
            flash(f"Too many verification attempts or verification temporarily unavailable. Try again in {retry_seconds()} seconds.","warning")
        elif not current_user.check_password(form.current.data) or not consume_code(current_user,form.otp.data):
            log_event("step_up_failed",current_user.id,"password change")
            flash("Current password or fresh authenticator code is incorrect.","danger")
        else:
            refund_verified_attempt(ticket)
            current_user.set_password(form.password.data)
            activity("password_changed")
            db.session.commit()
            start_session(current_user)
            flash("Password changed. Other sessions revoked.","success")
            return redirect(url_for("admin.account_security"))
    return render_template("admin/security/password.html",form=form)

@admin_bp.route("/security/activity")
@login_required
def activity_log():
    if current_user.role!="owner":
        abort(403)
    page=AdminActivity.query.order_by(AdminActivity.created_at.desc(),AdminActivity.id.desc()).paginate(page=max(1,request.args.get("page",1,type=int)),per_page=50,error_out=False)
    return render_template("admin/security/activity.html",page=page)
