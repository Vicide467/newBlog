from flask import Blueprint, flash, redirect, render_template, request, url_for, abort

from flask_login import current_user, login_required, login_user, logout_user

from app import db
from app.forms import (
    EmailForm,
    EmailVerificationForm,
    LoginForm,
    ModerationForm,
    PostForm,
    RegisterForm,
    ReportForm,
)
from app.models import Post, PostReport, User
from functools import wraps

import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash
import smtplib
from email.message import EmailMessage


main = Blueprint("main", __name__)


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)

        return view(*args, **kwargs)

    return wrapped_view


@main.route("/", methods=["GET"])
# ==============================================
@main.route("/index", methods=["GET"])
def index():
    title = "Home"
    page = request.args.get("page", 1, type=int)
    query_text = request.args.get("q", "").strip()

    posts_query = Post.query.filter_by(status="published")
    if query_text:
        search_pattern = f"%{query_text}%"
        posts_query = posts_query.filter(
            Post.title.ilike(search_pattern) | Post.body.ilike(search_pattern)
        )

    posts = posts_query.order_by(Post.id.desc()).paginate(
        page=page, per_page=6, error_out=False
    )

    return render_template(
        "index.html", title=title, posts=posts, query_text=query_text
    )


@main.route("/post/<int:post_id>")
def post_detail(post_id):
    post = Post.query.filter_by(id=post_id, status="published").first_or_404()
    return render_template("post.html", post=post, form=ReportForm())

@main.route("/admin/reports")
@admin_required
def reported_posts():
    reports = PostReport.query.filter_by(resolved=False).order_by(
        PostReport.created_at.desc()
    ).all()
    return render_template("admin/reports.html", reports=reports, form=ModerationForm())

@main.route("/admin/posts/<int:post_id>/toggle-visibility", methods=["POST"])
@admin_required
def toggle_post_visibility(post_id):
    form = ModerationForm()
    if not form.validate_on_submit():
        abort(400)

    post = Post.query.filter_by(id=post_id).first_or_404()

    if post.status == "hidden":
        post.status = "published"
        flash("Post is now visible.")
    else:
        post.status = "hidden"
        flash("Post is now hidden.")

    db.session.commit()
    return redirect(url_for("main.reported_posts"))

@main.route("/post/<int:post_id>/report", methods=["POST"])
@login_required
def report_post(post_id):
    post = Post.query.filter_by(id=post_id, status="published").first_or_404()
    form =ReportForm()

    if not form.validate_on_submit():
        abort(400)

    existing = PostReport.query.filter_by(
        post_id=post.id,
        reporter_id=current_user.id,
    ).first()

    if existing:
        flash("You have already reported this post.")
        return redirect(url_for("main.post_detail", post_id=post.id))

    report = PostReport(
        reason=form.reason.data,
        post_id=post.id,
        reporter_id=current_user.id,
    )
    db.session.add(report)
    db.session.commit()

    flash("Post reported. An admin will review it.")
    return redirect (url_for("main.post_detail", post_id=post.id))



# ==============================================


@main.route("/register", methods=["GET", "POST"])
def register():
    title = "register"
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()

        existing_user = User.query.filter_by(username=form.username.data).first()
        if existing_user:
            flash("Username is already taken. Please pick a different one.")
            return render_template("register.html", title=title, form=form)

        existing_email = User.query.filter_by(email=email).first()
        if existing_email:
            flash("That email address is already in use. Please use a different one.")
            return render_template("register.html", title=title, form=form)

        # create a new user instance
        user = User(username=form.username.data, email=email)
        user.set_password(form.password.data)  # hashes password
        db.session.add(user)
        db.session.commit()
        flash(f"Account created for {form.username.data}!")
        return redirect(url_for("main.login"))
    return render_template("register.html", title=title, form=form)


# ==============================================


@main.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    title = "login page"
    name = "Bola"
    if form.validate_on_submit():
        # search db for username
        user = User.query.filter_by(username=form.username.data).first()
        # check if user exists and password is correct
        if user and user.check_password(form.password.data):  # verifies hash
            login_user(user)
            flash("Login successful!")
            return redirect(url_for("main.index"))
        else:
            flash("Login unsuccessful. Please input correct username and password.")
    return render_template("login.html", name=name, title=title, form=form)


# ==============================================


# ==============================================


# ==============================================


# ==============================================


@main.route("/contact", methods=["GET"])
def contact():
    title = "Contact page"
    handle = "Contact_us.001"
    mail = "contactus@proton.me"
    return render_template("contact.html", title=title, handle=handle, mail=mail)


@main.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("main.login"))


@main.route("/account/email", methods=["GET", "POST"])
@login_required
def account_email():
    form = EmailForm()

    if request.method == "GET" and current_user.email:
        form.email.data = current_user.email

    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        existing_user = User.query.filter_by(email=email).first()

        if existing_user and existing_user.id != current_user.id:
            form.email.errors.append("That email address is already in use.")
        else:
            host = current_app.config.get("MAILTRAP_HOST")
            port = current_app.config.get("MAILTRAP_PORT")
            username = current_app.config.get("MAILTRAP_USERNAME")
            password = current_app.config.get("MAILTRAP_PASSWORD")
            mail_from = current_app.config.get("MAIL_FROM")

            if not all([host, port, username, password, mail_from]):
                abort(503, description="Email delivery is not configured.")

            if current_user.email == email and current_user.email_verified:
                flash("This email is already verified.")
                return redirect(url_for("main.account_email"))

            if current_user.email != email:
                current_user.email = email
                current_user.email_verified = False

            verification_code = f"{secrets.randbelow(1_000_000):06}"
            current_user.email_verification_code_hash = generate_password_hash(
                verification_code
            )
            current_user.email_verification_expires_at = datetime.now(
                timezone.utc
            ) + timedelta(minutes=10)
            current_user.email_verification_attempts = 0
            try:
                message = EmailMessage()
                message["Subject"] = "Verify your email."
                message["From"] = mail_from
                message["To"] = email
                message.set_content(
                    f"Your verification code is {verification_code}."
                    
                    "This code expires in 10 mins."
                )

                with smtplib.SMTP(host, port) as server:
                    server.starttls()
                    server.login(username, password)
                    server.send_message(message)
            except (smtplib.SMTPException, OSError):
                db.session.rollback()
                flash("The verification email could not be sent. Please try again.")
                return redirect(url_for("main.account_email"))
            
            db.session.commit()
        

            if current_app.debug:
                current_app.logger.warning(
                    "LOCAL email verification code for account %s: %s",
                    current_user.username,
                    verification_code,
                )
            
            flash("A verification code was sent to your email.")
            return redirect(url_for("main.account_email"))
    return render_template("account_email.html", form=form)

@main.route("/account/email/verify", methods=["GET", "POST"])
@login_required
def verify_email():
    form = EmailVerificationForm()

    if current_user.email_verified:
        flash("Your email is already verified.")
        return redirect(url_for("main.account_email"))

    if (
        not current_user.email
        or not current_user.email_verification_code_hash
        or not current_user.email_verification_expires_at
    ):
        flash("Save your email first to create a verification code.")
        return redirect(url_for("main.account_email"))

    if form.validate_on_submit():
        expires_at = current_user.email_verification_expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) >= expires_at:
            current_user.email_verification_code_hash = None
            current_user.email_verification_expires_at = None
            current_user.email_verification_attempts = 0
            db.session.commit()
            flash("That code expired. Save your email again to get a new code.")
            return redirect(url_for("main.account_email"))

        if current_user.email_verification_attempts >= 5:
            flash("Too many attempts. Save your email again to get a new code.")
            return redirect(url_for("main.account_email"))

        if check_password_hash(
            current_user.email_verification_code_hash,
            form.code.data,
        ):
            current_user.email_verified = True
            current_user.email_verification_code_hash = None
            current_user.email_verification_expires_at = None
            current_user.email_verification_attempts = 0
            db.session.commit()
            flash("Email verified.")
            return redirect(url_for("main.account_email"))

        current_user.email_verification_attempts += 1
        db.session.commit()
        flash("That code was not correct.")

    return render_template("verify_email.html", form=form)


@main.route("/user/<username>")
@login_required
def user(username):
    title = "Profile ig"
    user = User.query.filter_by(username=username).first_or_404()
    posts_query = Post.query.filter_by(user_id=user.id)
    if user.id != current_user.id and not current_user.is_admin:
        posts_query = posts_query.filter_by(status="published")

    posts = posts_query.order_by(Post.id.desc()).all()
    return render_template("user.html", user=user, posts=posts, title=title)


@main.route("/create_post", methods=["GET", "POST"])
@login_required
def create_post():
    if not current_user.email_verified:
        flash("Please verify your email before creating posts.")
        return redirect(url_for("main.account_email"))
    form = PostForm()
    if form.validate_on_submit():
        post = Post(title=form.title.data, body=form.body.data, author=current_user, status="published")
        db.session.add(post)
        db.session.commit()

        flash("Post created!")
        return redirect(url_for("main.index"))

    return render_template("create_post.html", form=form)


@main.route("/post/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)

    if post.author != current_user:
        flash("You can only edit your own posts.")
        return redirect(url_for("main.index"))

    if not current_user.email_verified:
        flash("Please verify your email before editing posts.")
        return redirect(url_for("main.account_email"))

    form = PostForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data
        post.body = form.body.data
        db.session.commit()
        flash("Post updated!")
        return redirect(url_for("main.index"))

    return render_template("edit_post.html", form=form, post=post)


@main.route("/post/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)

    if post.author != current_user:
        flash("You can only delete your own posts.")
        return redirect(url_for("main.index"))

    db.session.delete(post)
    db.session.commit()
    flash("Post deleted!")

    return redirect(url_for("main.index"))
