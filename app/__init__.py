import click
from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from config import Config

# instantiate extensions

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = "main.login"


def create_app(config_overrides=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides is not None:
        app.config.update(config_overrides)

    

    # extension binding
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    # import models so SQLAlchemy tables are registered
    from app import models  # noqa: F401
    from app.models import User
    from app.routes import main

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.cli.command("make-admin")
    @click.argument("username")
    def make_admin(username):
        user = User.query.filter_by(username=username).first()

        if user is None:
            raise click.ClickException(f"No account found for username {username}")

        user.is_admin = True
        db.session.commit()
        click.echo(f"{username} is now an admin")

    app.register_blueprint(main)

    return app
