from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    StringField,
    TextAreaField,
    IntegerField,
    BooleanField,
    SubmitField,
)
from wtforms.validators import DataRequired, Length, NumberRange


class TestimonialForm(FlaskForm):
    customer_name = StringField(
        "Customer Name",
        validators=[
            DataRequired(),
            Length(max=150)
        ]
    )

    company_name = StringField(
        "Company Name",
        validators=[
            Length(max=150)
        ]
    )

    designation = StringField(
        "Designation",
        validators=[
            Length(max=150)
        ]
    )

    testimonial = TextAreaField(
        "Testimonial",
        validators=[
            DataRequired()
        ]
    )

    photo = FileField(
        "Customer Photo",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Image files only!"
            )
        ]
    )

    rating = IntegerField(
        "Rating",
        default=5,
        validators=[
            DataRequired(),
            NumberRange(min=1, max=5)
        ]
    )

    display_order = IntegerField(
        "Display Order",
        default=0,
        validators=[
            NumberRange(min=0)
        ]
    )

    is_active = BooleanField(
        "Active",
        default=True
    )

    featured = BooleanField(
        "Featured",
        default=False
    )

    submit = SubmitField(
        "Save Testimonial"
    )