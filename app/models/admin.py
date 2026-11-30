from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class Admin(UserMixin, TimestampMixin, BaseModel):
    __tablename__ = "admins"

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    full_name = db.Column(
        db.String(120),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    role = db.Column(db.String(20), nullable=False, default="owner", server_default="owner")
    auth_version = db.Column(db.Integer, nullable=False, default=0, server_default="0")

    mfa_secret = db.Column(db.Text, nullable=True)
    mfa_last_step = db.Column(db.Integer, nullable=False, default=-1, server_default="-1")
    email_verified_at = db.Column(db.DateTime, nullable=True)

    def get_id(self):
        return f"{self.id}:{self.auth_version or 0}"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.auth_version = (self.auth_version or 0) + 1

    def check_password(self, password):
        return check_password_hash(
            self.password_hash,
            password
        )

    def __repr__(self):
        return f"<Admin {self.username}>"