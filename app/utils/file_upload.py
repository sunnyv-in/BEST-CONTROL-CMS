"""Bounded validation for administrator-uploaded public assets."""
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import warnings

from flask import current_app, abort
from PIL import Image
from werkzeug.utils import secure_filename

MAX_ASSET_BYTES = 15 * 1024 * 1024
MAX_PIXELS = 25_000_000
FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".gif": "GIF"}
FOLDERS = {"products", "gallery", "industries", "company_media", "certificates", "testimonials"}

def save_uploaded_file(file, folder):
    if folder not in FOLDERS:
        raise ValueError("Unsupported upload folder.")
    extension = Path(secure_filename(file.filename or "")).suffix.lower()
    data = file.stream.read(MAX_ASSET_BYTES + 1)
    if not data or len(data) > MAX_ASSET_BYTES:
        abort(400, description="Select a non-empty file no larger than 15 MB.")
    if folder == "certificates" and extension == ".pdf":
        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
            abort(400, description="Select a valid PDF certificate.")
    else:
        expected = FORMATS.get(extension)
        if not expected:
            abort(400, description="Select a supported JPEG, PNG, WebP or GIF image.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(data)) as image:
                    if image.format != expected or image.width * image.height > MAX_PIXELS or getattr(image, "n_frames", 1) != 1:
                        raise ValueError("Unsupported image dimensions or format.")
                    image.verify()
                with Image.open(BytesIO(data)) as image:
                    image.load()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            abort(400, description="Select a valid single-frame image matching its extension (up to 25 megapixels).")
    root = Path(current_app.static_folder) / "uploads" / folder
    root.mkdir(parents=True, exist_ok=True)
    filename = uuid4().hex + extension
    with (root / filename).open("xb") as stream:
        stream.write(data)
    return filename
