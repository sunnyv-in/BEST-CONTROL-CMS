import re
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, BooleanField
from wtforms.validators import DataRequired, Optional, Email, Length, ValidationError


def strip(value):
    return value.strip() if isinstance(value, str) else value


def phone_format(form, field):
    if not field.data:
        return
    if not re.fullmatch(r"[+0-9 ()-]{7,40}", field.data) or len(re.sub(r"\D", "", field.data)) < 7:
        raise ValidationError("Enter a valid phone number.")


class CompanySettingsForm(FlaskForm):
    gstin = StringField("Business GSTIN (quotation default)", filters=[strip], validators=[Optional(), Length(min=15,max=15)])
    show_gstin = BooleanField("Display GSTIN in public website footer")

    def validate_gstin(self, field):
        if field.data:
            number = field.data.upper()
            if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", number):
                raise ValidationError("Enter a valid 15-character GSTIN format.")
            field.data = number

    def validate_show_gstin(self, field):
        if field.data and not self.gstin.data:
            raise ValidationError("Enter a GSTIN before enabling public display.")

    sales_email = StringField("Public sales email", filters=[strip], validators=[Optional(), Email(), Length(max=150)])
    sales_phone = StringField("Public sales phone", filters=[strip], validators=[Optional(), phone_format])
    whatsapp_number = StringField("Public WhatsApp number (international format)", filters=[strip], validators=[Optional(), Length(max=40)])
    office_address = TextAreaField("Office address", filters=[strip], validators=[Optional(), Length(max=500)])
    factory_address = TextAreaField("Factory address", filters=[strip], validators=[Optional(), Length(max=500)])
    business_hours = StringField("Business hours", filters=[strip], validators=[Optional(), Length(max=150)])
    hero_intro = TextAreaField("Homepage introduction", filters=[strip], validators=[Optional(), Length(max=240)])
    about_text = TextAreaField("Company overview / Our Story", filters=[strip], validators=[Optional(), Length(max=5000)])

    def validate_whatsapp_number(self, field):
        if field.data:
            number = re.sub(r"[+ ()-]", "", field.data)
            if not re.fullmatch(r"[1-9][0-9]{7,14}", number):
                raise ValidationError("Include the country code and valid digits.")
            field.data = number


class ContactForm(FlaskForm):
    name = StringField("Your name", filters=[strip], validators=[DataRequired(), Length(max=150)])
    company = StringField("Company (optional)", filters=[strip], validators=[Optional(), Length(max=150)])
    email = StringField("Email address", filters=[strip], validators=[DataRequired(), Email(), Length(max=150)])
    phone = StringField("Phone (optional)", filters=[strip], validators=[Optional(), phone_format])
    subject = StringField("Subject", filters=[strip], validators=[DataRequired(), Length(max=150)])
    message = TextAreaField("How can we help?", filters=[strip], validators=[DataRequired(), Length(min=5,max=4000)])
    consent = BooleanField("I agree that BEST CONTROL may use my details to respond to this message.", validators=[DataRequired()])
    website_check = StringField("Leave blank", validators=[Optional(), Length(max=0)])
