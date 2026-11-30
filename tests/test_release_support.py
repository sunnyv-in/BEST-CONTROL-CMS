import tempfile
import unittest
import sqlite3
import json
from contextlib import closing
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from flask import Flask, g
from app.extensions import db
from app.models.public_policy import PublicPolicy
from app.services.policies import published_policy
from app.services.local_backup import verify_backup,restore_drill
from datetime import datetime, timezone

class ReleaseSupportTests(unittest.TestCase):
    def test_policy_not_public_without_approval(self):
        app=Flask(__name__)
        app.config["SQLALCHEMY_DATABASE_URI"]="sqlite:///:memory:"
        db.init_app(app)
        with app.app_context():
            db.create_all()
            item=PublicPolicy(id=1,privacy="Reviewed privacy",terms="Reviewed terms")
            db.session.add(item)
            db.session.commit()
            self.assertIsNone(published_policy())
            item.published_at=datetime.now(timezone.utc).replace(tzinfo=None)
            db.session.commit()
            g.pop("public_policy",None)
            self.assertEqual(published_policy().id,1)

    def test_backup_integrity_and_attachment_hash(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            snapshot=root/"db.sqlite"
            data=b"test drawing"
            with closing(sqlite3.connect(snapshot)) as con, con:
                for table in ("admins","products","quote_requests"):
                    con.execute("CREATE TABLE "+table+" (id INTEGER PRIMARY KEY)")
                con.execute("CREATE TABLE enquiry_attachments (id INTEGER PRIMARY KEY,stored_name TEXT,file_size INTEGER,sha256 TEXT)")
                con.execute("INSERT INTO enquiry_attachments VALUES (1,?,?,?)",("drawing.pdf",len(data),sha256(data).hexdigest()))
            def archive(name,body):
                path=root/name
                with ZipFile(path,"w") as z:
                    z.write(snapshot,"instance/bestcontrol.db")
                    z.writestr("manifest.json",json.dumps(dict(database="instance/bestcontrol.db",secrets_included=False)))
                    z.writestr("instance/enquiry_drawings/drawing.pdf",body)
                return path
            self.assertTrue(verify_backup(archive("good.zip",data))["enquiry_attachments_verified"])
            with self.assertRaises(ValueError):
                verify_backup(archive("bad.zip",b"bad drawing!"))
            app=Flask(__name__,instance_path=str(root/"live-instance"),static_folder=str(root/"live-static"))
            with app.app_context():
                destination=root/"isolated"
                restore_drill(app,root/"good.zip",destination)
                self.assertEqual((destination/"instance/enquiry_drawings/drawing.pdf").read_bytes(),data)
                self.assertTrue((destination/"instance/bestcontrol.db").is_file())
                with self.assertRaises(ValueError):
                    restore_drill(app,root/"good.zip",destination)
                with ZipFile(root/"good.zip","a") as z:
                    z.writestr(".env","not a secret")
                with self.assertRaises(ValueError):
                    restore_drill(app,root/"good.zip",root/"unsafe")
                self.assertFalse((root/"unsafe").exists())
