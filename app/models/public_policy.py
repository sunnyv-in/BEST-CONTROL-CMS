from app.extensions import db

class PublicPolicy(db.Model):
    __tablename__="public_policy"
    id=db.Column(db.Integer,primary_key=True)
    privacy=db.Column(db.Text,nullable=False,default="")
    terms=db.Column(db.Text,nullable=False,default="")
    published_at=db.Column(db.DateTime,nullable=True)
