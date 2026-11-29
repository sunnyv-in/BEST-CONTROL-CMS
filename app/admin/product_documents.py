from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import login_required
from flask_wtf import FlaskForm
from app.admin import admin_bp
from app.extensions import db
from app.models import Product, ProductDocument, DocumentLibrary
from app.services.product_document_service import (
    save_pdf, prepare_for_publication, download_document,
)

@admin_bp.route("/products/<int:product_id>/documents", methods=["GET", "POST"])
@login_required
def manage_product_documents(product_id):
    product = Product.query.get_or_404(product_id)
    form = FlaskForm()
    if request.method == "POST":
        if not form.validate_on_submit():
            abort(400)
        action = request.form.get("action")
        try:
            if action == "upload":
                name = request.form.get("display_name", "").strip()
                custom_type = request.form.get("custom_type", "").strip()
                library_id = request.form.get("library_id", type=int)
                if library_id:
                    library = DocumentLibrary.query.filter_by(id=library_id, is_active=True).first()
                    if not library:
                        raise ValueError("Choose an active document type.")
                    custom_type = None
                elif not custom_type or len(custom_type) > 120:
                    raise ValueError("Enter a document type (up to 120 characters).")
                if not name or len(name) > 200:
                    raise ValueError("Enter a display name (up to 200 characters).")
                upload = request.files.get("pdf")
                if not upload:
                    raise ValueError("Choose a PDF.")
                original, filename, size = save_pdf(upload)
                db.session.add(ProductDocument(product_id=product.id,
                    document_library_id=library_id, custom_type=custom_type,
                    display_name=name, file_name=original, file_path=filename,
                    file_size=size, mime_type="application/pdf", is_public=False))
                flash("PDF uploaded privately. Review it before publishing.", "success")
            else:
                document = ProductDocument.query.filter_by(
                    id=request.form.get("document_id", type=int), product_id=product.id
                ).first_or_404()
                if action == "publish":
                    prepare_for_publication(document)
                    document.is_public = True
                    flash("Document approved for public download.", "success")
                elif action == "unpublish":
                    document.is_public = False
                    flash("Document hidden from customers.", "success")
                elif action == "replace":
                    upload = request.files.get("pdf")
                    if not upload:
                        raise ValueError("Choose a replacement PDF.")
                    original, filename, size = save_pdf(upload)
                    document.file_name, document.file_path, document.file_size = original, filename, size
                    document.mime_type = "application/pdf"
                    document.is_public = False
                    flash("Replacement saved privately. Review it before publishing.", "success")
                elif action == "rename":
                    name = request.form.get("display_name", "").strip()
                    if not name or len(name) > 200:
                        raise ValueError("Enter a display name (up to 200 characters).")
                    document.display_name = name
                elif action == "delete":
                    db.session.delete(document)
                    flash("Document record removed. Stored file retained for audit.", "success")
                else:
                    abort(400)
            db.session.commit()
        except (ValueError, OSError) as exc:
            db.session.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Unable to access document storage.", "danger")
        return redirect(url_for("admin.manage_product_documents", product_id=product.id))
    documents = ProductDocument.query.filter_by(product_id=product.id).order_by(
        ProductDocument.display_order, ProductDocument.id).all()
    types = DocumentLibrary.query.filter_by(is_active=True).order_by(DocumentLibrary.display_order).all()
    return render_template("admin/products/documents.html", product=product,
                           documents=documents, types=types, form=form)

@admin_bp.route("/products/<int:product_id>/documents/<int:document_id>/download")
@login_required
def download_product_document(product_id, document_id):
    document = ProductDocument.query.filter_by(id=document_id, product_id=product_id).first_or_404()
    return download_document(document, allow_legacy=True)
