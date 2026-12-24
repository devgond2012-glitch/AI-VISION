import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify

from core.config import MAIN_DIR, RESOURCE_DIR
from core.security import register_security_middleware


def resolve_asset_folders():
    """Return (template_folder, static_folder) for source or frozen runs."""
    if getattr(sys, "frozen", False):
        return RESOURCE_DIR / "templates", RESOURCE_DIR / "static"
    app_directory = Path(MAIN_DIR).resolve()
    return app_directory.parent / "templates", app_directory / "static"


def register_error_handlers(app):
    """Register shared JSON error handlers on the Flask application."""
    @app.errorhandler(413)
    def request_too_large(error):
        return jsonify({
            "error": (
                "The upload is too large. Keep each file under 10 MB "
                "and the complete request under 25 MB."
            )
        }), error.code


def create_app(register_routes=True):
    """Create and configure the Vision Flask dashboard application."""
    env_path = Path(MAIN_DIR).resolve() / ".env.local"
    if env_path.is_file():
        load_dotenv(env_path)

    template_folder, static_folder = resolve_asset_folders()
    app = Flask(
        "main",
        template_folder=str(template_folder),
        static_folder=str(static_folder),
    )
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

    register_security_middleware(app)
    register_error_handlers(app)

    if register_routes:
        from routes import register_blueprints

        register_blueprints(app)

    return app
