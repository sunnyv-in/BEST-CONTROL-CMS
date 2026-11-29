from flask import Blueprint, render_template, request
from sqlalchemy import or_
from sqlalchemy.orm import selectinload
from app.models.product import Product
from app.models.category import Category
from app.models.product_document import ProductDocument
from app.services.product_document_service import document_path, download_document


# Create the website Blueprint
website_bp = Blueprint(
    "website",
    __name__
)


# ==========================================
# Homepage
# ==========================================

@website_bp.route("/")
def home():
    """Homepage"""

    return render_template(
        "website/index.html"
    )


# ==========================================
# About
# ==========================================

@website_bp.route("/about")
def about():
    """About BEST CONTROL"""

    return render_template(
        "website/about.html"
    )

def public_products():
    return Product.query.join(Category).filter(
        Product.published.is_(True), Category.is_active.is_(True)
    )


@website_bp.route("/products")
def products():
    q = request.args.get("q", "").strip()[:100]
    category = request.args.get("category", "").strip()[:120]
    page = max(1, request.args.get("page", 1, type=int))
    query = public_products().options(selectinload(Product.gallery))
    if q:
        query = query.filter(or_(
            Product.name.icontains(q, autoescape=True),
            Product.model_number.icontains(q, autoescape=True),
            Product.short_description.icontains(q, autoescape=True)
        ))
    if category:
        query = query.filter(Category.slug == category)
    pagination = query.order_by(Product.name, Product.id).paginate(
        page=page, per_page=12, error_out=True
    )
    categories = Category.query.filter_by(is_active=True).order_by(
        Category.display_order, Category.name
    ).all()
    return render_template("website/products.html", pagination=pagination,
                           categories=categories, q=q, category=category)


@website_bp.route("/products/<slug>")
def product_detail(slug):
    product = public_products().options(
        selectinload(Product.gallery), selectinload(Product.specifications)
    ).filter(Product.slug == slug).first_or_404()
    related_products = public_products().options(
        selectinload(Product.gallery)
    ).filter(
        Product.category_id == product.category_id, Product.id != product.id
    ).order_by(Product.featured.desc(), Product.name, Product.id).limit(8).all()
    documents = ProductDocument.query.filter_by(product_id=product.id, is_public=True).order_by(
        ProductDocument.display_order, ProductDocument.id).all()
    documents = [doc for doc in documents if document_path(doc)]
    return render_template("website/product_detail.html", product=product,
                           related_products=related_products, public_documents=documents)

@website_bp.route("/products/<slug>/documents/<int:document_id>/download")
def product_document_download(slug, document_id):
    product = public_products().filter(Product.slug == slug).first_or_404()
    document = ProductDocument.query.filter_by(
        id=document_id, product_id=product.id, is_public=True).first_or_404()
    return download_document(document)

