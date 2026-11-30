from datetime import datetime, timezone

from app.extensions import db


def utcnow():
    # Preserve naive UTC values used by the existing SQLite schema.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampMixin:
    """
    Adds created_at and updated_at timestamps
    to any model that inherits from it.
    """

    created_at = db.Column(
        db.DateTime,
        default=utcnow,
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime,
        default=utcnow,
        onupdate=utcnow,
        nullable=False
    )


class BaseModel(db.Model):
    """
    Base model shared by all database models.
    """

    __abstract__ = True

    id = db.Column(
        db.Integer,
        primary_key=True
    )