"""Allocate quotation IDs transactionally, retaining a high-water mark after deletion."""
from sqlalchemy import case, func, select, update
from app.extensions import db
from app.models.commercial_quote import CommercialQuote, CommercialQuoteCounter

def reserve_quote_number(increment=1):
    live_max = select(func.coalesce(func.max(CommercialQuote.id), 0)).scalar_subquery()
    counter = CommercialQuoteCounter.__table__
    result = db.session.execute(update(counter).where(counter.c.id == 1).values(
        last_id=case((counter.c.last_id < live_max, live_max), else_=counter.c.last_id) + increment))
    if result.rowcount != 1:
        raise RuntimeError("Quotation counter is missing. Apply database migrations.")
    return db.session.execute(select(counter.c.last_id).where(counter.c.id == 1)).scalar_one()
