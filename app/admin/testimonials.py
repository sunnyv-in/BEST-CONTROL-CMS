import os

from flask import render_template, redirect, url_for, flash
from flask_login import login_required
from flask_wtf import FlaskForm

from app.admin import admin_bp
from app.extensions import db
from app.forms.testimonial_form import TestimonialForm
from app.models.testimonial import Testimonial
from app.utils.file_upload import save_uploaded_file


@admin_bp.route("/testimonials")
@login_required
def testimonial_list():
    testimonials = Testimonial.query.order_by(
        Testimonial.display_order.asc(),
        Testimonial.customer_name.asc()
    ).all()

    delete_form = FlaskForm()

    return render_template(
        "admin/testimonials/index.html",
        testimonials=testimonials,
        delete_form=delete_form
    )


@admin_bp.route("/testimonials/create", methods=["GET", "POST"])
@login_required
def create_testimonial():
    form = TestimonialForm()

    if form.validate_on_submit():

        photo_filename = None

        if form.photo.data:
            photo_filename = save_uploaded_file(
                form.photo.data,
                "testimonials"
            )

        testimonial = Testimonial(
            customer_name=form.customer_name.data,
            company_name=form.company_name.data,
            designation=form.designation.data,
            testimonial=form.testimonial.data,
            photo=photo_filename,
            rating=form.rating.data,
            display_order=form.display_order.data,
            is_active=form.is_active.data,
            featured=form.featured.data
        )

        db.session.add(testimonial)
        db.session.commit()

        flash("Testimonial created successfully.", "success")

        return redirect(url_for("admin.testimonial_list"))

    return render_template(
        "admin/testimonials/create.html",
        form=form
    )


@admin_bp.route(
    "/testimonials/<int:id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_testimonial(id):
    testimonial = Testimonial.query.get_or_404(id)

    form = TestimonialForm()

    if form.validate_on_submit():
        testimonial.is_public = False

        testimonial.customer_name = form.customer_name.data
        testimonial.company_name = form.company_name.data
        testimonial.designation = form.designation.data
        testimonial.testimonial = form.testimonial.data
        testimonial.rating = form.rating.data
        testimonial.display_order = form.display_order.data
        testimonial.is_active = form.is_active.data
        testimonial.featured = form.featured.data

        if form.photo.data:
            old_photo = testimonial.photo

            new_photo = save_uploaded_file(
                form.photo.data,
                "testimonials"
            )

            testimonial.photo = new_photo

            db.session.commit()

            if old_photo:
                old_photo_path = os.path.join(
                    "app",
                    "static",
                    "uploads",
                    "testimonials",
                    old_photo
                )

                if os.path.exists(old_photo_path):
                    os.remove(old_photo_path)

        else:
            db.session.commit()

        flash("Testimonial updated successfully.", "success")

        return redirect(url_for("admin.testimonial_list"))

    if not form.is_submitted():
        form.customer_name.data = testimonial.customer_name
        form.company_name.data = testimonial.company_name
        form.designation.data = testimonial.designation
        form.testimonial.data = testimonial.testimonial
        form.rating.data = testimonial.rating
        form.display_order.data = testimonial.display_order
        form.is_active.data = testimonial.is_active
        form.featured.data = testimonial.featured

    return render_template(
        "admin/testimonials/edit.html",
        form=form,
        testimonial=testimonial
    )


@admin_bp.route(
    "/testimonials/<int:id>/delete",
    methods=["POST"]
)
@login_required
def delete_testimonial(id):
    testimonial = Testimonial.query.get_or_404(id)

    old_photo = testimonial.photo

    db.session.delete(testimonial)
    db.session.commit()

    if old_photo:
        old_photo_path = os.path.join(
            "app",
            "static",
            "uploads",
            "testimonials",
            old_photo
        )

        if os.path.exists(old_photo_path):
            os.remove(old_photo_path)

    flash("Testimonial deleted successfully.", "success")

    return redirect(url_for("admin.testimonial_list"))