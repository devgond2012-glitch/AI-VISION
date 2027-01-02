from flask import Blueprint, jsonify, send_from_directory
from flask import request

from core.compat import resolve_main_attr
from core.config import OUTPUT_DIR
from media.media_service import check_image_engine, get_video_job
from media.creative_engine.job_manager import get_job as get_creative_job
from media.creative_engine.image_engine import CreativeImageEngine
from media.creative_engine.video_engine import CreativeVideoEngine
from media.creative_engine.job_manager import (
    cancel_job,
    create_job,
    get_job,
    run_job,
)

bp = Blueprint("media", __name__)


@bp.route("/api/creative/capabilities", methods=["GET"])
def creative_capabilities_route():
    return jsonify(CreativeImageEngine.get_capabilities())


@bp.route("/api/creative/image", methods=["POST"])
def creative_image_route():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    method = str(data.get("method", "procedural")).strip().lower()
    style = str(data.get("style", "")).strip() or None
    aspect_ratio = str(data.get("aspect_ratio", "")).strip() or None
    resolution = str(data.get("resolution", "")).strip() or None
    output_format = str(data.get("format", "png")).strip().lower()
    run_async = bool(data.get("async", False))
    seed = data.get("seed")
    if seed is not None:
        try:
            seed = int(seed)
        except (TypeError, ValueError):
            return jsonify({"error": "Seed must be an integer."}), 422
    if not prompt:
        return jsonify({"error": "Creative image prompt is required."}), 400
    if run_async:
        job = create_job("image", prompt)
        engine = CreativeImageEngine()

        def _worker(_prompt):
            return engine.render(
                prompt,
                method=method,
                output_format=output_format,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                style=style,
                seed=seed,
            )

        run_job(job["job_id"], "image", {"prompt": prompt}, _worker)
        return jsonify({
            "status": "queued",
            "job_id": job["job_id"],
            "status_url": f"/api/creative/job/{job['job_id']}",
        }), 202
    try:
        result = CreativeImageEngine().render(
            prompt,
            method=method,
            output_format=output_format,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            style=style,
            seed=seed,
        )
        return jsonify({"status": "completed", "image": result["image_url"], "result": result})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    except Exception as exc:
        return jsonify({"error": f"Local image rendering failed: {exc}"}), 500


@bp.route("/api/creative/video", methods=["POST"])
def creative_video_route():
    data = request.get_json(silent=True) or {}
    prompt = str(data.get("prompt", "")).strip()
    duration = data.get("duration", 12)
    fps = data.get("fps", 24)
    aspect_ratio = str(data.get("aspect_ratio", "16:9")).strip()
    resolution = str(data.get("resolution", "720")).strip()
    if not prompt:
        return jsonify({"error": "Creative video prompt is required."}), 400
    if isinstance(duration, bool):
        return jsonify({"error": "Duration must be a number."}), 422
    try:
        duration = float(duration)
        fps = int(fps)
    except (TypeError, ValueError):
        return jsonify({"error": "Duration and FPS must be numbers."}), 422
    job = create_job("video", prompt)
    engine = CreativeVideoEngine()

    def _worker(_prompt):
        return engine.render(
            prompt,
            duration=duration,
            fps=fps,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
        )

    run_job(job["job_id"], "video", {"prompt": prompt}, _worker)
    return jsonify({
        "status": "queued",
        "job_id": job["job_id"],
        "status_url": f"/api/creative/job/{job['job_id']}",
    }), 202


@bp.route("/api/creative/job/<job_id>", methods=["GET", "DELETE"])
def creative_job_route(job_id):
    if request.method == "DELETE":
        return jsonify(cancel_job(job_id))
    return jsonify(get_job(job_id))


@bp.route("/video_status/<job_id>")
def video_status(job_id):
    creative = get_creative_job(job_id)
    if creative.get("status") != "not_found":
        if creative.get("status") == "completed" and creative.get("result"):
            creative["video_url"] = creative["result"].get("video_url")
        return jsonify(creative)
    return jsonify(get_video_job(job_id))


@bp.route("/generated/<path:filename>")
def generated_file(filename):
    output_dir = resolve_main_attr("OUTPUT_DIR", OUTPUT_DIR)
    return send_from_directory(output_dir, filename, as_attachment=False)


@bp.route("/image/status", methods=["GET"])
def image_status():
    status = resolve_main_attr("check_image_engine", check_image_engine)()
    configured = status.get("configured", status.get("available", False))
    return jsonify(status), 200 if configured else 503
