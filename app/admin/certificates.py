import os
from flask_wtf import FlaskForm
from flask import (
    current_app,
    render_template,
    redirect,
    url_for,
    flash,
    request,
)

from flask_login import login_required

from app.admin import admin_bp
from app.extensions import db
from app.forms import CertificateForm
from app.models import Certificate
from app.utils.file_upload import save_uploaded_file


@admin_bp.route("/certificates")
@login_required
def certificate_list():

    certificates = Certificate.query.order_by(
        Certificate.display_order,
        Certificate.name
    ).all()

    delete_form = FlaskForm()

    return render_template(
        "admin/certificates/index.html",
        certificates=certificates,
        delete_form=delete_form,
    )


@admin_bp.route(
    "/certificates/create",
    methods=["GET", "POST"],
)
@login_required
def create_certificate():

    form = CertificateForm()

    if form.validate_on_submit():

        if form.file.data:

            filename = save_uploaded_file(
                form.file.data,
                "certificates"
            )

            _, extension = os.path.splitext(
                form.file.data.filename
            )

            file_type = extension.lstrip(".").lower()

            certificate = Certificate(
                name=form.name.data,
                issuing_organization=form.issuing_organization.data,
                certificate_number=form.certificate_number.data,
                issue_date=form.issue_date.data,
                expiry_date=form.expiry_date.data,
                description=form.description.data,
                file=filename,
                file_type=file_type,
                display_order=form.display_order.data or 0,
                is_active=form.is_active.data,
                featured=form.featured.data,
            )

            db.session.add(certificate)
            db.session.commit()

            flash(
                "Certificate created successfully.",
                "success"
            )

            return redirect(
                url_for("admin.certificate_list")
            )

    return render_template(
        "admin/certificates/create.html",
        form=form,
    )


@admin_bp.route(
    "/certificates/<int:id>/edit",
    methods=["GET", "POST"],
)
@login_required
def edit_certificate(id):

    certificate = Certificate.query.get_or_404(id)

    form = CertificateForm()

    if form.validate_on_submit():
        certificate.is_public = False

        certificate.name = form.name.data
        certificate.issuing_organization = form.issuing_organization.data
        certificate.certificate_number = form.certificate_number.data
        certificate.issue_date = form.issue_date.data
        certificate.expiry_date = form.expiry_date.data
        certificate.description = form.description.data
        certificate.display_order = form.display_order.data or 0
        certificate.is_active = form.is_active.data
        certificate.featured = form.featured.data

        if form.file.data:

            old_file = certificate.file

            filename = save_uploaded_file(
                form.file.data,
                "certificates"
            )

            _, extension = os.path.splitext(
                form.file.data.filename
            )

            file_type = extension.lstrip(".").lower()

            certificate.file = filename
            certificate.file_type = file_type

            old_file_path = os.path.join(
                current_app.root_path,
                "static",
                "uploads",
                "certificates",
                old_file,
            )

            db.session.commit()

            if os.path.exists(old_file_path):
                os.remove(old_file_path)

        else:
            db.session.commit()

        flash(
            "Certificate updated successfully.",
            "success"
        )

        return redirect(
            url_for("admin.certificate_list")
        )

    if request.method == "GET":
        form.name.data = certificate.name
        form.issuing_organization.data = certificate.issuing_organization
        form.certificate_number.data = certificate.certificate_number
        form.issue_date.data = certificate.issue_date
        form.expiry_date.data = certificate.expiry_date
        form.description.data = certificate.description
        form.display_order.data = certificate.display_order
        form.is_active.data = certificate.is_active
        form.featured.data = certificate.featured

    return render_template(
        "admin/certificates/edit.html",
        form=form,
        certificate=certificate,
    )

@admin_bp.route(
    "/certificates/<int:id>/delete",
    methods=["POST"],
)
@login_required
def delete_certificate(id):

    certificate = Certificate.query.get_or_404(id)

    old_file = certificate.file

    old_file_path = os.path.join(
        current_app.root_path,
        "static",
        "uploads",
        "certificates",
        old_file,
    )

    db.session.delete(certificate)
    db.session.commit()

    if os.path.exists(old_file_path):
        os.remove(old_file_path)

    flash(
        "Certificate deleted successfully.",
        "success"
    )

    return redirect(
        url_for("admin.certificate_list")
    )