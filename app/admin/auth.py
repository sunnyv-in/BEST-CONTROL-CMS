from flask import render_template, redirect, url_for, flash, abort, request
from flask_login import login_user, logout_user, current_user, login_required
from flask_wtf import FlaskForm
from werkzeug.security import generate_password_hash, check_password_hash
from app.admin import admin_bp
from app.forms import LoginForm
from app.models import Admin
from app.services.admin_security import login_budget, log_event, landing

# Equal-cost password verification when the username does not exist.
DUMMY_HASH=generate_password_hash("non-account-placeholder")

@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(landing(current_user.role)))
    form=LoginForm()
    if form.validate_on_submit():
        if not login_budget(form.username.data):
            flash("Too many attempts. Try again after the 15-minute limit resets.","warning")
            return render_template("admin/auth/login.html",form=form),429,{"Retry-After":"900"}
        admin=Admin.query.filter_by(username=form.username.data).first()
        valid=check_password_hash(admin.password_hash if admin else DUMMY_HASH,form.password.data)
        if admin and valid and admin.is_active:
            log_event("login_success",admin.id)
            login_user(admin,remember=form.remember.data)
            return redirect(url_for(landing(admin.role)))
        log_event("login_failed",admin.id if admin else None)
        flash("Invalid username or password.","danger")
    return render_template("admin/auth/login.html",form=form)

@admin_bp.route("/logout",methods=["POST"])
@login_required
def logout():
    if not FlaskForm().validate_on_submit():
        abort(400)
    log_event("logout",current_user.id)
    logout_user()
    flash("Logged out successfully.","success")
    return redirect(url_for("admin.login"))
