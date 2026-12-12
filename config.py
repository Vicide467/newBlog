import os

basedir = os.path.abspath(os.path.dirname(__file__))



class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    if not SECRET_KEY:
        raise RuntimeError("Set the SECRET_KEY environment variable before starting the app.")


    SQLALCHEMY_DATABASE_URI = "sqlite:///"+os.path.join(basedir, "blog.db")

    MAILTRAP_HOST = os.environ.get("MAILTRAP_HOST")
    MAILTRAP_PORT = int(os.environ.get("MAILTRAP_PORT", "2525"))
    MAILTRAP_USERNAME = os.environ.get("MAILTRAP_USERNAME")
    MAILTRAP_PASSWORD = os.environ.get("MAILTRAP_PASSWORD")
    MAIL_FROM = os.environ.get("MAIL_FROM")