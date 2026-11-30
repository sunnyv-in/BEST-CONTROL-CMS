"""Dashboard offer amounts must not double-count revisions or represent draft revenue."""
import unittest
from datetime import timezone, date,timedelta,datetime
from decimal import Decimal
from flask import Flask
from app.extensions import db
from app.models import QuoteRequest,CommercialQuote
from app.admin.dashboard import latest_quote_values,status_counts

class DashboardTests(unittest.TestCase):
    def setUp(self):
        app=Flask(__name__)
        app.config["SQLALCHEMY_DATABASE_URI"]="sqlite:///:memory:"
        db.init_app(app)
        self.ctx=app.app_context()
        self.ctx.push()
        db.create_all()
        enquiry=QuoteRequest(customer_name="Test",email="test@example.com",phone="1234567890",enquiry_type="custom",quantity=1)
        db.session.add(enquiry)
        db.session.commit()
        self.enquiry_id=enquiry.id

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.ctx.pop()

    def add(self,status,amount,previous=None,archived=False,expired=False):
        valid=date.today()+timedelta(days=-1 if expired else 1)
        q=CommercialQuote(enquiry_id=self.enquiry_id,status=status,previous_id=previous,
            archived_at=datetime.now(timezone.utc).replace(tzinfo=None) if archived else None,payload={"total":amount,"valid_until":valid.isoformat()})
        db.session.add(q)
        db.session.commit()
        return q.id

    def test_values_exclude_superseded_archived_draft_and_expired(self):
        original=self.add("issued","100.00")
        self.add("accepted","125.50",previous=original)
        self.add("sent","200.00")
        self.add("draft","999.00")
        self.add("accepted","500.00",archived=True)
        self.add("issued","600.00",expired=True)
        self.add("accepted","NaN")
        amounts,invalid=latest_quote_values()
        self.assertEqual(amounts,{"open":Decimal("200.00"),"accepted":Decimal("125.50")})
        self.assertEqual(invalid,1)
        self.assertEqual(status_counts(CommercialQuote,CommercialQuote.archived_at.is_(None))["accepted"],2)
