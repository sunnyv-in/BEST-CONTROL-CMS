from app.extensions import db
from datetime import datetime, timezone

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class LoginBucket(db.Model):
    __tablename__="admin_login_buckets"
    key=db.Column(db.String(64),primary_key=True)
    window=db.Column(db.Integer,primary_key=True)
    count=db.Column(db.Integer,nullable=False)

class AdminActivity(db.Model):
    __tablename__="admin_activity"
    id=db.Column(db.Integer,primary_key=True)
    actor_id=db.Column(db.Integer,nullable=True)
    event=db.Column(db.String(60),nullable=False)
    target=db.Column(db.String(200),nullable=False,default="")
    status=db.Column(db.Integer,nullable=True)
    created_at=db.Column(db.DateTime,nullable=False,default=utcnow,index=True)
