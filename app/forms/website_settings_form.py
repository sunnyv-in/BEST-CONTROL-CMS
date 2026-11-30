from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, BooleanField, SelectField, SelectMultipleField, IntegerField, DateField
from wtforms.validators import DataRequired, Optional, Length, ValidationError, NumberRange
from app.services.website_settings import contrast_with_white, valid_hex

def trim(value):
    return value.strip() if isinstance(value,str) else value

def text(label,limit,required=False):
    return StringField(label,filters=[trim],validators=[DataRequired() if required else Optional(),Length(max=limit)])

class WebsiteSettingsForm(FlaskForm):
    theme=SelectField("Color theme",choices=[("forest","BEST CONTROL green"),("navy","Industrial navy"),("purple","Brand purple"),("graphite","Graphite"),("custom","Custom colors")])
    accent_color=text("Primary accent color (hex)",7,True)
    navbar_color=text("Navigation color (hex)",7,True)
    secondary_color=text("Secondary / orange accent",7,True)
    background_color=text("Page background",7,True)
    footer_color=text("Footer color",7,True)
    hero_title=text("Hero heading",70,True)
    hero_highlight=text("Hero highlighted heading",70,True)
    hero_media_id=SelectField("Hero background (approved company media)",coerce=int,choices=[])
    cta_media_id=SelectField("Quotation banner image (approved company media)",coerce=int,choices=[])
    showcase_ids=SelectMultipleField("Showcase products (up to 6, empty = automatic)",coerce=int,choices=[])
    rotation_seconds=IntegerField("Product rotation interval (seconds)",validators=[NumberRange(min=3,max=15)])
    hero_cta=SelectField("Hero primary action",choices=[("products","Products"),("quote","Request quotation"),("contact","Contact"),("about","About")])
    hero_cta_text=text("Hero button text",40,True)
    about_heading=text("About heading",80,True)
    products_heading=text("Featured products heading",80,True)
    clients_heading=text("Clients heading",80,True)
    certificates_heading=text("Certificates heading",80,True)
    cta_heading=text("Bottom call-to-action heading",100,True)
    cta_text=text("Bottom call-to-action description",240,True)
    show_about=BooleanField("Capabilities strip")
    show_products=BooleanField("Featured products")
    show_industries=BooleanField("Industries")
    show_clients=BooleanField("Our clients")
    show_certificates=BooleanField("Certificates")
    show_gallery=BooleanField("Use approved company imagery")
    show_testimonials=BooleanField("Testimonials")
    show_process=BooleanField("Show capability details")
    clients=TextAreaField("Approved client names (one per line)",filters=[trim],validators=[Length(max=2400)])
    clients_reviewed=BooleanField("I have permission to publish these client names.")
    banner_enabled=BooleanField("Show festival / announcement banner on homepage")
    banner_title=StringField("Banner title",filters=[trim],validators=[Length(max=100)])
    banner_message=TextAreaField("Banner message",filters=[trim],validators=[Optional(),Length(max=300)])
    banner_style=SelectField("Banner design",choices=[("celebration","Festive gold"),("brand","Brand accent"),("notice","Neutral announcement")])
    banner_start=DateField("Start date (IST)",validators=[Optional()])
    banner_end=DateField("End date (IST)",validators=[Optional()])
    banner_media_id=SelectField("Banner image (approved company media)",coerce=int,choices=[])
    banner_link=SelectField("Banner action",choices=[("none","No button"),("products","View products"),("quote","Request quotation"),("contact","Contact us"),("about","About us")])

    def validate_accent_color(self,field):
        if contrast_with_white(field.data)<5:
            raise ValidationError("Use a valid dark hex color with sufficient contrast (e.g. #285c46).")
    def validate_navbar_color(self,field):
        if not valid_hex(field.data):
            raise ValidationError("Enter a valid #RRGGBB color.")
    def validate_secondary_color(self,field):
        if not valid_hex(field.data):
            raise ValidationError("Enter a valid #RRGGBB color.")
    def validate_background_color(self,field):
        if not valid_hex(field.data) or contrast_with_white(field.data)>1.35:
            raise ValidationError("Choose a light background for readable dark text.")
        if self.theme.data=="custom" and contrast_with_white(self.accent_color.data)<4.5*contrast_with_white(field.data):
            raise ValidationError("Choose a lighter background or darker primary accent for readable text.")
    def validate_footer_color(self,field):
        if contrast_with_white(field.data)<5:
            raise ValidationError("Choose a dark footer for readable white text.")
    def validate_showcase_ids(self,field):
        if len(field.data or [])>6:
            raise ValidationError("Select at most six published products.")
    def validate_clients(self,field):
        names=[line.strip() for line in (field.data or "").splitlines() if line.strip()]
        if len(names)>24 or any(len(name)>100 for name in names):
            raise ValidationError("Enter up to 24 client names, each no longer than 100 characters.")
        if self.show_clients.data and names and not self.clients_reviewed.data:
            raise ValidationError("Confirm permission before publishing the entered client names, or turn the section off.")
    def validate_banner_title(self,field):
        if self.banner_enabled.data and not field.data:
            raise ValidationError("Enter a title before enabling the banner.")
    def validate_banner_end(self,field):
        if field.data and self.banner_start.data and field.data<self.banner_start.data:
            raise ValidationError("End date must be on or after the start date.")
