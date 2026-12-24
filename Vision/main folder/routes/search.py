from flask import Blueprint, jsonify, request

from ai_engine.web_search import search_web
from core.compat import resolve_main_attr
from core.config import GEMINI_KEY, TAVILY_KEY

bp = Blueprint("search", __name__)


@bp.route("/api/search", methods=["POST"])
def web_search_api():
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "")).strip()
    if not query:
        return jsonify({"error": "Enter a search query."}), 400
    if len(query) > 500:
        return jsonify({"error": "Search queries must be 500 characters or fewer."}), 413
    tavily_key = resolve_main_attr("TAVILY_KEY", TAVILY_KEY)
    gemini_key = resolve_main_attr("GEMINI_KEY", GEMINI_KEY)
    if not (tavily_key or gemini_key):
        return jsonify({
            "error": (
                "Web search is not configured. Add TAVILY_API_KEY or "
                "GEMINI_API_KEY to enable it."
            )
        }), 503
    context, sources = resolve_main_attr("search_web", search_web)(query)
    if not sources:
        return jsonify({
            "error": "No web results were returned. Check the network and search service, then retry."
        }), 502
    return jsonify({"query": query, "sources": sources, "context": context})
