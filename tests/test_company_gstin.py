import unittest
from flask import Flask
from werkzeug.datastructures import MultiDict
from app.forms.company_settings_form import CompanySettingsForm

class CompanyGSTINTests(unittest.TestCase):
    def test_optional_gstin_and_format(self):
        app=Flask(__name__)
        app.config.update(SECRET_KEY="test-only",WTF_CSRF_ENABLED=False)
        with app.test_request_context("/",method="POST"):
            self.assertTrue(CompanySettingsForm(formdata=MultiDict()).validate())
            form=CompanySettingsForm(formdata=MultiDict({"gstin":"07abcde1234f1z5","show_gstin":"y"}))
            self.assertTrue(form.validate(),form.errors)
            self.assertEqual(form.gstin.data,"07ABCDE1234F1Z5")
            self.assertFalse(CompanySettingsForm(formdata=MultiDict({"gstin":"invalid"})).validate())
            self.assertFalse(CompanySettingsForm(formdata=MultiDict({"show_gstin":"y"})).validate())
