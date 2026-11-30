from flask import render_template, redirect, url_for, flash, request, abort
from flask_login import current_user, login_required, login_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField
from wtforms.validators import DataRequired, Length, Email, Regexp, EqualTo
from sqlalchemy.exc import IntegrityError
from app.admin import admin_bp
from app.extensions import db
from app.models import Admin
from app.models.admin_security import AdminActivity
from app.services.admin_security import ROLES, login_budget, log_event
from app.services.admin_mfa import consume_code, start_session

class NewAccount(FlaskForm):
    username=StringField("Username",validators=[DataRequired(),Length(3,80),Regexp(r"^[A-Za-z0-9_.-]+$")])
    email=StringField("Email",validators=[DataRequired(),Email(),Length(max=120)])
    full_name=StringField("Full name",validators=[DataRequired(),Length(max=120)])
    role=SelectField("Role",choices=[("sales",ROLES["sales"]),("catalogue",ROLES["catalogue"])],validators=[DataRequired()])
    password=PasswordField("Initial password",validators=[DataRequired(),Length(12,128)])

class PasswordChange(FlaskForm):
    current=PasswordField("Current password",validators=[DataRequired(),Length(max=256)])
    password=PasswordField("New password",validators=[DataRequired(),Length(12,128)])
    confirm=PasswordField("Confirm new password",validators=[DataRequired(),EqualTo("password")])
    otp=PasswordField("Fresh authenticator code",validators=[DataRequired(),Regexp(r"^[0-9]{6}$")])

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
        if not FlaskForm().validate_on_submit():
            abort(400)
        password=request.form.get("owner_password","")
        if not login_budget(current_user.username):
            flash("Too many verification attempts. Try again later.","warning")
            return redirect(url_for("admin.manage_accounts"))
        if len(password)>256 or not current_user.check_password(password) or not consume_code(current_user,request.form.get("owner_otp","")):
            log_event("step_up_failed",current_user.id,"account management")
            flash("Owner password or fresh authenticator code is incorrect.","danger")
            return redirect(url_for("admin.manage_accounts"))
        if action=="create" and form.validate_on_submit():
            admin=Admin(username=form.username.data,email=form.email.data,full_name=form.full_name.data,role=form.role.data)
            admin.set_password(form.password.data)
            try:
                db.session.add(admin)
                db.session.flush()
                activity("account_created",f"admin_id={admin.id};role={admin.role}")
                db.session.commit()
                flash("Staff account created. Complete email and authenticator enrollment from the trusted server terminal before the first login.","success")
            except IntegrityError:
                db.session.rollback()
                flash("Username or email already exists.","danger")
            return redirect(url_for("admin.manage_accounts"))
        if action in ("disable","enable","role"):
            if not FlaskForm().validate_on_submit():
                abort(400)
            admin=db.get_or_404(Admin,request.form.get("id",type=int) or 0)
            # Existing owner accounts are never modified by another account in this UI.
            if admin.id==current_user.id or admin.role=="owner":
                abort(403)
            if action=="role":
                role=request.form.get("role")
                if role not in ("sales","catalogue"):
                    abort(400)
                admin.role=role
            else:
                admin.is_active=action=="enable"
            admin.auth_version+=1
            activity("account_"+action,f"admin_id={admin.id};role={admin.role}")
            db.session.commit()
            flash("Account updated. Existing sessions revoked.","success")
            return redirect(url_for("admin.manage_accounts"))
        if action!="create":
            abort(400)
    return render_template("admin/security/accounts.html",form=form,accounts=Admin.query.order_by(Admin.id).all(),roles=ROLES)

@admin_bp.route("/security/account",methods=["GET","POST"])
@login_required
def account_security():
    form=PasswordChange()
    if form.validate_on_submit():
        if not login_budget(current_user.username):
            flash("Too many verification attempts. Try again later.","warning")
        elif not current_user.check_password(form.current.data) or not consume_code(current_user,form.otp.data):
            log_event("step_up_failed",current_user.id,"password change")
            flash("Current password or fresh authenticator code is incorrect.","danger")
        else:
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
