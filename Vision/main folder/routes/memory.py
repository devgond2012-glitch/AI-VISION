from flask import Blueprint, jsonify, request

from core.memory_store import (
    MEMORY_SCOPES,
    add_manual_memory,
    clear_user_memory,
    delete_manual_memory,
    get_learned_knowledge,
    get_manual_memories,
    get_user_profile,
    update_manual_memory,
)

bp = Blueprint("memory", __name__)


@bp.route("/api/memory", methods=["GET", "POST", "PATCH", "DELETE"])
def memory_api():
    session_id = str(request.args.get("session_id", "default")).strip() or "default"
    data = request.get_json(silent=True) or {}
    if request.method == "DELETE":
        memory_id = str(data.get("id", "")).strip()
        if memory_id:
            if not delete_manual_memory(session_id, memory_id):
                return jsonify({"error": "Memory not found."}), 404
            return jsonify({"success": True})
        clear_user_memory(session_id)
        return jsonify({"success": True})
    if request.method == "POST":
        try:
            entry = add_manual_memory(
                session_id,
                data.get("title", ""),
                data.get("content", ""),
                scope=data.get("scope", "USER_LONG_TERM"),
                active=data.get("active", True),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422
        return jsonify({"memory": entry}), 201
    if request.method == "PATCH":
        memory_id = str(data.get("id", "")).strip()
        try:
            entry = update_manual_memory(
                session_id,
                memory_id,
                title=data.get("title"),
                content=data.get("content"),
                scope=data.get("scope"),
                active=data.get("active"),
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422
        if not entry:
            return jsonify({"error": "Memory not found."}), 404
        return jsonify({"memory": entry})
    scope_filter = request.args.get("scope")
    query_filter = request.args.get("q")
    active_only = str(request.args.get("active_only", "")).strip().lower() == "true"
    try:
        memories = get_manual_memories(
            session_id,
            scope=scope_filter,
            query=query_filter,
            active_only=active_only,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    return jsonify({
        "profile": get_user_profile(session_id),
        "notes": get_learned_knowledge(session_id, limit=100),
        "memories": memories,
        "scopes": list(MEMORY_SCOPES),
    })
