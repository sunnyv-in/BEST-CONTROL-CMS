import unittest
import time
from datetime import datetime,timezone
from flask import Flask,session,g
from cryptography.fernet import Fernet
import pyotp
from app.extensions import db,load_user,login_manager
from app.models import Admin
from app.services.admin_mfa import matching_step,consume_code,enroll,session_valid,start_session
from app.admin import admin_bp

class AdminMFATests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(TESTING=True,SECRET_KEY="test-only-"+"0123456789abcdefghijklmnopqrstuvwxyz"*2,
            ADMIN_MFA_KEY=Fernet.generate_key().decode(),SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",WTF_CSRF_ENABLED=False)
        db.init_app(self.app)
        login_manager.init_app(self.app)
        self.app.register_blueprint(admin_bp)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.user=Admin(username="tester",email="test@example.com",full_name="Test")
        self.user.set_password("unique-test-password")
        db.session.add(self.user)
        db.session.commit()
        self.seed=pyotp.random_base32()
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()
    def test_code_replay_and_revocation(self):
        now=1800000000
        otp=pyotp.TOTP(self.seed)
        code=otp.at(now)
        self.assertFalse(consume_code(self.user,code,now))
        old=self.user.get_id()
        enroll(self.user,self.seed,-1,self.user.email)
        db.session.commit()
        self.assertNotEqual(old,self.user.get_id())
        self.assertNotIn(self.seed,self.user.mfa_secret)
        self.assertTrue(consume_code(self.user,code,now))
        self.assertFalse(consume_code(self.user,code,now))
        self.assertFalse(consume_code(self.user,"123",now))
        self.assertTrue(consume_code(self.user,otp.at(now+30),now+30))
        self.user.is_active=False
        db.session.commit()
        self.assertFalse(consume_code(self.user,otp.at(now+60),now+60))
    def test_session_requires_enrollment_and_freshness(self):
        with self.app.test_request_context():
            self.assertIsNone(load_user(self.user.get_id()))
            enroll(self.user,self.seed,-1,self.user.email)
            db.session.commit()
            self.assertIsNone(load_user(self.user.get_id()))
            start_session(self.user)
            self.assertIsNotNone(load_user(self.user.get_id()))
            now=int(time.time())
            session["mfa_at"]=session["mfa_last"]=now-1800
            self.assertFalse(session_valid(now))
            self.assertIsNone(load_user(self.user.get_id()))
    def test_login_does_not_accept_password_only(self):
        from unittest.mock import patch
        with patch("app.admin.auth.render_template",return_value="login"):
            client=self.app.test_client()
            result=client.post("/admin/login",data={"username":"tester","password":"unique-test-password","otp":"123456"})
            self.assertEqual(result.status_code,200)
            with client.session_transaction() as s:
                self.assertNotIn("_user_id",s)

    def test_complete_login_and_replay(self):
        from unittest.mock import patch
        enroll(self.user,self.seed,-1,self.user.email)
        db.session.commit()
        code=pyotp.TOTP(self.seed).now()
        with patch("app.admin.auth.render_template",return_value="login"):
            g.pop("_login_user",None)
            client=self.app.test_client()
            response=client.post("/admin/login",data={"username":"tester","password":"unique-test-password","otp":code})
            self.assertEqual(response.status_code,302)
            with client.session_transaction() as s:
                self.assertEqual(s["_user_id"],self.user.get_id())
                self.assertIn("mfa_at",s)
            g.pop("_login_user",None)
            other=self.app.test_client()
            response=other.post("/admin/login",data={"username":"tester","password":"unique-test-password","otp":code})
            self.assertEqual(response.status_code,200)
            with other.session_transaction() as s:
                self.assertNotIn("_user_id",s)
