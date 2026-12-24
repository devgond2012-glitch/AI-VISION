import hmac
import os
from urllib.parse import urlsplit

from flask import current_app, jsonify, request


def hosted_web_enabled():
    """Return True when the dashboard is running in hosted web mode."""
    return os.getenv("VISION_HOSTED_WEB", "").strip().casefold() in {
        "1", "true", "yes",
    }


def require_hosted_login():
    """Enforce HTTP Basic Auth and same-origin mutation checks in hosted mode."""
    if not hosted_web_enabled() or request.endpoint in {"health", "pages.health"}:
        return None

    username = os.getenv("VISION_WEB_USERNAME", "")
    password = os.getenv("VISION_WEB_PASSWORD", "")
    if not username or not password:
        return jsonify({"error": "Hosted login credentials are not configured."}), 503

    authorization = request.authorization
    if (
        authorization
        and authorization.type.casefold() == "basic"
        and authorization.username is not None
        and authorization.password is not None
        and hmac.compare_digest(
            authorization.username.encode("utf-8"), username.encode("utf-8")
        )
        and hmac.compare_digest(
            authorization.password.encode("utf-8"), password.encode("utf-8")
        )
    ):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("Origin", "")
            parsed_origin = urlsplit(origin)
            if (
                parsed_origin.scheme.casefold() not in {"http", "https"}
                or not parsed_origin.netloc
                or parsed_origin.netloc.casefold() != request.host.casefold()
            ):
                return jsonify({"error": "Cross-origin changes are not allowed."}), 403
        return None

    response = current_app.response_class(status=401)
    response.headers["WWW-Authenticate"] = 'Basic realm="Vision AI"'
    return response


def register_security_middleware(app):
    """Register hosted authentication and origin checks on a Flask app."""
    app.before_request(require_hosted_login)
