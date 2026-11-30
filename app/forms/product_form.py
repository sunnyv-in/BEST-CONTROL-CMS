from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import MultipleFileField

from wtforms import (
    StringField,
    TextAreaField,
    SelectField,
    SelectMultipleField,
    BooleanField,
    SubmitField,
)

from wtforms.validators import DataRequired, Length, ValidationError
from app.models.product import Product
from app.services.product_document_service import MAX_PDF_BYTES
from werkzeug.utils import secure_filename
import re
from app.models.industry import Industry


class ProductForm(FlaskForm):

    product_pdfs = MultipleFileField("Upload product PDFs")
    existing_product_id = None

    def validate_product_pdfs(self, field):
        files = [f for f in (field.data or []) if f and f.filename]
        if len(files) > 5:
            raise ValidationError("Upload up to 5 PDFs at a time.")
        for upload in files:
            name = secure_filename(upload.filename)
            data = upload.stream.read(MAX_PDF_BYTES + 1)
            upload.stream.seek(0)
            if not name.lower().endswith(".pdf") or not data.startswith(b"%PDF-") or len(data) > MAX_PDF_BYTES:
                raise ValidationError("Each file must be a PDF no larger than 15 MB.")

    def validate_slug(self, field):
        slug = re.sub(r"[^a-z0-9]+", "-", (field.data or "").strip().lower()).strip("-")
        if not slug:
            raise ValidationError("Enter a valid URL slug.")
        def taken(value):
            query = Product.query.filter_by(slug=value)
            if self.existing_product_id is not None:
                query = query.filter(Product.id != self.existing_product_id)
            return query.first() is not None
        if self.existing_product_id is not None:
            if taken(slug):
                raise ValidationError("This URL belongs to another product. Choose a unique slug.")
        elif taken(slug):
            model = re.sub(r"[^a-z0-9]+", "-", (self.model_number.data or "").lower()).strip("-")[:60]
            base = (slug[:169-len(model)].rstrip("-") + "-" + model) if model else slug
            slug = base
            index = 2
            while taken(slug):
                suffix = "-" + str(index)
                slug = base[:170-len(suffix)].rstrip("-") + suffix
                index += 1
        field.data = slug

    industry_ids = SelectMultipleField("Applicable industries", coerce=int, choices=[])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.industry_ids.choices = [(i.id, i.name + (" (inactive)" if not i.is_active else ""))
            for i in Industry.query.order_by(Industry.display_order, Industry.name).all()]


    category_id = SelectField(
        "Category",
        coerce=int,
        validators=[DataRequired()]
    )

    name = StringField(
        "Product Name",
        validators=[
            DataRequired(),
            Length(max=150)
        ]
    )

    slug = StringField(
        "Slug",
        validators=[
            DataRequired(),
            Length(max=170)
        ]
    )

    model_number = StringField(
        "Model Number", validators=[Length(max=100)]
    )

    short_description = TextAreaField(
        "Short Description", validators=[Length(max=300)]
    )

    description = TextAreaField(
    "Description"
    )

    primary_image = FileField(
        "Primary Image",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Images only!"
            )
        ]
    )

    featured = BooleanField(
        "Featured"
    )
    
    published = BooleanField(
        "Published",
        default=True
    )

    meta_title = StringField(
    "Meta Title",
    validators=[
        Length(max=255)
    ]
    )

    meta_description = TextAreaField(
        "Meta Description"
    )

    keywords = TextAreaField(
        "Keywords"
    )

    submit = SubmitField(
        "Save Product"
    )