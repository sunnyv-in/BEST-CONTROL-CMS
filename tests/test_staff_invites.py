import unittest
from flask import Flask
from cryptography.fernet import Fernet
import pyotp
from app.extensions import db
from app.models import Admin
from app.models.staff_invitation import StaffInvitation
from app.services.staff_invites import issue,verify_email,setup_key,activate

class StaffInviteTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(SECRET_KEY="test-only-"+"0123456789abcdefghijklmnopqrstuvwxyz"*2,
            ADMIN_MFA_KEY=Fernet.generate_key().decode(),SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        db.init_app(self.app)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.staff=Admin(username="employee",email="employee@example.com",full_name="Employee",role="sales")
        self.staff.set_password("initial-test-password")
        db.session.add(self.staff)
        db.session.commit()
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()
    def invite(self):
        token,otp=issue(self.staff,now=1800)
        db.session.commit()
        return token,otp
    def test_activate_and_replay(self):
        token,otp=self.invite()
        row=db.session.get(StaffInvitation,self.staff.id)
        self.assertNotEqual(row.token_hash,token)
        self.assertNotEqual(row.email_hash,otp)
        self.assertIsNone(verify_email(token,"not-valid",1800))
        proof=verify_email(token,otp,1800)
        self.assertTrue(proof)
        self.assertIsNone(verify_email(token,otp,1800))
        key=setup_key(proof,1800)
        self.assertTrue(key)
        self.assertTrue(activate(proof,"new-staff-password",pyotp.TOTP(key).at(1800),1800))
        self.assertTrue(self.staff.check_password("new-staff-password"))
        self.assertTrue(self.staff.email_verified_at)
        self.assertIsNone(setup_key(proof,1800))
        self.assertFalse(activate(proof,"another-password",pyotp.TOTP(key).at(1800),1800))
        with self.assertRaises(ValueError):
            issue(self.staff,1800)
    def test_reissue_expiry_and_disable(self):
        first,otp1=self.invite()
        second,otp2=self.invite()
        self.assertIsNone(verify_email(first,otp1,1800))
        self.assertIsNone(verify_email(second,otp2,3600))
        proof=verify_email(second,otp2,1800)
        self.staff.is_active=False
        db.session.commit()
        self.assertIsNone(setup_key(proof,1800))
    def test_owner_forbidden_and_attempt_limit(self):
        token,otp=self.invite()
        for _ in range(5):
            self.assertIsNone(verify_email(token,"invalid",1800))
        self.assertIsNone(verify_email(token,otp,1800))
        self.staff.role="owner"
        db.session.commit()
        with self.assertRaises(ValueError):
            issue(self.staff,1800)
