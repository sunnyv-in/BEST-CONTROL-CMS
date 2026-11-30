from flask import render_template, redirect, url_for, flash, abort, request
from flask_login import login_user, logout_user, current_user, login_required
from flask_wtf import FlaskForm
from werkzeug.security import generate_password_hash, check_password_hash
from app.admin import admin_bp
from app.forms import LoginForm
from app.models import Admin
from app.services.admin_security import reserve_attempt, refund_verified_attempt, retry_seconds, log_event, landing
from app.services.admin_mfa import consume_code, start_session, security_ready

# Equal-cost password verification when the username does not exist.
DUMMY_HASH=generate_password_hash("non-account-placeholder")

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(landing(current_user.role)))
    form=LoginForm()
    if form.validate_on_submit():
        if not security_ready():
            flash("Administrator authentication is not configured. Contact the system owner.","danger")
            return render_template("admin/auth/login.html",form=form),503
        ticket=reserve_attempt(form.username.data)
        if ticket is None:
            seconds=retry_seconds()
            flash(f"Too many attempts or verification temporarily unavailable. Try again in {seconds} seconds.","warning")
            return render_template("admin/auth/login.html",form=form),429,{"Retry-After":str(seconds)}
        admin=Admin.query.filter_by(username=form.username.data).first()
        valid=check_password_hash(admin.password_hash if admin else DUMMY_HASH,form.password.data)
        authenticated_version=admin.get_id() if admin else None
        if admin and valid and admin.is_active and consume_code(admin,form.otp.data):
            refund_verified_attempt(ticket)
            log_event("login_success",admin.id)
            start_session(admin,expected_id=authenticated_version)
            return redirect(url_for(landing(admin.role)))
        log_event("login_failed",admin.id if admin else None)
        flash("Invalid credentials or authenticator code. If your account is not enrolled, contact the owner.","danger")
    return render_template("admin/auth/login.html",form=form)

@admin_bp.route("/logout",methods=["POST"])
@login_required
def logout():
    if not FlaskForm().validate_on_submit():
        abort(400)
    log_event("logout",current_user.id)
    logout_user()
    from flask import session
    session.clear()
    session["_remember"]="clear"
    flash("Logged out successfully.","success")
    return redirect(url_for("admin.login"))
