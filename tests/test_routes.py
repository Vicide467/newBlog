import os
import secrets
import unittest
import smtplib
from unittest.mock import patch
from html.parser import HTMLParser
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash
from app.models import Post, PostReport, User

TEST_SECRET_KEY = secrets.token_hex(32)
os.environ["SECRET_KEY"] = TEST_SECRET_KEY

from app import create_app, db


class CsrfTokenParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.token = None

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            attributes = dict(attrs)
            if attributes.get("name") == "csrf_token":
                self.token = attributes.get("value")


def extract_csrf_token(response):
    parser = CsrfTokenParser()
    parser.feed(response.get_data(as_text=True))
    if parser.token is None:
        raise AssertionError("The response did not contain a CSRF token.")
    return parser.token


class BlogRoutesTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
               {
                    "TESTING": True,
                    "DEBUG": True,
                    "SECRET_KEY": TEST_SECRET_KEY,
                    "SQLALCHEMY_DATABASE_URI": "sqlite://",
                    "WTF_CSRF_ENABLED": True,
                    "MAILTRAP_HOST": "sandbox.smtp.mailtrap.io",
                    "MAILTRAP_PORT": 2525,
                    "MAILTRAP_USERNAME": "test-user",
                    "MAILTRAP_PASSWORD": "test-password",
                    "MAIL_FROM": "test@example.com",
                }
        )
        self.client = self.app.test_client()

        with self.app.app_context():
            self.assert_isolated_database()
            db.create_all()
            self.author = User(username="author", email_verified=True)
            self.author.set_password("author-password")
            self.viewer = User(username="viewer")
            self.viewer.set_password("viewer-password")
            self.admin = User(username="admin", is_admin=True)
            self.admin.set_password("admin-password")
            db.session.add_all([self.author, self.viewer, self.admin])
            db.session.commit()
            self.author_id = self.author.id
            self.viewer_id = self.viewer.id
            self.admin_id = self.admin.id



    def tearDown(self):
        with self.app.app_context():
            self.assert_isolated_database()
            db.session.remove()
            db.drop_all()

    def assert_isolated_database(self):
        self.assertEqual(db.engine.url.drivername, "sqlite")
        self.assertIsNone(
            db.engine.url.database,
            "Tests must use in-memory SQLite, not a database file.",
        )

    def login_as(self, user_id):
        with self.client.session_transaction() as session:
            session["_user_id"] = str(user_id)
            session["_fresh"] = True

    def create_post(self, author_id, title, status="pending"):
        with self.app.app_context():
            post = Post(
                title=title,
                body=f"Body for {title}",
                status=status,
                user_id=author_id,
            )
            db.session.add(post)
            db.session.commit()
            return post.id

    def get_csrf_token(self, path):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return extract_csrf_token(response)

    def test_registration_login_and_protected_route(self):
        registration_token = self.get_csrf_token("/register")
        response = self.client.post(
            "/register",
            data={
                "username": "new-member",
                "password": "new-member-password",
                "csrf_token": registration_token,
                "email": "new-member@example.com",
            },
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            registered_user = User.query.filter_by(username="new-member").one()
            self.assertEqual(registered_user.email, "new-member@example.com")
            self.assertFalse(registered_user.email_verified)

        login_token = self.get_csrf_token("/login")
        response = self.client.post(
            "/login",
            data={
                "username": "new-member",
                "password": "new-member-password",
                "csrf_token": login_token,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/user/new-member").status_code, 200)

        self.client.get("/logout")
        response = self.client.get("/create_post")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_registration_rejects_duplicate_email(self):
        with self.app.app_context():
            existing_user = User(
                username="existing-email",
                email="taken@example.com",
            )
            existing_user.set_password("existing-password")
            db.session.add(existing_user)
            db.session.commit()

        registration_token = self.get_csrf_token("/register")
        response = self.client.post(
            "/register",
            data={
                "username": "another-member",
                "password": "another-member-password",
                "email": "TAKEN@example.com",
                "csrf_token": registration_token,
            },
        )

        self.assertEqual(response.status_code,200)
        with self.app.app_context():
            self.assertIsNone(
                User.query.filter_by(username="another-member").first()
            )

    def test_account_email_rejects_duplicate_email(self):
        with self.app.app_context():
            existing_user = User(
                username="email-owner",
                email="used@example.com"
            )
            existing_user.set_password("owner-password")
            db.session.add(existing_user)
            db.session.commit()

        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email")
        response = self.client.post(
            "/account/email",
            data={
                "email": "USED@example.com",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code,200)
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertIsNone(viewer.email)

    @patch("app.routes.smtplib.SMTP")
    def test_account_email_update_creates_verification_request(self, mock_send):
        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email")

        response = self.client.post(
            "/account/email",
            data={
                "email": "UPDATED@Example.com",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/account/email", response.headers["Location"])
        mock_send.assert_called_once()

        with self.app.app_context():
            viewer = db.session.get(User,self.viewer_id)
            self.assertEqual(viewer.email, "updated@example.com")
            self.assertFalse(viewer.email_verified)
            self.assertIsNotNone(viewer.email_verification_code_hash)
            self.assertIsNotNone(viewer.email_verification_expires_at)
            self.assertEqual(viewer.email_verification_attempts, 0)

    def test_successful_email_verification(self):
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            viewer.email = "viewer@example.com"
            viewer.email_verified = False
            viewer.email_verification_code_hash = generate_password_hash("123456")
            viewer.email_verification_expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=10)
            )
            viewer.email_verification_attempts = 0
            db.session.commit()

        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email/verify")

        response = self.client.post(
            "/account/email/verify",
            data={
                "code": "123456",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn('/account/email', response.headers["Location"])

        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertTrue(viewer.email_verified)
            self.assertIsNone(viewer.email_verification_code_hash)
            self.assertIsNone(viewer.email_verification_expires_at)
            self.assertEqual(viewer.email_verification_attempts, 0)

    @patch("app.routes.smtplib.SMTP")
    def test_account_email_send_failure_does_not_save_verification(self, mock_send):
        self.login_as(self.viewer_id)
        mock_send.side_effect = smtplib.SMTPException("Delivery failed")
        csrf_token = self.get_csrf_token("/account/email")

        response = self.client.post(
            "/account/email",
            data={
                "email": "FAILED@Example.com",
                "csrf_token": csrf_token
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/account/email", response.headers["Location"])
        mock_send.assert_called_once()

        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertIsNone(viewer.email)
            self.assertFalse(viewer.email_verified)
            self.assertIsNone(viewer.email_verification_code_hash)
            self.assertIsNone(viewer.email_verification_expires_at)
            self.assertEqual(viewer.email_verification_attempts, 0)

    def test_incorrect_email_verification_code(self):
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            viewer.email = "viewer@example.com"
            viewer.email_verified = False
            viewer.email_verification_code_hash = generate_password_hash('123456')
            viewer.email_verification_expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=10)
            )
            viewer.email_verification_attempts = 0
            db.session.commit()

        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email/verify")

        response = self.client.post(
            "/account/email/verify",
            data={
                "code": "654321",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 200)
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertFalse(viewer.email_verified)
            self.assertEqual(viewer.email_verification_attempts, 1)
            self.assertIsNotNone(viewer.email_verification_code_hash)
            self.assertIsNotNone(viewer.email_verification_expires_at)

    def test_expired_email_verification_code(self):
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            viewer.email = "viewer@example.com"
            viewer.email_verified = False
            viewer.email_verification_code_hash = generate_password_hash("123456")
            viewer.email_verification_expires_at = (
                datetime.now(timezone.utc) - timedelta(minutes=1)
            )
            viewer.email_verification_attempts = 0
            db.session.commit()

        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email/verify")

        response = self.client.post(
            "/account/email/verify",
            data={
                "code": "123456",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/account/email", response.headers["Location"])

        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertFalse(viewer.email_verified)
            self.assertIsNone(viewer.email_verification_code_hash)
            self.assertIsNone(viewer.email_verification_expires_at)
            self.assertEqual(viewer.email_verification_attempts, 0)

    def test_email_verification_attempt_limit(self):
        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            viewer.email = "viewer@example.com"
            viewer.email_verified = False
            viewer.email_verification_code_hash = generate_password_hash("123456")
            viewer.email_verification_expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=10)
            )
            viewer.email_verification_attempts = 5
            db.session.commit()

        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token("/account/email/verify")

        response = self.client.post(
            "/account/email/verify",
            data={
                "code": "654321",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/account/email", response.headers["Location"])

        with self.app.app_context():
            viewer = db.session.get(User, self.viewer_id)
            self.assertFalse(viewer.email_verified)
            self.assertEqual(viewer.email_verification_attempts, 5)

    def test_verified_user_post_publishes_immediately(self):
        self.login_as(self.author_id)
        csrf_token = self.get_csrf_token("/create_post")

        response = self.client.post(
            "/create_post",
            data={
                "title": "Immediately visible post",
                "body": "A  verified author's new post.",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            post = Post.query.filter_by(
                user_id=self.author_id,
                title="Immediately visible post",
            ).one()
            self.assertEqual(post.status, "published")

        homepage = self.client.get("/")
        self.assertIn(b"Immediately visible post", homepage.data)


    def test_unverified_user_cannot_create_posts(self):
        self.login_as(self.viewer_id)

        self.assertEqual(self.client.get("/").status_code,200)

        response = self.client.get("/create_post")
        self.assertEqual(response.status_code,302)
        self.assertIn("/account/email", response.headers["Location"])

        response = self.client.post(
            "/create_post",
            data={"title": "Should not be created", "body": "Test body"},
        )
        self.assertEqual(response.status_code,302)
        self.assertIn("/account/email", response.headers["Location"])

        with self.app.app_context():
            self.assertEqual(
                Post.query.filter_by(user_id=self.viewer_id).count(),0,
            )

    def test_unverified_user_cannot_edit_posts(self):
        post_id = self.create_post(self.viewer_id, "Original title")
        self.login_as(self.viewer_id)
        edit_path = f"/post/{post_id}/edit"

        response = self.client.get(edit_path)
        self.assertEqual(response.status_code,302)
        self.assertIn("/account/email", response.headers["Location"])

        response = self.client.post(
            edit_path,
            data={"title": "Changed title", "body": "Changed body"},
        )
        self.assertEqual(response.status_code,302)
        self.assertIn("/account/email", response.headers["Location"])

        with self.app.app_context():
            post = db.session.get(Post, post_id)
            self.assertEqual(post.title, "Original title")
            

    def test_post_report_starts_unresolved(self):
        post_id = self.create_post(
            self.author_id,
            "Reported post",
            status="published",
        )

        with self.app.app_context():
            report = PostReport(
                reason="Spam",
                post_id=post_id,
                reporter_id=self.viewer_id,
            )
            db.session.add(report)
            db.session.commit()

            saved_report = db.session.get(PostReport, report.id)
            self.assertEqual(saved_report.reason, "Spam")
            self.assertFalse(saved_report.resolved)
            self.assertEqual(saved_report.post_id, post_id)
            self.assertEqual(saved_report.reporter_id, self.viewer_id)

    def test_logged_in_user_can_report_post(self):
        post_id = self.create_post(
            self.author_id,
            "Reportable post",
            status="published",
        )
        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token(f"/post/{post_id}")

        response = self.client.post(
            f"/post/{post_id}/report",
            data={
                "reason": "spam",
                "csrf_token": csrf_token,
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            report = PostReport.query.filter_by(
                post_id=post_id,
                reporter_id=self.viewer_id,
            ).one()
            self.assertEqual(report.reason, "spam")
            self.assertFalse(report.resolved)

    def test_logged_in_user_cannot_report_post_twice(self):
        post_id = self.create_post(
            self.author_id,
            "Duplicate report test",
            status="published",
        )
        self.login_as(self.viewer_id)
        csrf_token = self.get_csrf_token(f"/post/{post_id}")

        for reason in ("spam", "harmful"):
            response = self.client.post(
                f"/post/{post_id}/report",
                data={
                    "reason": reason,
                    "csrf_token": csrf_token,
                },
            )
            self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            report_count = PostReport.query.filter_by(
                post_id=post_id,
                reporter_id=self.viewer_id,
            ).count()
            self.assertEqual(report_count, 1)

    def test_admin_can_toggle_post_visibility(self):
        post_id = self.create_post(
            self.author_id,
            "Visible then hidden",
            status="published",
        )
        self.login_as(self.admin_id)

        csrf_token = self.get_csrf_token("/admin/reports")
        response = self.client.post(
            f"/admin/posts/{post_id}/toggle-visibility",
            data={"csrf_token": csrf_token},
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(db.session.get(Post,post_id).status, "hidden")

        self.assertEqual(self.client.get(f"/post/{post_id}").status_code, 404)
    

    def test_users_can_only_edit_or_delete_their_own_posts(self):
        own_post_id = self.create_post(self.author_id, "Author post")
        other_post_id = self.create_post(self.viewer_id, "Viewer post")
        self.login_as(self.author_id)

        edit_path = f"/post/{own_post_id}/edit"
        edit_token = self.get_csrf_token(edit_path)
        response = self.client.post(
            edit_path,
            data={
                "title": "Updated author post",
                "body": "Updated body",
                "csrf_token": edit_token,
            },
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.get(f"/post/{other_post_id}/edit")
        self.assertEqual(response.status_code, 302)
        response = self.client.post(f"/post/{other_post_id}/delete")
        self.assertEqual(response.status_code, 302)

        with self.app.app_context():
            self.assertEqual(
                db.session.get(Post, own_post_id).title, "Updated author post"
            )
            self.assertIsNotNone(db.session.get(Post, other_post_id))

        response = self.client.post(f"/post/{own_post_id}/delete")
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Post, own_post_id))


    def test_public_pages_and_profiles_only_expose_published_posts(self):
        pending_id = self.create_post(self.author_id, "Pending visibility post")
        published_id = self.create_post(
            self.author_id, "Published visibility post", status="published"
        )
        rejected_id = self.create_post(
            self.author_id, "Rejected visibility post", status="rejected"
        )

        response = self.client.get("/")
        self.assertIn(b"Published visibility post", response.data)
        self.assertNotIn(b"Pending visibility post", response.data)
        self.assertNotIn(b"Rejected visibility post", response.data)
        self.assertEqual(self.client.get(f"/post/{pending_id}").status_code, 404)
        self.assertEqual(self.client.get(f"/post/{published_id}").status_code, 200)
        self.assertEqual(self.client.get(f"/post/{rejected_id}").status_code, 404)

        self.login_as(self.author_id)
        response = self.client.get("/user/author")
        self.assertIn(b"Pending visibility post", response.data)
        self.assertIn(b"Rejected visibility post", response.data)
        self.assertIn(
            f'href="/post/{published_id}">Published visibility post'.encode(),
            response.data,
        )
        self.assertNotIn(
            f'href="/post/{pending_id}">Pending visibility post'.encode(),
            response.data,
        )
        self.assertNotIn(
            f'href="/post/{rejected_id}">Rejected visibility post'.encode(),
            response.data,
        )

        self.login_as(self.viewer_id)
        response = self.client.get("/user/author")
        self.assertIn(b"Published visibility post", response.data)
        self.assertNotIn(b"Pending visibility post", response.data)
        self.assertNotIn(b"Rejected visibility post", response.data)

        self.login_as(self.admin_id)
        response = self.client.get("/user/author")
        self.assertIn(b"Pending visibility post", response.data)
        self.assertIn(b"Rejected visibility post", response.data)


if __name__ == "__main__":
    unittest.main()
