import unittest
from flask import Flask
from app.extensions import db
from app.services.admin_security import allowed, login_budget, reserve_attempt, refund_verified_attempt, retry_seconds
from app.models import Admin
from app.extensions import load_user

class AdminSecurityTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(SECRET_KEY="test",SQLALCHEMY_DATABASE_URI="sqlite:///:memory:")
        db.init_app(self.app)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()
    def test_permissions(self):
        self.assertTrue(allowed("sales","admin.commercial_quote_pdf"))
        self.assertFalse(allowed("sales","admin.commercial_quote_purge"))
        self.assertFalse(allowed("sales","admin.website_settings"))
        self.assertTrue(allowed("catalogue","admin.product_list"))
        self.assertFalse(allowed("catalogue","admin.enquiry_attachment_download"))
        self.assertFalse(allowed("catalogue","admin.unknown"))
        self.assertTrue(allowed("owner","admin.manage_accounts"))
    def test_session_revocation(self):
        user=Admin(username="tester",email="test@example.com",full_name="Tester",role="sales")
        user.set_password("unique-test-password")
        db.session.add(user)
        db.session.commit()
        old=user.get_id()
        self.assertEqual(load_user(old).id,user.id)
        user.set_password("new-test-password")
        db.session.commit()
        self.assertIsNone(load_user(old))
        self.assertEqual(load_user(user.get_id()).id,user.id)
        user.is_active=False
        db.session.commit()
        self.assertIsNone(load_user(user.get_id()))
    def test_login_budget(self):
        with self.app.test_request_context("/",environ_base={"REMOTE_ADDR":"192.0.2.1"}):
            for _ in range(5):
                self.assertTrue(login_budget("tester",now=1800))
            self.assertFalse(login_budget("TESTER",now=1800))
            self.assertTrue(login_budget("tester",now=2700))

    def test_verified_owner_actions_do_not_exhaust_failure_budget(self):
        with self.app.test_request_context("/",environ_base={"REMOTE_ADDR":"192.0.2.1"}):
            for _ in range(25):
                ticket=reserve_attempt("tester",1800,scope="owner")
                self.assertIsNotNone(ticket)
                refund_verified_attempt(ticket)
                self.assertEqual(ticket,[])
            for _ in range(4):
                self.assertIsNotNone(reserve_attempt("tester",1800,scope="owner"))
            success=reserve_attempt("tester",1800,scope="owner")
            self.assertIsNotNone(success)
            refund_verified_attempt(success)
            refund_verified_attempt(success)
            self.assertIsNotNone(reserve_attempt("tester",1800,scope="owner"))
            self.assertIsNone(reserve_attempt("tester",1800,scope="owner"))
            self.assertIsNotNone(reserve_attempt("tester",1800,scope="login"))
            self.assertIsNotNone(reserve_attempt("tester",2700,scope="owner"))
            self.assertEqual(retry_seconds(2699),1)
    def test_ip_and_account_budgets(self):
        for i in range(3):
            with self.app.test_request_context("/",environ_base={"REMOTE_ADDR":f"192.0.2.{i+1}"}):
                for _ in range(5):
                    self.assertIsNotNone(reserve_attempt("same-account",1800))
        with self.app.test_request_context("/",environ_base={"REMOTE_ADDR":"192.0.2.4"}):
            self.assertIsNone(reserve_attempt("same-account",1800))
            for i in range(20):
                self.assertIsNotNone(reserve_attempt(f"user-{i}",1800))
            self.assertIsNone(reserve_attempt("different-user",1800))
