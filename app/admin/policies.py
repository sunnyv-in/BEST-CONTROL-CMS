from datetime import datetime, timezone
from flask import render_template, redirect, url_for, flash, abort
from flask_login import login_required,current_user
from flask_wtf import FlaskForm
from wtforms import TextAreaField, BooleanField
from wtforms.validators import DataRequired,Length
from app.admin import admin_bp
from app.extensions import db
from app.models.public_policy import PublicPolicy
from app.models.admin_security import AdminActivity

class PolicyForm(FlaskForm):
    privacy=TextAreaField("Privacy notice",validators=[DataRequired(),Length(min=100,max=20000)])
    terms=TextAreaField("Website terms of use",validators=[DataRequired(),Length(min=100,max=20000)])
    reviewed=BooleanField("I have reviewed and approved both texts, including actual data practices, contact details and retention.",validators=[DataRequired()])

@admin_bp.route("/settings/policies",methods=["GET","POST"])
@login_required
def public_policies():
    if current_user.role!="owner":
        abort(403)
    record=db.session.get(PublicPolicy,1)
    from app.services.policy_drafts import PRIVACY_DRAFT, TERMS_DRAFT
    initial = {"privacy": PRIVACY_DRAFT, "terms": TERMS_DRAFT} if record is None else {}
    form=PolicyForm(obj=record, data=initial)
    if form.validate_on_submit():
        if not record:
            record=PublicPolicy(id=1)
            db.session.add(record)
        record.privacy=form.privacy.data.strip()
        record.terms=form.terms.data.strip()
        record.published_at=datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.add(AdminActivity(actor_id=current_user.id,event="policies_published",target="privacy and terms"))
        db.session.commit()
        flash("Reviewed policies published.","success")
        return redirect(url_for("admin.public_policies"))
    return render_template("admin/settings/policies.html",form=form,record=record)
