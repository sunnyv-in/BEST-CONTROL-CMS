from app.extensions import db

class StaffInvitation(db.Model):
    __tablename__="staff_invitations"
    admin_id=db.Column(db.Integer,db.ForeignKey("admins.id"),primary_key=True)
    version=db.Column(db.Integer,nullable=False)
    token_hash=db.Column(db.String(64),unique=True,nullable=False)
    email_hash=db.Column(db.String(64),nullable=False)
    expires=db.Column(db.Integer,nullable=False)
    attempts=db.Column(db.Integer,nullable=False,default=0)
    proof_hash=db.Column(db.String(64),nullable=True)
    seed=db.Column(db.Text,nullable=True)
    mfa_attempts=db.Column(db.Integer,nullable=False,default=0)
