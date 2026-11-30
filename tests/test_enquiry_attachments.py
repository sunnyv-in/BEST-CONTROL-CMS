"""Private attachment integration tests; no SMTP or real customer files."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask, g
from cryptography.fernet import Fernet
from datetime import datetime, timezone
import time
from PIL import Image
from werkzeug.datastructures import FileStorage
from app.extensions import db, login_manager
from app.models import Admin, QuoteRequest, EnquiryAttachment
from app.website.routes import website_bp
from app.admin import admin_bp
from app.services.enquiry_attachments import (AttachmentError, store_attachments, validate_uploads,
    MAX_FILE_BYTES, private_root, scan, attachments_enabled)

PDF = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"

def upload(name="drawing.pdf", data=PDF):
    return FileStorage(stream=io.BytesIO(data), filename=name)

def form_data(files=None):
    data = dict(enquiry_type="custom",product_id="0",quantity="10",customer_name="TEST Engineer",
                company_name="TEST Company",email="test@example.com",phone="1234567890",
                contact_preference="email",application="Control panel",specifications="230V to 24V",
                additional_requirements="TEST only",consent="y",website_check="")
    if files is not None:
        data["attachments"] = files
    return data

class EnquiryAttachmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"APP_ENV":"development","ENQUIRY_ATTACHMENT_SCANNER":""})
        env.start()
        self.addCleanup(env.stop)
        self.app = Flask(__name__,instance_path=self.tmp.name,static_folder=str(Path(self.tmp.name)/"static"))
        self.app.config.update(TESTING=True,SECRET_KEY="test-only-"+("0123456789abcdefghijklmnopqrstuvwxyz"*2),ADMIN_MFA_KEY=Fernet.generate_key().decode(),SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
                               WTF_CSRF_ENABLED=False,SESSION_PROTECTION=None)
        db.init_app(self.app)
        login_manager.init_app(self.app)
        self.app.register_blueprint(website_bp)
        self.app.register_blueprint(admin_bp)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        admin=Admin(username="tester",email="admin@example.com",full_name="Test Admin",password_hash="unused")
        admin.mfa_secret=Fernet(self.app.config["ADMIN_MFA_KEY"].encode()).encrypt(b"JBSWY3DPEHPK3PXP").decode()
        admin.email_verified_at=datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.add(admin)
        db.session.commit()
        self.admin_id=admin.id
        self.client=self.app.test_client()
        self.ack=patch("app.website.routes.acknowledge")
        self.mail=self.ack.start()
        self.addCleanup(self.ack.stop)
        self.render=patch("app.website.routes.render_template",return_value="form")
        self.template=self.render.start()
        self.addCleanup(self.render.stop)

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def post(self,files=None):
        return self.client.post("/request-quote",data=form_data(files),content_type="multipart/form-data")

    def login(self):
        # The test holds an outer app context; discard its cached anonymous user.
        g.pop("_login_user", None)
        with self.client.session_transaction() as session:
            session["_user_id"]=db.session.get(Admin,self.admin_id).get_id()
            session["_fresh"]=True
            session["mfa_at"]=session["mfa_last"]=int(time.time())

    def url(self,record):
        return f"/admin/enquiries/{record.enquiry_id}/attachments/{record.id}/download"

    def test_optional_upload_and_private_authorized_download(self):
        img=io.BytesIO()
        Image.new("RGB",(12,12),"white").save(img,format="PNG")
        img.seek(0)
        response=self.post([(io.BytesIO(PDF),"drawing.pdf"),(img,"reference.png")])
        self.assertEqual(response.status_code,302)
        self.assertEqual(QuoteRequest.query.count(),1)
        files=EnquiryAttachment.query.order_by(EnquiryAttachment.id).all()
        self.assertEqual(len(files),2)
        self.assertEqual(files[0].scan_state,"dev_unscanned")
        self.assertLessEqual(len(files[0].scan_state),20)
        self.assertNotEqual(files[0].stored_name,files[0].original_name)
        self.assertTrue((private_root()/files[0].stored_name).is_file())
        self.mail.assert_called_once()
        self.assertEqual(self.client.get(self.url(files[0])).status_code,302)
        self.assertEqual(self.client.get("/static/uploads/"+files[0].stored_name).status_code,404)
        self.login()
        response=self.client.get(self.url(files[0]))
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data,PDF)
        self.assertIn("attachment",response.headers["Content-Disposition"])
        self.assertIn("no-store",response.headers["Cache-Control"])
        self.assertEqual(response.headers["X-Content-Type-Options"],"nosniff")
        self.assertEqual(self.client.get(f"/admin/enquiries/{files[0].enquiry_id+1}/attachments/{files[0].id}/download").status_code,404)
        with patch.dict(os.environ,{"APP_ENV":"production"}):
            self.assertEqual(self.client.get(self.url(files[0])).status_code,403)
        (private_root()/files[0].stored_name).write_bytes(b"tampered")
        self.assertEqual(self.client.get(self.url(files[0])).status_code,404)

    def test_no_attachment_still_works(self):
        self.assertEqual(self.post().status_code,302)
        self.assertEqual(QuoteRequest.query.count(),1)
        self.assertEqual(EnquiryAttachment.query.count(),0)
        self.mail.assert_called_once()

    def test_invalid_files_do_not_save_enquiry_or_send_email(self):
        response=self.post([(io.BytesIO(PDF),"good.pdf"),(io.BytesIO(b"<script>"),"bad.pdf")])
        self.assertEqual(response.status_code,200)
        self.assertTrue(self.template.call_args.kwargs["attachment_error"])
        self.assertEqual(QuoteRequest.query.count(),0)
        self.assertEqual(EnquiryAttachment.query.count(),0)
        self.assertFalse(private_root().exists())
        self.mail.assert_not_called()

    def test_limits_and_spoofed_types(self):
        for files in ([upload("bad.svg")],[upload("bad.png")],[upload(data=b"%PDF-1.4\n")],
                      [upload(data=b"x"*(MAX_FILE_BYTES+1))],[upload() for _ in range(4)],
                      [upload(data=PDF[:-6]+b" "* (7*1024*1024)+b"%%EOF") for _ in range(3)]):
            with self.subTest(count=len(files)),self.assertRaises(AttachmentError):
                validate_uploads(files)

    def test_scanner_fail_closed_and_partial_cleanup(self):
        with patch.dict(os.environ,{"APP_ENV":"production","ENQUIRY_ATTACHMENT_SCANNER":""}):
            self.assertFalse(attachments_enabled())
            with self.assertRaises(AttachmentError):
                store_attachments([upload()])
        with patch("app.services.enquiry_attachments.scan",side_effect=["scanned_clean",AttachmentError("Rejected")]):
            with self.assertRaises(AttachmentError):
                store_attachments([upload(),upload()])
        self.assertEqual(list(private_root().iterdir()),[])

    def test_scanner_nonzero_and_timeout(self):
        scanner=Path(self.tmp.name)/"scanner"
        scanner.touch()
        with patch.dict(os.environ,{"ENQUIRY_ATTACHMENT_SCANNER":str(scanner)}):
            from subprocess import TimeoutExpired
            from types import SimpleNamespace
            for code in (1,2):
                with patch("app.services.enquiry_attachments.subprocess.run",return_value=SimpleNamespace(returncode=code)):
                    with self.assertRaises(AttachmentError):
                        scan(scanner)
            with patch("app.services.enquiry_attachments.subprocess.run",side_effect=TimeoutExpired("scanner",30)):
                with self.assertRaises(AttachmentError):
                    scan(scanner)
            with patch("app.services.enquiry_attachments.subprocess.run",return_value=SimpleNamespace(returncode=0)):
                self.assertEqual(scan(scanner),"scanned_clean")

    def test_scanner_diagnostic_errors_do_not_change_upload_behavior(self):
        from types import SimpleNamespace
        from subprocess import TimeoutExpired
        scanner=Path(self.tmp.name)/"scanner"
        scanner.touch()
        with patch.dict(os.environ,{"ENQUIRY_ATTACHMENT_SCANNER":str(scanner)}):
            with patch("app.services.enquiry_attachments.subprocess.run",return_value=SimpleNamespace(returncode=2)):
                with self.assertRaisesRegex(AttachmentError,"unavailable"):
                    scan(scanner)
                with self.assertRaisesRegex(AttachmentError,"exit code 2"):
                    scan(scanner, diagnostic=True)
            with patch("app.services.enquiry_attachments.subprocess.run",side_effect=TimeoutExpired("scanner",30)):
                with self.assertRaisesRegex(AttachmentError,"timed out after 30 seconds"):
                    scan(scanner, diagnostic=True)
            with patch("app.services.enquiry_attachments.subprocess.run",side_effect=PermissionError(13,"denied")):
                with self.assertRaisesRegex(AttachmentError,"OS error 13"):
                    scan(scanner, diagnostic=True)

    def test_request_limit_and_csrf(self):
        with patch.dict("app.services.public_form_security.PUBLIC_FORMS", {"website.request_quote":1024}):
            response=self.post([(io.BytesIO(b"x"*2048),"too-large.pdf")])
            self.assertEqual(response.status_code,413)
        self.app.config["WTF_CSRF_ENABLED"]=True
        response=self.post([(io.BytesIO(PDF),"drawing.pdf")])
        self.assertEqual(response.status_code,200)
        self.assertEqual(QuoteRequest.query.count(),0)
        self.mail.assert_not_called()

    def test_database_failure_cleans_saved_files(self):
        from sqlalchemy.exc import SQLAlchemyError
        with patch.object(db.session,"commit",side_effect=SQLAlchemyError("test commit failure")):
            response=self.post([(io.BytesIO(PDF),"drawing.pdf")])
        self.assertEqual(response.status_code,200)
        self.assertEqual(EnquiryAttachment.query.count(),0)
        self.assertEqual(list(private_root().iterdir()),[])
        self.mail.assert_not_called()

    def test_inactive_admin_cannot_download(self):
        self.assertEqual(self.post([(io.BytesIO(PDF),"drawing.pdf")]).status_code,302)
        attachment=EnquiryAttachment.query.one()
        self.login()
        admin=db.session.get(Admin,self.admin_id)
        admin.is_active=False
        db.session.commit()
        response=self.client.get(self.url(attachment))
        self.assertIn(response.status_code,(302,403))

    def test_configured_missing_scanner_disables_uploads_in_development(self):
        with patch.dict(os.environ,{"ENQUIRY_ATTACHMENT_SCANNER":str(Path(self.tmp.name)/"missing")}):
            self.assertFalse(attachments_enabled())
            with self.assertRaises(AttachmentError):
                store_attachments([upload()])
