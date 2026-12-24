from flask import Blueprint, abort, jsonify, render_template

from core.compat import resolve_main_attr
from core.config import GEMINI_KEY, GROQ_KEY, TAVILY_KEY
from media.media_service import check_image_engine

bp = Blueprint("pages", __name__)

MODULE_ROUTES = frozenset({
    "home", "chat", "memory", "search", "media", "documents",
    "voice", "live", "settings", "house-price",
})


@bp.get("/health")
def health():
    return jsonify({"ok": True})


@bp.route("/")
def home():
    groq_key = resolve_main_attr("GROQ_KEY", GROQ_KEY)
    gemini_key = resolve_main_attr("GEMINI_KEY", GEMINI_KEY)
    tavily_key = resolve_main_attr("TAVILY_KEY", TAVILY_KEY)
    image_status = resolve_main_attr("check_image_engine", check_image_engine)()
    return render_template(
        "index.html",
        ai_connected=bool(groq_key or gemini_key),
        ai_provider="Groq" if groq_key else ("Gemini" if gemini_key else "Not configured"),
        gemini_available=bool(gemini_key),
        groq_available=bool(groq_key),
        search_connected=bool(tavily_key or gemini_key),
        media_connected=bool(image_status.get("configured", False)),
    )


@bp.route("/<module>", methods=["GET"])
def application_module(module):
    if module not in MODULE_ROUTES:
        abort(404)
    return home()
