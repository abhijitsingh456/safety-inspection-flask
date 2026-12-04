import logging
import os

from flask import Flask
from flask_cors import CORS

from .config import Config
from .errors import register_error_handlers
from .extensions import db
from .photo_upload import init_cloudinary


def create_app(config_overrides=None):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE_PATH"])), exist_ok=True)
    # Keep response keys in declaration order (content before page, etc.)
    app.json.sort_keys = False

    db.init_app(app)
    init_cloudinary(app)
    CORS(
        app,
        origins=app.config["CORS_ORIGINS"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers="*",
    )

    from .routes import bp
    app.register_blueprint(bp)
    register_error_handlers(app)

    @app.cli.command("init-db")
    def init_db():
        """Create tables (safe to re-run; existing tables are left alone)."""
        db.create_all()
        print("Database tables created.")

    return app
