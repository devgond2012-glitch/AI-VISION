import io
import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_file
from PIL import Image, UnidentifiedImageError

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_FOLDER = PROJECT_ROOT / "main folder"
if str(MAIN_FOLDER) not in sys.path:
    sys.path.insert(0, str(MAIN_FOLDER))

from core.config import HF_IMAGE_MODEL, HF_TOKEN
from media.image_provider import ImageGenerationError, check_image_engine, generate_image

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
MAX_PROMPT_LENGTH = 2000


@app.get("/")
def home():
    return jsonify({
        "name": "Vision Image API",
        "health": "/health",
        "generate": {
            "path": "/generate",
            "method": "POST",
            "body": {"prompt": "describe the image"},
            "response": "image/png",
        },
    })


@app.get("/health")
def health():
    status = check_image_engine()
    return jsonify(status), 200 if status["configured"] else 503


@app.post("/generate")
def generate():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Send a JSON object containing a prompt."}), 400

    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        return jsonify({"error": "The prompt field must be a non-empty string."}), 400
    prompt = prompt.strip()
    if len(prompt) > MAX_PROMPT_LENGTH:
        return jsonify({"error": f"Prompt must be {MAX_PROMPT_LENGTH} characters or fewer."}), 400

    try:
        image_data = generate_image(prompt)
    except ImageGenerationError as exc:
        return jsonify({"error": str(exc)}), exc.status_code

    try:
        with Image.open(io.BytesIO(image_data)) as image:
            image.load()
            output = io.BytesIO()
            image.convert("RGB").save(output, format="PNG")
            output.seek(0)
    except (UnidentifiedImageError, OSError, ValueError):
        return jsonify({"error": "Image provider returned invalid image data."}), 502

    return send_file(
        output,
        mimetype="image/png",
        as_attachment=False,
        download_name="vision-image.png",
    )


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify({"error": "Request body is too large."}), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=False)

