"""Only reviewed assets are eligible for public resource pages."""
from pathlib import Path
from flask import current_app
from PIL import Image
from werkzeug.utils import secure_filename
from app.services.product_document_service import valid_pdf
from app.models import CompanyMedia, Certificate, Testimonial

MODELS = {"gallery": CompanyMedia, "certificate": Certificate, "testimonial": Testimonial}
FOLDERS = {"gallery": "company_media", "certificate": "certificates"}
IMAGE_MIME = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp", "GIF": "image/gif"}

def eligible(kind, item):
    return kind == "gallery" or item.is_active

def asset_file(kind, item):
    if kind not in FOLDERS or not item.file or item.file != secure_filename(item.file):
        return None, None
    root = (Path(current_app.static_folder) / "uploads" / FOLDERS[kind]).resolve()
    path = root / item.file
    try:
        if not path.is_file() or path.is_symlink() or path.resolve().parent != root or path.stat().st_size > 15 * 1024 * 1024:
            return None, None
        if kind == "certificate" and path.suffix.lower() == ".pdf":
            return (path, "application/pdf") if valid_pdf(path) else (None, None)
        with Image.open(path) as image:
            mime = IMAGE_MIME.get(image.format)
            if not mime or image.width * image.height > 25000000:
                return None, None
            image.verify()
        return path, mime
    except (OSError, ValueError, Image.DecompressionBombError):
        return None, None

def public_items(kind):
    model = MODELS[kind]
    query = model.query.filter_by(is_public=True)
    if kind != "gallery":
        query = query.filter_by(is_active=True)
    items = query.order_by(model.display_order, model.id).all()
    if kind in FOLDERS:
        items = [item for item in items if asset_file(kind, item)[0]]
    return items
