from app.extensions import db
from app.models.base import BaseModel, TimestampMixin


class CompanySettings(TimestampMixin, BaseModel):
    __tablename__ = "company_settings"

    gstin = db.Column(db.String(15), nullable=True)
    show_gstin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    sales_email = db.Column(db.String(150), nullable=True)
    sales_phone = db.Column(db.String(40), nullable=True)
    whatsapp_number = db.Column(db.String(20), nullable=True)
    office_address = db.Column(db.String(500), nullable=True)
    factory_address = db.Column(db.String(500), nullable=True)
    business_hours = db.Column(db.String(150), nullable=True)
    hero_intro = db.Column(db.String(240), nullable=True)
    about_text = db.Column(db.String(5000), nullable=True)


class ContactMessage(TimestampMixin, BaseModel):
    __tablename__ = "contact_messages"

    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    company = db.Column(db.String(150))
    phone = db.Column(db.String(40))
    subject = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    consent_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="new")
    admin_notes = db.Column(db.Text)


class CompanyCatalogue(TimestampMixin, BaseModel):
    __tablename__ = "company_catalogue"

    display_name = db.Column(db.String(200), nullable=False)
    file_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    is_public = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
