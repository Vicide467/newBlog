import os

basedir = os.path.abspath(os.path.dirname(__file__))



class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    if not SECRET_KEY:
        raise RuntimeError("Set the SECRET_KEY environment variable before starting the app.")


    SQLALCHEMY_DATABASE_URI = "sqlite:///"+os.path.join(basedir, "blog.db")

    RESEND_API_KEY = os.environ.get("RESEND_API_KEY")
    EMAIL_FROM = os.environ.get("EMAIL_FROM")