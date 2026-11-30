"""Authorization for catalogue images served by Flask's static endpoint."""
from pathlib import Path
from sqlalchemy import or_
from app.models import Category, Product, ProductImage, Industry

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

def catalogue_image_allowed(path, *, staff=False):
    parts = path.split("/")
    if len(parts) != 3 or parts[0].lower() != "uploads":
        return False
    folder, name = parts[1].lower(), parts[2]
    if folder not in ("products", "industries") or Path(name).suffix.lower() not in IMAGE_SUFFIXES:
        return False
    if staff:
        return True
    if folder == "industries":
        return Industry.query.filter(Industry.is_active.is_(True), Industry.image == name).first() is not None
    return Product.query.join(Category).filter(
        Product.published.is_(True), Category.is_active.is_(True),
        or_(Product.primary_image == name, Product.gallery.any(ProductImage.image == name))
    ).first() is not None
