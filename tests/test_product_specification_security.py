import unittest
from pathlib import Path
from flask import Flask, request
from werkzeug.datastructures import MultiDict
from app.extensions import db
from app.models import Category, Product, ProductSpecification, SpecificationLibrary
from app.services.product_specification_service import save_product_specifications

class ProductSpecificationSecurityTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config["SQLALCHEMY_DATABASE_URI"]="sqlite:///:memory:"
        db.init_app(self.app)
        self.ctx=self.app.app_context()
        self.ctx.push()
        db.create_all()
        self.product=Product(name="Test",slug="test",category=Category(name="Test",slug="test"))
        self.first=SpecificationLibrary(name="Voltage",group="Electrical",is_active=True)
        self.second=SpecificationLibrary(name="Current",group="Electrical",is_active=True)
        self.inactive=SpecificationLibrary(name="Old",group="Electrical",is_active=False)
        db.session.add_all([self.product,self.first,self.second,self.inactive])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def submit(self,fields):
        with self.app.test_request_context("/",method="POST",data=MultiDict(fields)):
            save_product_specifications(self.product,request)

    def test_mixed_rows_preserve_values(self):
        self.submit([("specification_id[]",str(self.first.id)),("specification_value[]","230 V"),
                     ("custom_specification_name[]","Finish"),("custom_specification_value[]","Black"),
                     ("specification_id[]",str(self.second.id)),("specification_value[]","5 A")])
        db.session.commit()
        records=ProductSpecification.query.order_by(ProductSpecification.display_order).all()
        self.assertEqual([(r.specification_library_id,r.custom_name,r.value) for r in records],
                         [(self.first.id,None,"230 V"),(self.second.id,None,"5 A"),(None,"Finish","Black")])

    def test_reject_unknown_inactive_and_unpaired_fields(self):
        for fields in ([("specification_id[]","999999"),("specification_value[]","x")],
                       [("specification_id[]",str(self.inactive.id)),("specification_value[]","x")],
                       [("specification_id[]",str(self.first.id))],
                       [("custom_specification_name[]",""),("custom_specification_value[]","x")],
                       [("custom_specification_name[]","x"*121),("custom_specification_value[]","x")]):
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                self.submit(fields)
        self.assertEqual(ProductSpecification.query.count(),0)

    def test_editor_has_no_unpaired_placeholder_fields(self):
        template=(Path(__file__).resolve().parents[1]/"app/templates/admin/products/editor.html").read_text(encoding="utf-8")
        self.assertNotIn('name="specification_id[]" value="custom"',template)
        self.assertNotIn('name="custom_specification_name[]" value=""',template)
