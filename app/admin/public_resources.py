from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required
from flask_wtf import FlaskForm
from sqlalchemy.exc import SQLAlchemyError
from app.admin import admin_bp
from app.extensions import db
from app.models import CompanyCatalogue
from app.services.public_resources import MODELS, eligible, asset_file
from app.services.product_document_service import save_pdf, document_path, valid_pdf, download_document


@admin_bp.route("/publication", methods=["GET", "POST"])
@login_required
def publication():
    form = FlaskForm()
    if request.method == "POST":
        if not form.validate_on_submit():
            abort(400)
        kind = request.form.get("kind")
        action = request.form.get("action")
        try:
            if kind == "catalogue":
                item = db.session.get(CompanyCatalogue, 1)
                if action == "upload":
                    upload = request.files.get("pdf")
                    if not upload:
                        raise ValueError("Choose a PDF.")
                    original, filename, size = save_pdf(upload)
                    if item is None:
                        item = CompanyCatalogue(id=1)
                        db.session.add(item)
                    item.display_name = "BEST CONTROL product catalogue"
                    item.file_name = original[:255]
                    item.file_path = filename
                    item.file_size = size
                    item.is_public = False
                elif item and action == "publish":
                    if not valid_pdf(document_path(item)):
                        raise ValueError("Catalogue PDF is missing or invalid.")
                    item.is_public = True
                elif item and action == "unpublish":
                    item.is_public = False
                else:
                    abort(400)
            elif kind in MODELS and action in ("publish", "unpublish"):
                item = MODELS[kind].query.get_or_404(request.form.get("id", type=int) or 0)
                if action == "publish":
                    if not eligible(kind, item):
                        raise ValueError("Activate this record before publishing.")
                    if kind != "testimonial" and not asset_file(kind, item)[0]:
                        raise ValueError("File missing, invalid or exceeds the supported size.")
                    if request.form.get("reviewed") != "yes":
                        raise ValueError("Confirm that the content is approved for public release.")
                    item.is_public = True
                else:
                    item.is_public = False
            else:
                abort(400)
            db.session.commit()
        except (ValueError, OSError, SQLAlchemyError) as exc:
            db.session.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Unable to save publication changes.", "danger")
        else:
            flash("Publication settings saved.", "success")
        return redirect(url_for("admin.publication"))
    groups = [(kind, model.query.order_by(model.display_order, model.id).all()) for kind, model in MODELS.items()]
    return render_template("admin/publication/index.html", groups=groups,
                           catalogue=db.session.get(CompanyCatalogue, 1), form=form)


@admin_bp.route("/publication/catalogue/download")
@login_required
def review_company_catalogue():
    return download_document(CompanyCatalogue.query.get_or_404(1))
