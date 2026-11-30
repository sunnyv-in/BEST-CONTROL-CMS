"""Bounded, private customer uploads. PDFs are not rendered in the browser."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4
import os
import re
import subprocess
import warnings

from flask import abort, current_app, send_file
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename
from app.services.release_checks import production_mode

MAX_FILES = 3
MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 20 * 1024 * 1024
QUOTE_REQUEST_MAX_BYTES = 21 * 1024 * 1024
MAX_PIXELS = 20_000_000
TYPES = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

class AttachmentError(ValueError):
    """A customer-facing validation or scanning failure."""

def private_root():
    root = Path(current_app.instance_path) / "enquiry_drawings"
    static = Path(current_app.static_folder).resolve()
    if root.is_symlink() or root.resolve() == static or static in root.resolve().parents:
        raise OSError("Unsafe enquiry attachment storage configuration.")
    return root.resolve()

def scanner_path():
    raw = os.getenv("ENQUIRY_ATTACHMENT_SCANNER", "").strip()
    path = Path(raw) if raw else None
    return path if path and path.is_absolute() and path.is_file() else None

def attachments_enabled():
    if production_mode() or os.getenv("ENQUIRY_ATTACHMENT_SCANNER", "").strip():
        return scanner_path() is not None
    return True

def validate_content(data, ext):
    if ext == ".pdf":
        # Basic structural screening, not a complete PDF parser or malware check.
        if not re.match(rb"%PDF-[12]\.[0-9](?:\r|\n)", data) or not data.rstrip(b"\x00\t\n\f\r ").endswith(b"%%EOF"):
            raise AttachmentError("Choose a valid PDF drawing or specification.")
        return
    expected = "PNG" if ext == ".png" else "JPEG"
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as im:
                if im.format != expected or im.width * im.height > MAX_PIXELS or getattr(im, "n_frames", 1) != 1:
                    raise AttachmentError("Use a single JPEG or PNG image of up to 20 megapixels.")
                im.verify()
            with Image.open(BytesIO(data)) as im:
                im.load()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise AttachmentError("Choose a valid single JPEG or PNG image of up to 20 megapixels.") from exc

def validate_uploads(uploads):
    uploads = [f for f in uploads if f.filename]
    if len(uploads) > MAX_FILES:
        raise AttachmentError("Attach no more than 3 files.")
    if uploads and not attachments_enabled():
        raise AttachmentError("Attachments are currently unavailable. You can submit your enquiry without files.")
    total = 0
    validated = []
    for upload in uploads:
        name = secure_filename(upload.filename)
        ext = Path(name).suffix.lower()
        if ext not in TYPES:
            raise AttachmentError("Only PDF, JPEG and PNG files are accepted.")
        name = Path(name).stem[:170] + ext
        data = upload.stream.read(MAX_FILE_BYTES + 1)
        if not data or len(data) > MAX_FILE_BYTES:
            raise AttachmentError("Each attachment must be non-empty and no larger than 8 MB.")
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise AttachmentError("Combined attachments must not exceed 20 MB.")
        validate_content(data, ext)
        validated.append((name, ext, data))
    return validated

def scan(path, *, diagnostic=False):
    scanner = scanner_path()
    if not scanner:
        if production_mode() or os.getenv("ENQUIRY_ATTACHMENT_SCANNER", "").strip():
            raise AttachmentError("Attachment scanning is unavailable. Please try without files.")
        return "dev_unscanned"
    try:
        result = subprocess.run([str(scanner), "--no-summary", "--", str(path)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        if diagnostic:
            detail = "timed out after 30 seconds" if isinstance(exc, subprocess.TimeoutExpired) else f"could not execute or access scanner (OS error {exc.errno})"
            raise AttachmentError(f"Scanner {detail}.") from exc
        raise AttachmentError("Attachment scanning is unavailable. Please try without files.") from exc
    if result.returncode == 1:
        raise AttachmentError("An attachment did not pass security scanning. Remove it and try again.")
    if result.returncode != 0:
        if diagnostic:
            raise AttachmentError(f"Scanner returned error exit code {result.returncode}.")
        raise AttachmentError("Attachment scanning is unavailable. Please try without files.")
    return "scanned_clean"

def discard_saved(records):
    if not records:
        return
    for record in records:
        try:
            name = record["stored_name"]
            if re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|png|jpg|jpeg)", name):
                (private_root() / name).unlink(missing_ok=True)
        except OSError:
            current_app.logger.error("Unable to remove an incomplete enquiry attachment; offline storage audit required.")

def store_attachments(uploads):
    validated = validate_uploads(uploads)
    if not validated:
        return []
    root = private_root()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    saved = []
    try:
        for name, ext, data in validated:
            stored = uuid4().hex + ext
            path = root / stored
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            record = {"original_name": name, "stored_name": stored, "mime_type": TYPES[ext],
                      "file_size": len(data), "sha256": sha256(data).hexdigest()}
            saved.append(record)
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
            record["scan_state"] = scan(path)
        return saved
    except Exception:
        discard_saved(saved)
        raise

def download_attachment(attachment):
    # Never use client-supplied paths; only generated storage names are valid.
    name = attachment.stored_name
    if not re.fullmatch(r"[0-9a-f]{32}\.(?:pdf|png|jpg|jpeg)", name or ""):
        abort(404)
    if production_mode() and attachment.scan_state != "scanned_clean":
        abort(403)
    if attachment.scan_state not in ("scanned_clean", "dev_unscanned", "development_unscanned"):
        abort(403)
    try:
        root = private_root()
        path = root / name
        if path.is_symlink() or not path.is_file() or path.resolve().parent != root:
            abort(404)
        if attachment.mime_type != TYPES.get(path.suffix) or not 0 < attachment.file_size <= MAX_FILE_BYTES:
            abort(404)
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
        if len(data) != attachment.file_size or sha256(data).hexdigest() != attachment.sha256:
            abort(404)
    except OSError:
        abort(404)
    response = send_file(BytesIO(data), mimetype=attachment.mime_type, as_attachment=True,
                         download_name=attachment.original_name, conditional=False, max_age=0)
    response.headers.update({"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                             "X-Robots-Tag": "noindex, nofollow", "Content-Security-Policy": "sandbox"})
    return response


def verify_scanner():
    """Check real configured scanner behavior using harmless files only."""
    from tempfile import TemporaryDirectory
    if scanner_path() is None:
        raise AttachmentError("Configure an absolute ENQUIRY_ATTACHMENT_SCANNER executable first.")
    with TemporaryDirectory() as folder:
        clean=Path(folder)/"clean.txt"
        clean.write_text("BEST CONTROL harmless scanner verification.",encoding="ascii")
        try:
            if scan(clean, diagnostic=True)!="scanned_clean":
                raise AttachmentError("Clean sample did not pass.")
        except AttachmentError as exc:
            raise AttachmentError(f"Clean sample verification failed: {exc}") from exc
        # Standard EICAR harmless antivirus test signature, not executable malware.
        sample=Path(folder)/"eicar-test.txt"
        try:
            sample.write_bytes(b"X5O!P%@AP[4"+bytes([92])+b"PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*")
            try:
                scan(sample, diagnostic=True)
            except AttachmentError as exc:
                if str(exc)!="An attachment did not pass security scanning. Remove it and try again.":
                    if not sample.is_file():
                        raise AttachmentError("Antivirus test sample disappeared during scanning; host antivirus may have intercepted it. ClamAV detection remains unverified.") from exc
                    raise AttachmentError(f"Antivirus test sample verification failed: {exc} Host antivirus may have intercepted it.") from exc
            else:
                raise AttachmentError("Scanner did not reject the standard antivirus test sample.")
        except OSError as exc:
            raise AttachmentError("Unable to create scanner test sample; host antivirus may have intercepted it.") from exc
    return True
