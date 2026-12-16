from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Email, Length, Regexp


class LoginForm(FlaskForm):
    username = StringField("username", validators=[DataRequired()])

    password = PasswordField("password", validators=[DataRequired()])

    remember_me = BooleanField("Remember Me")

    submit = SubmitField("Log In")




class RegisterForm(FlaskForm):
    username = StringField("username", validators=[DataRequired()])

    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=254)],)

    password = PasswordField("password", validators=[DataRequired()])

    submit = SubmitField("Register")

class EmailForm(FlaskForm):
    email = StringField("Email address",validators=[DataRequired(), Email(), Length(max=254)], )
    submit = SubmitField("Save email")


class EmailVerificationForm(FlaskForm):
    code = StringField(
        "Six-digit verification code",
        validators=[
            DataRequired(),
            Regexp(r"^\d{6}$", message="Enter the six-digit code."),
        ],
    )
    submit = SubmitField("Verify email")


class PostForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=120)])
    body = TextAreaField("Body", validators=[DataRequired()])
    submit = SubmitField("Save post")

class ReportForm(FlaskForm):
    reason = SelectField(
        "Reason",
        choices=[
            ("spam", "Spam"),
            ("harmful", "Harmful or abusive"),
            ("misinformation", "Misinformation"),
            ("other", "Other")
        ],
        validators=[DataRequired()],
    )
    submit = SubmitField("Submit report")

class ModerationForm(FlaskForm):
    pass