from app.extensions import db
from app.models.base import BaseModel, TimestampMixin

class WebsiteSettings(TimestampMixin, BaseModel):
    """Independent public appearance settings; never store credentials here."""
    __tablename__ = "website_settings"
    payload = db.Column(db.JSON, nullable=False, default=dict)
