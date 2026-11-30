from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, IntegerField, BooleanField
from wtforms.validators import DataRequired, InputRequired, Email, Length, NumberRange, Optional, Regexp

def strip(value):
    return value.strip() if isinstance(value, str) else value

class QuoteRequestForm(FlaskForm):
    enquiry_type = SelectField("Request type", choices=[
        ("existing", "Existing product"), ("modified", "Modify an existing product"), ("custom", "Custom transformer")
    ], validators=[DataRequired()])
    product_id = SelectField("Transformer", coerce=int, choices=[])
    quantity = IntegerField("Quantity", validators=[InputRequired(), NumberRange(min=1, max=1000000)], default=1)
    customer_name = StringField("Your name", filters=[strip], validators=[DataRequired(), Length(max=150)])
    company_name = StringField("Company (optional)", filters=[strip], validators=[Optional(), Length(max=150)])
    email = StringField("Email", filters=[strip], validators=[DataRequired(), Email(), Length(max=150)])
    phone = StringField("Phone", filters=[strip], validators=[DataRequired(), Length(min=7,max=30), Regexp(r"^[+0-9 ()-]+$")])
    contact_preference = SelectField("Preferred reply", choices=[("any","Any"),("email","Email"),("phone","Phone"),("whatsapp","WhatsApp")])
    application = StringField("Application (optional)", filters=[strip], validators=[Optional(), Length(max=200)])
    specifications = TextAreaField("Technical requirements (optional)", filters=[strip], validators=[Optional(), Length(max=4000)])
    additional_requirements = TextAreaField("Message / additional requirements", filters=[strip], validators=[Optional(), Length(max=4000)])
    consent = BooleanField("I agree that BEST CONTROL may use these details to respond to my enquiry.", validators=[DataRequired()])
    website_check = StringField("Leave blank", validators=[Optional(), Length(max=0)])
