from dataclasses import asdict

from flask import Blueprint, jsonify, request

from ai_engine.brain import get_session_state, list_response_modes
from ai_engine.intelligence_core import (
    AgentRegistry,
    EMOTIONAL_TONES,
    IntelligenceRouter,
    TASK_EXECUTION_MODES,
)
from ai_engine.visual_planner import list_3d_scenes
from ai_engine.long_context import (
    build_context_plan,
    get_last_context_plan,
    get_session_chunks,
)
from ai_engine.provider_router import get_provider_health_summary
from automation.benchmark_runner import run_local_core_suite
from automation.tool_sandbox import (
    analyze_code_snippet,
    evaluate_math,
    validate_json,
)
from core.memory_store import (
    get_history,
    get_manual_memories,
    get_user_profile,
)

bp = Blueprint("intelligence", __name__)


@bp.route("/api/agents", methods=["GET"])
def list_agents_api():
    return jsonify({
        "agents": AgentRegistry.serialize_all(),
        "task_modes": [asdict(mode) for mode in TASK_EXECUTION_MODES.values()],
        "tones": [asdict(tone) for tone in EMOTIONAL_TONES.values()],
    })


@bp.route("/api/context/inspect", methods=["GET"])
def inspect_context_api():
    session_id = str(request.args.get("session_id", "default")).strip() or "default"
    agent_id = str(request.args.get("agent_id", "auto")).strip() or "auto"
    task_mode = str(request.args.get("task_mode", "STANDARD")).strip() or "STANDARD"
    tone = str(request.args.get("tone", "PROFESSIONAL")).strip() or "PROFESSIONAL"

    agent = AgentRegistry.find_by_id(agent_id)
    plan = get_last_context_plan(session_id)
    if plan is None:
        fresh_plan = build_context_plan(
            prompt="",
            full_history=get_history(session_id),
            indexed_chunks=get_session_chunks(session_id),
            budget_tokens=agent.context_budget_tokens,
        )
        plan = fresh_plan.to_dict()

    active_memories = [
        item for item in get_manual_memories(session_id)
        if item.get("active", True)
    ]
    return jsonify({
        "session_id": session_id,
        "agent": asdict(agent),
        "task_mode": task_mode.upper(),
        "tone": tone.upper(),
        "context_plan": plan,
        "active_memories_count": len(active_memories),
        "active_memories": [
            {
                "id": item.get("id", ""),
                "title": item.get("title", "Saved memory"),
                "scope": item.get("scope", "USER_LONG_TERM"),
            }
            for item in active_memories[:8]
        ],
        "profile_keys": list(get_user_profile(session_id).keys()),
        "brain_state": {
            "current_topic": get_session_state(session_id).current_topic,
            "knowledge_level": get_session_state(session_id).knowledge_level,
            "preferred_language": get_session_state(session_id).preferred_language,
            "last_mode": get_session_state(session_id).last_mode,
            "depth_level": get_session_state(session_id).depth_level,
        },
    })


@bp.route("/api/brain/modes", methods=["GET"])
def brain_modes_api():
    return jsonify({"modes": list_response_modes()})


@bp.route("/api/brain/scenes", methods=["GET"])
def brain_scenes_api():
    return jsonify({"scenes": list_3d_scenes()})


@bp.route("/api/sandbox/math", methods=["POST"])
def sandbox_math_api():
    data = request.get_json(silent=True) or {}
    res = evaluate_math(data.get("expression", ""))
    return jsonify(res.to_dict()), 200 if res.success else 422


@bp.route("/api/sandbox/json", methods=["POST"])
def sandbox_json_api():
    data = request.get_json(silent=True) or {}
    res = validate_json(data.get("json", ""))
    return jsonify(res.to_dict()), 200 if res.success else 422


@bp.route("/api/sandbox/code", methods=["POST"])
def sandbox_code_api():
    data = request.get_json(silent=True) or {}
    res = analyze_code_snippet(data.get("source", ""))
    return jsonify(res.to_dict()), 200 if res.success else 422


@bp.route("/api/diagnostics/benchmark", methods=["POST", "GET"])
def benchmark_api():
    report = run_local_core_suite()
    return jsonify(report)


@bp.route("/api/providers/health", methods=["GET"])
def provider_health_api():
    return jsonify({"providers": get_provider_health_summary()})
