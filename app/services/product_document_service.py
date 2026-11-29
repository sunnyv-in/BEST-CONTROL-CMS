"""PDF storage and download helpers. Never serve private files via static URLs."""
from pathlib import Path
from uuid import uuid4
import shutil

from flask import current_app, abort, send_file
from werkzeug.utils import secure_filename

MAX_PDF_BYTES = 15 * 1024 * 1024

def private_directory():
    return Path(current_app.config.get("PRODUCT_DOCUMENT_DIR") or
                Path(current_app.instance_path) / "product_documents")

def document_path(document, allow_legacy=False):
    name = document.file_path
    if not name or name != secure_filename(name) or not name.lower().endswith(".pdf"):
        return None
    root = private_directory().resolve()
    path = root / name
    if path.is_file() and not path.is_symlink() and path.resolve().parent == root:
        return path
    if allow_legacy:
        root = (Path(current_app.static_folder) / "uploads" / "documents").resolve()
        path = root / name
        if path.is_file() and not path.is_symlink() and path.resolve().parent == root:
            return path
    return None

def valid_pdf(path):
    if not path or path.stat().st_size > MAX_PDF_BYTES:
        return False
    with path.open("rb") as stream:
        return stream.read(5) == b"%PDF-"

def save_pdf(upload):
    original = secure_filename(upload.filename or "")
    if not original.lower().endswith(".pdf"):
        raise ValueError("Choose a PDF file.")
    data = upload.stream.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES or not data.startswith(b"%PDF-"):
        raise ValueError("Choose a valid PDF no larger than 15 MB.")
    root = private_directory()
    root.mkdir(parents=True, exist_ok=True)
    filename = uuid4().hex + ".pdf"
    with (root / filename).open("xb") as stream:
        stream.write(data)
    return original, filename, len(data)

def prepare_for_publication(document):
    path = document_path(document, allow_legacy=True)
    if not valid_pdf(path):
        raise ValueError("PDF is missing, invalid or larger than 15 MB. Upload a replacement.")
    root = private_directory()
    root.mkdir(parents=True, exist_ok=True)
    if path.parent != root.resolve():
        # Copy approved legacy file to private storage under a new name.
        # Existing files are retained for owner-led migration and audit.
        filename = uuid4().hex + ".pdf"
        with path.open("rb") as source, (root / filename).open("xb") as target:
            shutil.copyfileobj(source, target)
        document.file_path = filename
    document.file_size = path.stat().st_size
    document.mime_type = "application/pdf"

def download_document(document, allow_legacy=False):
    path = document_path(document, allow_legacy=allow_legacy)
    if not path or not valid_pdf(path):
        abort(404)
    name = secure_filename(document.display_name or document.file_name) or "document"
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    response = send_file(path, mimetype="application/pdf", as_attachment=True,
                         download_name=name, conditional=False, max_age=0)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
