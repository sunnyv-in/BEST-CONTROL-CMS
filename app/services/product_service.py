from app.extensions import db
from app.services.product_document_service import save_pdf
from app.models import ProductDocument
from pathlib import Path


def attach_editor_pdfs(product, form):
    for upload in form.product_pdfs.data or []:
        if not upload or not upload.filename:
            continue
        original, filename, size = save_pdf(upload)
        db.session.add(ProductDocument(product_id=product.id, custom_type="Product document",
            display_name=Path(original).stem[:200], file_name=original, file_path=filename,
            file_size=size, mime_type="application/pdf", is_public=False))


from app.models import (
    Product,
    ProductSpecification,
    Industry,
)

from app.utils.file_upload import save_uploaded_file

from app.services.product_specification_service import (
    save_product_specifications,
)

from app.services.product_image_service import (
    save_product_images,
)


# =====================================================
# Create Product
# =====================================================

def create_product(form, request):

    image_filename = None

    if form.primary_image.data:

        image_filename = save_uploaded_file(
            form.primary_image.data,
            "products",
        )

    product = Product(

        category_id=form.category_id.data,

        name=form.name.data,

        slug=form.slug.data,

        model_number=form.model_number.data,

        short_description=form.short_description.data,

        description=form.description.data,

        featured=form.featured.data,

        published=form.published.data,

        primary_image=image_filename,

        meta_title=(
            form.meta_title.data.strip()
            if form.meta_title.data
            else f"{form.name.data} | BEST CONTROL"
        ),

        meta_description=(
            form.meta_description.data.strip()
            if form.meta_description.data
            else f"Buy {form.name.data} from BEST CONTROL. {form.short_description.data or ''}"
        ),

        keywords=(
            form.keywords.data.strip()
            if form.keywords.data
            else ", ".join(
                filter(
                    None,
                    [
                        form.name.data,
                        "Transformer",
                        form.model_number.data,
                        "BEST CONTROL",
                    ],
                )
            )
        ),
    )

    product.industries = Industry.query.filter(Industry.id.in_(form.industry_ids.data or [])).all()
    db.session.add(product)
    db.session.flush()

    save_product_specifications(
        product,
        request,
    )

    save_product_images(product, request, commit=False)
    attach_editor_pdfs(product, form)


    db.session.commit()

    return product


# =====================================================
# Update Product
# =====================================================

def update_product(product, form, request):

    product.industries = Industry.query.filter(Industry.id.in_(form.industry_ids.data or [])).all()
    product.category_id = form.category_id.data
    product.name = form.name.data
    product.slug = form.slug.data
    product.model_number = form.model_number.data

    product.short_description = form.short_description.data
    product.description = form.description.data

    product.featured = form.featured.data
    product.published = form.published.data

    product.meta_title = (
        form.meta_title.data.strip()
        if form.meta_title.data
        else f"{form.name.data} | BEST CONTROL"
    )

    product.meta_description = (
        form.meta_description.data.strip()
        if form.meta_description.data
        else f"Buy {form.name.data} from BEST CONTROL. {form.short_description.data or ''}"
    )

    product.keywords = (
        form.keywords.data.strip()
        if form.keywords.data
        else ", ".join(
            filter(
                None,
                [
                    form.name.data,
                    "Transformer",
                    form.model_number.data,
                    "BEST CONTROL",
                ],
            )
        )
    )

    # -------------------------
    # Replace image only if uploaded
    # -------------------------

    if form.primary_image.data:

        product.primary_image = save_uploaded_file(
            form.primary_image.data,
            "products",
        )

    db.session.flush()

    # -------------------------
    # Update Specifications
    # -------------------------

    ProductSpecification.query.filter_by(
        product_id=product.id
    ).delete()

    save_product_specifications(
        product,
        request,
    )

    # -------------------------
    # Update Documents
    # -------------------------

    save_product_images(product, request, commit=False)
    attach_editor_pdfs(product, form)

    db.session.commit()

    return product