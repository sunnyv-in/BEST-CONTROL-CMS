"""Dashboard offer amounts must not double-count revisions or represent draft revenue."""
import unittest
from datetime import timezone, date,timedelta,datetime
from zoneinfo import ZoneInfo
from decimal import Decimal
from flask import Flask
from app.extensions import db
from app.models import QuoteRequest,CommercialQuote
from app.admin.dashboard import latest_quote_values,status_counts,quotation_summary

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
        valid=datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=-1 if expired else 1)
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

    def test_draft_and_rejected_revision_do_not_erase_accepted_value(self):
        accepted=self.add("accepted","125.50")
        draft=self.add("draft","150.00",previous=accepted)
        amounts,counts,_=quotation_summary()
        self.assertEqual(amounts["accepted"],Decimal("125.50"))
        self.assertEqual(counts["accepted"],1)
        db.session.get(CommercialQuote,draft).status="rejected"
        db.session.commit()
        self.assertEqual(quotation_summary()[0]["accepted"],Decimal("125.50"))

    def test_archived_chain_counts_latest_acceptance_once(self):
        first=self.add("accepted","100.00",archived=True)
        second=self.add("accepted","125.50",previous=first,archived=True)
        self.add("rejected","150.00",previous=second,archived=True)
        amounts,counts,_=quotation_summary()
        self.assertEqual(amounts["accepted"],Decimal("0"))
        self.assertEqual(amounts["archived_accepted"],Decimal("125.50"))
        self.assertEqual(counts["archived_accepted"],1)

    def test_latest_accepted_revision_replaces_earlier_acceptance(self):
        first=self.add("accepted","100.00")
        self.add("accepted","125.50",previous=first)
        self.assertEqual(quotation_summary()[0]["accepted"],Decimal("125.50"))
