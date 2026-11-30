"""Offline SQLite + upload backup. Never includes .env or Git history."""
from pathlib import Path
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from contextlib import closing
import sqlite3
import json
from app.extensions import db
from app.services.product_document_service import private_directory

def create_backup(app, output):
    if db.engine.url.get_backend_name() != "sqlite":
        raise ValueError("This command supports local SQLite only.")
    source = Path(db.engine.url.database or "").resolve()
    if not source.is_file():
        raise ValueError("SQLite database file not found.")
    output = Path(output).expanduser().resolve()
    static = Path(app.static_folder).resolve()
    if output == static or static in output.parents:
        raise ValueError("Never store backups in the public static folder.")
    for root in (private_directory().resolve(), (Path(app.instance_path)/"enquiry_drawings").resolve()):
        if output == root or root in output.parents:
            raise ValueError("Backup destination must be outside upload directories.")
    output.mkdir(parents=True,exist_ok=True)
    name = "bestcontrol-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f") + ".zip"
    archive = output / name
    with TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "bestcontrol.db"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src, closing(sqlite3.connect(snapshot)) as dest:
            src.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed.")
        try:
            with ZipFile(archive,"x",compression=ZIP_DEFLATED) as z:
                z.write(snapshot,"instance/bestcontrol.db")
                for root,prefix in [(static/"uploads","app/static/uploads"),
                                    (private_directory().resolve(),"instance/product_documents"),
                                    (Path(app.instance_path)/"enquiry_drawings","instance/enquiry_drawings")]:
                    if root.is_dir():
                        for file in root.rglob("*"):
                            if file.is_file() and not file.is_symlink() and root.resolve() in file.resolve().parents:
                                z.write(file,prefix+"/"+file.relative_to(root).as_posix())
                z.writestr("manifest.json",json.dumps({"created_utc":datetime.now(timezone.utc).isoformat(),
                              "database":"instance/bestcontrol.db","secrets_included":False},indent=2))
            with ZipFile(archive) as z:
                if z.testzip() is not None:
                    raise ValueError("Backup archive failed verification.")
        except Exception:
            archive.unlink(missing_ok=True)
            raise
    return archive


def verify_backup(archive):
    """Verify a backup in a temporary directory without touching live data."""
    from pathlib import PurePosixPath
    import shutil
    with TemporaryDirectory() as tmp, ZipFile(archive) as z:
        seen=set()
        for entry in z.infolist():
            path=PurePosixPath(entry.filename)
            if path.is_absolute() or ".." in path.parts or chr(92) in entry.filename or ":" in entry.filename or entry.filename in seen:
                raise ValueError("Unsafe or duplicate archive path.")
            seen.add(entry.filename)
        if not {"manifest.json","instance/bestcontrol.db"}<=seen:
            raise ValueError("Backup is missing its database or manifest.")
        if z.testzip() is not None:
            raise ValueError("Backup checksum verification failed.")
        with z.open("manifest.json") as manifest:
            data=json.load(manifest)
        if data.get("database")!="instance/bestcontrol.db" or data.get("secrets_included") is not False:
            raise ValueError("Unexpected backup manifest.")
        snapshot=Path(tmp)/"bestcontrol.db"
        with z.open("instance/bestcontrol.db") as src,snapshot.open("wb") as dest:
            shutil.copyfileobj(src,dest)
        with closing(sqlite3.connect(snapshot.as_uri()+"?mode=ro",uri=True)) as conn:
            if conn.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("Restored SQLite integrity check failed.")
            tables={row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"admins","products","quote_requests"}<=tables:
                raise ValueError("Backup is not a recognized CMS database.")
            missing=[]
            if "enquiry_attachments" in tables:
                from hashlib import sha256
                for ident,name,size,digest in conn.execute("SELECT id,stored_name,file_size,sha256 FROM enquiry_attachments"):
                    member="instance/enquiry_drawings/"+name
                    if member not in seen or z.getinfo(member).file_size!=size:
                        missing.append(ident)
                        continue
                    with z.open(member) as stream:
                        actual=sha256(stream.read()).hexdigest()
                    if actual!=digest:
                        missing.append(ident)
            if missing:
                raise ValueError(f"Missing or corrupted enquiry attachments: {len(missing)}.")
            return {"tables":len(tables),"archive_files":len(seen),"enquiry_attachments_verified":True}
