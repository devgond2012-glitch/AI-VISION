from flask import Blueprint, jsonify, send_from_directory

from core.compat import resolve_main_attr
from core.config import OUTPUT_DIR
from media.media_service import check_image_engine, get_video_job

bp = Blueprint("media", __name__)


@bp.route("/video_status/<job_id>")
def video_status(job_id):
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
