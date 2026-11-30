import unittest
from unittest.mock import patch
from app import create_app

class GlobalCSRFTests(unittest.TestCase):
    def test_legacy_mutations_require_csrf_before_processing(self):
        with patch.dict("os.environ",{"APP_ENV":"development"}):
            app=create_app()
        app.config.update(TESTING=True,WTF_CSRF_ENABLED=True)
        client=app.test_client()
        for path in ("/admin/company-media/create","/admin/products/1/delete",
                     "/admin/login","/admin/staff-enroll","/admin/security/accounts"):
            with self.subTest(path=path):
                self.assertEqual(client.post(path,data={}).status_code,400)
