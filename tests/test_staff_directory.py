"""Browser route integration: owner proof, CSRF and never-enrolled staff removal."""
import re
import time
import unittest
from flask import Flask,g
from cryptography.fernet import Fernet
import pyotp
from app.extensions import db,login_manager
from app.models import Admin
from app.models.admin_security import AdminActivity
from app.models.staff_invitation import StaffInvitation
from app.services.admin_mfa import enroll
from app.services.staff_invites import issue
from app.admin import admin_bp
from app.website.routes import website_bp

class StaffDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask("app")
        self.app.config.update(TESTING=True,SECRET_KEY="test-only-"+"0123456789abcdefghijklmnopqrstuvwxyz"*2,
            ADMIN_MFA_KEY=Fernet.generate_key().decode(),SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",SESSION_PROTECTION=None,WTF_CSRF_ENABLED=True)
        db.init_app(self.app)
        login_manager.init_app(self.app)
        self.app.register_blueprint(website_bp)
        self.app.register_blueprint(admin_bp)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.owner=Admin(username="owner",email="owner@example.com",full_name="Owner",role="owner")
        self.owner.set_password("owner-test-password")
        self.seed=pyotp.random_base32()
        enroll(self.owner,self.seed,-1,self.owner.email)
        self.staff=Admin(username="employee",email="employee@example.com",full_name="Employee",role="sales")
        self.staff.set_password("staff-test-password")
        db.session.add_all([self.owner,self.staff])
        db.session.commit()
        issue(self.staff)
        db.session.commit()
        self.client=self.app.test_client()
        self.path="/admin/security/accounts"
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()
    def sign_in(self,account):
        g.pop("_login_user",None)
        with self.client.session_transaction() as sess:
            sess["_user_id"]=account.get_id()
            sess["_fresh"]=True
            sess["mfa_at"]=sess["mfa_last"]=int(time.time())
    def test_owner_can_remove_without_employee_mfa(self):
        self.sign_in(self.owner)
        directory=self.client.get(self.path)
        self.assertEqual(directory.status_code,200)
        self.assertIn(b"Account directory",directory.data)
        self.assertIn(b"Invitation sent",directory.data)
        member=self.staff.id
        page=self.client.get(self.path+f"?member={member}&view=remove")
        self.assertEqual(page.status_code,200)
        self.assertIn(b"Employee codes are never required",page.data)
        self.assertIn(b"confirm-removal",page.data)
        csrf=re.search(rb'name="csrf_token"[^>]*value="([^"]+)"',page.data).group(1).decode()
        data=dict(action="remove",id=str(member),confirm_username="employee",owner_password="owner-test-password",owner_otp=pyotp.TOTP(self.seed).now())
        self.assertEqual(self.client.post(self.path,data=data).status_code,400)
        self.assertEqual(self.staff.role,"sales")
        data["csrf_token"]=csrf
        result=self.client.post(self.path,data=data)
        self.assertEqual(result.status_code,302)
        self.assertEqual(self.staff.role,"removed")
        self.assertIsNone(db.session.get(StaffInvitation,member))
        self.assertEqual(AdminActivity.query.filter_by(event="staff_removed").count(),1)
        self.assertNotIn(b"@employee",self.client.get(self.path).data)
    def test_staff_cannot_access_management(self):
        enroll(self.staff,pyotp.random_base32(),-1,self.staff.email)
        db.session.commit()
        self.sign_in(self.staff)
        self.assertEqual(self.client.get(self.path).status_code,403)
        self.assertEqual(self.client.post(self.path,data={"action":"remove","id":self.owner.id}).status_code,403)
        self.assertEqual(self.owner.role,"owner")
