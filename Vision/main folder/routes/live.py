from flask import Blueprint, Response, jsonify, request
import threading
import time
from collections import OrderedDict

from ai_engine.chat_orchestrator import chat_response, process_chat_message
from ai_engine.llm_service import ask_groq
from ai_engine.task_engine import cancel_pending_screen_command, get_task_state
from ai_engine.task_engine import try_execute_screen_workflow
from automation import computer_control
from automation.gesture_cursor import gesture_controller
from automation.attachment_tool import (
    AttachmentError,
    MAX_UPLOAD_BYTES,
    process_attachment,
)
from automation.live_control import handle_live_command
from automation.screen_vision import (
    capture_screen_context,
    get_screen_status,
    set_screen_observation,
)
from core.compat import resolve_main_attr
from core.config import GEMINI_KEY
from core.security import hosted_web_enabled
from routes import SUPPORTED_MODEL_PROVIDERS

bp = Blueprint("live", __name__)
_live_response_lock = threading.Lock()
_live_response_cache: OrderedDict[tuple[str, str], tuple[dict, float]] = OrderedDict()


def _get_live_cached_response(session_id: str, request_id: str):
    key = (session_id, request_id)
    now = time.monotonic()
    with _live_response_lock:
        cached = _live_response_cache.get(key)
        if cached is None:
            return None
        payload, expires_at = cached
        if expires_at < now:
            _live_response_cache.pop(key, None)
            return None
        return payload


def _cache_live_response(session_id: str, request_id: str, payload: dict) -> dict:
    with _live_response_lock:
        _live_response_cache[(session_id, request_id)] = (
            payload,
            time.monotonic() + 60.0,
        )
        while len(_live_response_cache) > 256:
            _live_response_cache.popitem(last=False)
    return payload


@bp.route("/live/command", methods=["POST"])
def live_command_route():
    is_multipart = request.mimetype == "multipart/form-data"
    data = request.form if is_multipart else request.get_json(silent=True)
    if data is None:
        data = {}
    if not is_multipart and not isinstance(data, dict):
        return jsonify({"error": "Send a JSON object or multipart Live request."}), 400
    text = data.get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "Speak or enter a Live command first."}), 400
    text = text.strip()
    if len(text) > 5_000:
        return jsonify({"error": "Live commands must be 5,000 characters or fewer."}), 413
    session_id = data.get("session_id", "default")
    if not isinstance(session_id, str) or len(session_id) > 128:
        return jsonify({
            "error": "session_id must be a string of 128 characters or fewer."
        }), 400
    session_id = session_id.strip() or "default"
    request_id = data.get("request_id")
    if request_id is not None:
        if not isinstance(request_id, str) or not request_id.strip():
            return jsonify({"error": "request_id must be a non-empty string."}), 400
        request_id = request_id.strip()
        if len(request_id) > 128:
            return jsonify({"error": "request_id must be 128 characters or fewer."}), 400
        cached = _get_live_cached_response(session_id, request_id)
        if cached is not None:
            return jsonify(cached)
    model_provider = data.get("model", "groq")
    if (
        not isinstance(model_provider, str)
        or model_provider not in SUPPORTED_MODEL_PROVIDERS
    ):
        return jsonify({"error": "Unsupported AI provider. Choose groq or gemini."}), 422

    screen_control_requested = data.get("screen_control", False)
    if not isinstance(screen_control_requested, bool):
        return jsonify({"error": "screen_control must be a boolean."}), 400
    if screen_control_requested:
        if hosted_web_enabled():
            return jsonify({"error": "Screen control is available only in the desktop app."}), 503
        if not get_screen_status()["active"]:
            return jsonify({"error": "Start Screen Observation before screen control."}), 403
        payload = try_execute_screen_workflow(text, session_id=session_id)
        if request_id:
            payload = _cache_live_response(session_id, request_id, payload)
        return jsonify(payload)

    max_upload_bytes = resolve_main_attr("MAX_UPLOAD_BYTES", MAX_UPLOAD_BYTES)
    gemini_key = resolve_main_attr("GEMINI_KEY", GEMINI_KEY)
    image_attachments = []
    if is_multipart:
        if set(request.files.keys()) - {"screen"}:
            return jsonify({"error": "Only a shared screen image is accepted here."}), 422
        screen_uploads = [
            upload for upload in request.files.getlist("screen") if upload.filename
        ]
        if len(screen_uploads) > 1:
            return jsonify({"error": "Send one screen frame per Live request."}), 413
        if screen_uploads:
            upload = screen_uploads[0]
            raw_image = upload.stream.read(max_upload_bytes + 1)
            if not raw_image:
                return jsonify({"error": "The shared screen frame is empty."}), 400
            if len(raw_image) > max_upload_bytes:
                return jsonify({"error": "Screen frames must be 10 MB or smaller."}), 413
            try:
                attachment = resolve_main_attr(
                    "process_attachment", process_attachment
                )(upload.filename, raw_image)
            except AttachmentError as exc:
                return jsonify({"error": f"Screen frame: {exc}"}), 422
            if attachment.kind != "image":
                return jsonify({
                    "error": "The Live frame must be a PNG, JPEG, or WebP image."
                }), 422
            if not gemini_key:
                return jsonify({
                    "error": "Screen understanding requires GEMINI_API_KEY on this server."
                }), 503
            image_attachments.append(attachment.image_data_url)

    result = (
        None
        if hosted_web_enabled()
        else resolve_main_attr("handle_live_command", handle_live_command)(
            text, session_id
        )
    )
    if result is not None:
        if request_id:
            result = _cache_live_response(session_id, request_id, result)
        return jsonify(result)

    if image_attachments:
        reply = resolve_main_attr("ask_groq", ask_groq)(
            text,
            session_id,
            voice_mode=True,
            auto_search=False,
            memory_enabled=False,
            model_provider="gemini",
            image_attachments=image_attachments,
            include_history=False,
        )
        payload = {"reply": reply}
        if request_id:
            payload = _cache_live_response(session_id, request_id, payload)
        return jsonify(payload)

    if is_multipart:
        auto_search = data.get("auto_search", "true").casefold() != "false"
        memory_enabled = data.get("memory_enabled", "true").casefold() != "false"
    else:
        auto_search = data.get("auto_search") is not False
        memory_enabled = data.get("memory_enabled") is not False
    payload = resolve_main_attr("process_chat_message", process_chat_message)(
        text,
        session_id,
        voice_mode=True,
        auto_search=auto_search,
        memory_enabled=memory_enabled,
        model_provider=model_provider,
    )
    if request_id:
        payload = _cache_live_response(session_id, request_id, payload)
    return chat_response(payload)


@bp.route("/live/stop", methods=["POST"])
def live_stop_route():
    computer_control.request_stop()
    cancel_pending_screen_command()
    return jsonify({"stopped": True, "reply": "Live computer actions stopped."})


@bp.route("/live/status", methods=["GET"])
def live_status_route():
    session_id = str(request.args.get("session_id", "default")).strip() or "default"
    return jsonify(get_task_state(session_id))


@bp.route("/live/screen/status", methods=["GET"])
def live_screen_status_route():
    return jsonify(get_screen_status())


@bp.route("/live/screen/start", methods=["POST"])
def live_screen_start_route():
    if hosted_web_enabled():
        return jsonify({"error": "Desktop screen observation requires the desktop app."}), 503
    data = request.get_json(silent=True) or {}
    if data.get("consent") is not True:
        return jsonify({"error": "Explicit screen observation consent is required."}), 400
    try:
        return jsonify(set_screen_observation(True))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@bp.route("/live/screen/stop", methods=["POST"])
def live_screen_stop_route():
    return jsonify(set_screen_observation(False))


@bp.route("/live/screen/capture", methods=["POST"])
def live_screen_capture_route():
    if hosted_web_enabled():
        return jsonify({"error": "Screen capture is unavailable in hosted mode."}), 503
    try:
        return jsonify(capture_screen_context(force=True))
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503


@bp.route("/live/gesture/start", methods=["POST"])
def gesture_start_route():
    if hosted_web_enabled():
        return jsonify({"error": "Webcam gesture control requires the desktop app."}), 503
    data = request.get_json(silent=True) or {}
    status = gesture_controller.start(
        sensitivity=data.get("sensitivity"),
        smoothing=data.get("smoothing"),
        gestures_enabled=data.get("gestures_enabled"),
    )
    return jsonify(status), 200 if status.get("active") else 422


@bp.route("/live/gesture/stop", methods=["POST"])
def gesture_stop_route():
    return jsonify(gesture_controller.stop())


@bp.route("/live/gesture/calibrate", methods=["POST"])
def gesture_calibrate_route():
    return jsonify(gesture_controller.calibrate())


@bp.route("/live/gesture/settings", methods=["POST"])
def gesture_settings_route():
    data = request.get_json(silent=True) or {}
    return jsonify(gesture_controller.update_settings(
        sensitivity=data.get("sensitivity"),
        smoothing=data.get("smoothing"),
        gestures_enabled=data.get("gestures_enabled"),
    ))


@bp.route("/live/gesture/mapping", methods=["GET", "POST"])
def gesture_mapping_route():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        try:
            updated = gesture_controller.update_mapping(data)
            return jsonify({"mapping": updated})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 422
    return jsonify({"mapping": gesture_controller.get_mapping()})


@bp.route("/live/gesture/status", methods=["GET"])
def gesture_status_route():
    return jsonify(gesture_controller.get_status())


@bp.route("/live/gesture/feed", methods=["GET"])
def gesture_feed_route():
    if hosted_web_enabled():
        return jsonify({"error": "Webcam feed is unavailable in hosted mode."}), 503

    def _frames():
        import time
        gesture_controller.register_feed_client(1)
        try:
            while gesture_controller.get_status().get("active"):
                frame = gesture_controller.get_latest_frame()
                if frame:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
                    )
                time.sleep(0.035)
        finally:
            gesture_controller.register_feed_client(-1)

    return Response(_frames(), mimetype="multipart/x-mixed-replace; boundary=frame")
