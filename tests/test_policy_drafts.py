import unittest
from types import SimpleNamespace
from unittest.mock import patch
from flask import Flask
from app.admin import admin_bp
from app.extensions import db, login_manager
from app.models.public_policy import PublicPolicy
from app.services.policy_drafts import PRIVACY_DRAFT, TERMS_DRAFT

class PolicyDraftTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(TESTING=True,SECRET_KEY="test-only",SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",WTF_CSRF_ENABLED=False,LOGIN_DISABLED=True)
        db.init_app(self.app)
        login_manager.init_app(self.app)
        self.app.register_blueprint(admin_bp)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.client=self.app.test_client()
        self.path="/admin/settings/policies"

    def tearDown(self):
        db.session.remove()
        db.engine.dispose()
        self.ctx.pop()

    def test_prefill_does_not_publish_and_existing_text_is_preserved(self):
        with patch("app.admin.policies.current_user",SimpleNamespace(role="owner",id=1)), patch("app.admin.policies.render_template",return_value="ok") as render:
            self.assertEqual(self.client.get(self.path).status_code,200)
            form=render.call_args.kwargs["form"]
            self.assertEqual(form.privacy.data,PRIVACY_DRAFT)
            self.assertEqual(form.terms.data,TERMS_DRAFT)
            self.assertIsNone(db.session.get(PublicPolicy,1))
            db.session.add(PublicPolicy(id=1,privacy="Existing privacy",terms="Existing terms"))
            db.session.commit()
            self.assertEqual(self.client.get(self.path).status_code,200)
            self.assertEqual(render.call_args.kwargs["form"].privacy.data,"Existing privacy")

    def test_review_required_for_publication(self):
        with patch("app.admin.policies.current_user",SimpleNamespace(role="owner",id=1)), patch("app.admin.policies.render_template",return_value="ok"):
            data={"privacy":PRIVACY_DRAFT,"terms":TERMS_DRAFT}
            self.assertEqual(self.client.post(self.path,data=data).status_code,200)
            self.assertIsNone(db.session.get(PublicPolicy,1))
            data["reviewed"]="y"
            self.assertEqual(self.client.post(self.path,data=data).status_code,302)
            self.assertIsNotNone(db.session.get(PublicPolicy,1).published_at)
