from flask import Blueprint, Response, jsonify, request

from ai_engine.chat_orchestrator import chat_response, process_chat_message
from ai_engine.llm_service import ask_groq
from ai_engine.task_engine import get_task_state
from automation import computer_control
from automation.gesture_cursor import gesture_controller
from automation.attachment_tool import (
    AttachmentError,
    MAX_UPLOAD_BYTES,
    process_attachment,
)
from automation.live_control import handle_live_command
from core.compat import resolve_main_attr
from core.config import GEMINI_KEY
from core.security import hosted_web_enabled
from routes import SUPPORTED_MODEL_PROVIDERS

bp = Blueprint("live", __name__)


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
    model_provider = data.get("model", "groq")
    if (
        not isinstance(model_provider, str)
        or model_provider not in SUPPORTED_MODEL_PROVIDERS
    ):
        return jsonify({"error": "Unsupported AI provider. Choose groq or gemini."}), 422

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
        return jsonify({"reply": reply})

    if is_multipart:
        auto_search = data.get("auto_search", "true").casefold() != "false"
        memory_enabled = data.get("memory_enabled", "true").casefold() != "false"
    else:
        auto_search = data.get("auto_search") is not False
        memory_enabled = data.get("memory_enabled") is not False
    return chat_response(
        resolve_main_attr("process_chat_message", process_chat_message)(
            text,
            session_id,
            voice_mode=True,
            auto_search=auto_search,
            memory_enabled=memory_enabled,
            model_provider=model_provider,
        )
    )


@bp.route("/live/stop", methods=["POST"])
def live_stop_route():
    computer_control.request_stop()
    return jsonify({"stopped": True, "reply": "Live computer actions stopped."})


@bp.route("/live/status", methods=["GET"])
def live_status_route():
    session_id = str(request.args.get("session_id", "default")).strip() or "default"
    return jsonify(get_task_state(session_id))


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
