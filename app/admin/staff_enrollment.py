from flask import render_template,request,session,redirect,url_for,flash,abort,make_response,current_app
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField
from wtforms.validators import DataRequired,Regexp,Length,EqualTo
from app.admin import admin_bp
from app.services.staff_invites import verify_email,setup_key,activate,digest,TOKEN
from app.services.admin_security import login_budget
from app.services.release_checks import production_mode

class EmailProof(FlaskForm):
    token=PasswordField("Invitation code",validators=[DataRequired(),Regexp(r"^[A-Za-z0-9_-]{43}$")])
    code=PasswordField("Email verification code",validators=[DataRequired(),Regexp(r"^[0-9]{8}$")])

class Setup(FlaskForm):
    password=PasswordField("Create password",validators=[DataRequired(),Length(12,128)])
    confirm=PasswordField("Confirm password",validators=[DataRequired(),EqualTo("password")])
    otp=PasswordField("Authenticator code",validators=[DataRequired(),Regexp(r"^[0-9]{6}$")])

def enrollment_transport():
    # Local development is loopback only; remote enrollment requires HTTPS.
    if production_mode():
        return request.is_secure
    return request.remote_addr in ("127.0.0.1","::1") and request.host.split(":")[0] in ("127.0.0.1","localhost")

def private_page(template,**kwargs):
    response=make_response(render_template(template,**kwargs))
    response.headers.update({"Cache-Control":"private, no-store","Referrer-Policy":"no-referrer",
        "X-Robots-Tag":"noindex, nofollow","X-Frame-Options":"DENY",
        "Content-Security-Policy":"default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self' data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"})
    return response

@admin_bp.route("/staff-enroll",methods=["GET","POST"])
def staff_enroll():
    if not enrollment_transport():
        abort(403)
    if current_user.is_authenticated:
        abort(403)
    proof=session.get("staff_enrollment")
    key=setup_key(proof) if proof else None
    if key:
        form=Setup()
        if form.validate_on_submit():
            if login_budget("staff-setup:"+digest(proof)[:32]) and activate(proof,form.password.data,form.otp.data):
                session.pop("staff_enrollment",None)
                flash("Account activated. Sign in with your new password and the next authenticator code.","success")
                return redirect(url_for("admin.login"))
            flash("Verification failed or the invitation has expired. Check your code or contact the owner.","danger")
            key=setup_key(proof)
            if not key:
                session.pop("staff_enrollment",None)
                return redirect(url_for("admin.staff_enroll"))
        return private_page("admin/auth/staff_enroll.html",form=form,key=key)
    session.pop("staff_enrollment",None)
    form=EmailProof()
    if form.validate_on_submit():
        token=form.token.data
        if login_budget("staff-invite:"+digest(token)[:32]):
            proof=verify_email(token,form.code.data)
            if proof:
                session.clear()
                session["staff_enrollment"]=proof
                return redirect(url_for("admin.staff_enroll"))
        flash("Invitation or verification code is invalid, expired or already used. Ask the owner for a new invitation.","danger")
    return private_page("admin/auth/staff_enroll.html",form=form,key=None)
