import unittest
from flask import Flask
from cryptography.fernet import Fernet
from app.extensions import db,load_user
from app.models import Admin
from app.models.staff_invitation import StaffInvitation
from app.services.staff_invites import issue,verify_email,setup_key
from app.services.staff_management import change_staff

class StaffManagementTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(SECRET_KEY="test-only-"+"0123456789abcdefghijklmnopqrstuvwxyz"*2,
            ADMIN_MFA_KEY=Fernet.generate_key().decode(),SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        db.init_app(self.app)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.staff=Admin(username="employee",email="wrong@example.com",full_name="Employee",role="sales")
        self.staff.set_password("initial-test-password")
        db.session.add(self.staff)
        db.session.commit()
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()
    def test_email_change_revokes_invite_and_credentials(self):
        token,otp=issue(self.staff,now=1800)
        db.session.commit()
        proof=verify_email(token,otp,1800)
        self.assertTrue(setup_key(proof,1800))
        old=self.staff.get_id()
        change_staff(self.staff,"email","correct@example.com")
        db.session.commit()
        self.assertEqual(self.staff.email,"correct@example.com")
        self.assertFalse(self.staff.check_password("initial-test-password"))
        self.assertIsNone(load_user(old))
        self.assertIsNone(setup_key(proof,1800))
        self.assertIsNone(db.session.get(StaffInvitation,self.staff.id))
        self.assertIsNone(self.staff.mfa_secret)
        self.assertTrue(self.staff.is_active)
        self.assertTrue(issue(self.staff,1800)[0])
    def test_removal_of_unenrolled_active_staff_requires_confirmation(self):
        ident=self.staff.id
        token,otp=issue(self.staff,1800)
        db.session.commit()
        proof=verify_email(token,otp,1800)
        self.assertTrue(setup_key(proof,1800))
        with self.assertRaises(ValueError):
            change_staff(self.staff,"remove","wrong")
        change_staff(self.staff,"remove","employee")
        db.session.commit()
        self.assertEqual(self.staff.id,ident)
        self.assertEqual(self.staff.role,"removed")
        self.assertIsNone(setup_key(proof,1800))
        self.assertIsNone(db.session.get(StaffInvitation,ident))
        self.assertFalse(self.staff.is_active)
        self.assertNotEqual(self.staff.username,"employee")
        self.assertNotEqual(self.staff.email,"wrong@example.com")
        self.assertFalse(self.staff.check_password("initial-test-password"))
        self.assertIsNone(load_user(self.staff.get_id()))
        with self.assertRaises(ValueError):
            change_staff(self.staff,"email","new@example.com")
        with self.assertRaises(ValueError):
            issue(self.staff,1800)
    def test_owner_protected_and_enrolled_requires_disable(self):
        self.staff.mfa_secret="encrypted"
        db.session.commit()
        with self.assertRaises(ValueError):
            change_staff(self.staff,"email","correct@example.com")
        self.staff.is_active=False
        db.session.commit()
        change_staff(self.staff,"email","correct@example.com")
        db.session.commit()
        self.assertFalse(self.staff.is_active)
        self.assertIsNone(self.staff.mfa_secret)
        self.staff.role="owner"
        db.session.commit()
        with self.assertRaises(ValueError):
            change_staff(self.staff,"email","other@example.com")
        with self.assertRaises(ValueError):
            change_staff(self.staff,"remove",self.staff.username)

    def test_remove_disabled_and_enrolled_accounts(self):
        from app.services.admin_mfa import enroll
        import pyotp
        enroll(self.staff,pyotp.random_base32(),-1,self.staff.email)
        db.session.commit()
        old=self.staff.get_id()
        change_staff(self.staff,"remove","employee")
        db.session.commit()
        self.assertIsNone(load_user(old))
        self.assertIsNone(self.staff.mfa_secret)
        self.assertIsNone(self.staff.email_verified_at)
        second=Admin(username="other",email="other@example.com",full_name="Other",role="catalogue",is_active=False)
        second.set_password("another-password")
        db.session.add(second)
        db.session.commit()
        change_staff(second,"remove","other")
        db.session.commit()
        self.assertEqual(second.role,"removed")
