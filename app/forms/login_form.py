from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import DataRequired, Length, Regexp


class LoginForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=80)
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(), Length(max=256)
        ]
    )

    otp = PasswordField("Authenticator code",validators=[DataRequired(),Regexp(r"^[0-9]{6}$")])

    submit = SubmitField("Login")