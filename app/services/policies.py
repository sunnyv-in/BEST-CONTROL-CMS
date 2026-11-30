from flask import g
from app.extensions import db
from app.models.public_policy import PublicPolicy

def published_policy():
    if "public_policy" not in g:
        record=db.session.get(PublicPolicy,1)
        g.public_policy=record if record and record.published_at and record.privacy.strip() and record.terms.strip() else None
    return g.public_policy
