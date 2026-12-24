from io import BytesIO
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from groq import GroqError

from ai_engine.intelligence_core import get_emotional_tone
from ai_engine.llm_service import client as groq_client
from automation.offline_voice import (
    ALLOWED_AUDIO_EXTENSIONS,
    MAX_AUDIO_BYTES,
    OfflineTranscriptionError,
    transcribe_audio,
)
from automation.voice_service import (
    MAX_SPEECH_CHARACTERS,
    VoiceSynthesisError,
    get_available_voices,
    get_selected_voice,
    synthesize_speech,
)
from core.compat import resolve_main_attr
from core.security import hosted_web_enabled

bp = Blueprint("voice", __name__)


@bp.route("/voice/speak", methods=["POST"])
def voice_speak_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send a JSON object containing text."}), 400
    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "The text field must be a non-empty string."}), 400
    if len(text) > MAX_SPEECH_CHARACTERS:
        return jsonify({
            "error": f"Text must be {MAX_SPEECH_CHARACTERS} characters or fewer."
        }), 413

    voice_id = data.get("voice_id")
    if voice_id is not None and not isinstance(voice_id, str):
        return jsonify({"error": "voice_id must be a string."}), 400
    language = data.get("language", "en-IN")
    if not isinstance(language, str) or language not in {"en-IN", "hi-IN"}:
        return jsonify({"error": "Language must be en-IN or hi-IN."}), 400
    speaking_rate = data.get("speaking_rate", 0)
    if (
        isinstance(speaking_rate, bool)
        or not isinstance(speaking_rate, int)
        or not -15 <= speaking_rate <= 15
    ):
        return jsonify({
            "error": "Speaking rate must be a whole number from -15 to 15."
        }), 400
    tone_id = data.get("tone")
    if "speaking_rate" not in data and isinstance(tone_id, str) and tone_id.strip():
        tone_spec = get_emotional_tone(tone_id)
        speaking_rate = max(-15, min(15, round((tone_spec.rate_multiplier - 1.0) * 30)))

    if hosted_web_enabled():
        return jsonify({
            "error": (
                "Server speech synthesis is unavailable in the hosted app. "
                "Use browser speech playback instead."
            )
        }), 503

    try:
        audio = resolve_main_attr("synthesize_speech", synthesize_speech)(
            text,
            voice_id=voice_id or None,
            speaking_rate=speaking_rate,
            language=language,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except VoiceSynthesisError as exc:
        print("Vision local voice error:", exc)
        return jsonify({"error": str(exc)}), 503

    return send_file(
        BytesIO(audio),
        mimetype="audio/wav",
        as_attachment=False,
        download_name="vision-jarvis-voice.wav",
    )


@bp.route("/voice/options", methods=["GET"])
def voice_options_route():
    try:
        voices = resolve_main_attr("get_available_voices", get_available_voices)()
        selected_voice = resolve_main_attr("get_selected_voice", get_selected_voice)()
    except VoiceSynthesisError as exc:
        return jsonify({"error": str(exc)}), 503

    return jsonify({
        "voices": [
            {
                "id": voice.id,
                "name": voice.display_name,
                "language": voice.language,
            }
            for voice in voices
        ],
        "selected_voice_id": selected_voice.id,
    })


@bp.route("/voice/transcribe", methods=["POST"])
def offline_voice_transcribe_route():
    audio_file = request.files.get("audio")
    if audio_file is None:
        return jsonify({
            "error": "Record audio with the microphone and try again."
        }), 400

    max_audio_bytes = resolve_main_attr("MAX_AUDIO_BYTES", MAX_AUDIO_BYTES)
    audio_bytes = audio_file.stream.read(max_audio_bytes + 1)
    if not audio_bytes:
        return jsonify({"error": "The microphone recording is empty."}), 400
    if len(audio_bytes) > max_audio_bytes:
        return jsonify({"error": "Recording must be smaller than 20 MB."}), 413

    extension = Path(audio_file.filename or "").suffix.lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        return jsonify({
            "error": "Unsupported recording format. Record again using the browser microphone."
        }), 422
    language = request.form.get("language", "hi")

    if hosted_web_enabled():
        active_groq = resolve_main_attr("groq_client", groq_client)
        if active_groq is None:
            return jsonify({
                "error": "Hosted voice input needs GROQ_API_KEY in the server environment."
            }), 503
        hosted_language = str(language or "hi").lower().split("-", maxsplit=1)[0]
        if hosted_language not in {"en", "hi"}:
            hosted_language = "hi"
        try:
            transcription = active_groq.audio.transcriptions.create(
                model="whisper-large-v3-turbo",
                file=(f"vision-recording{extension}", audio_bytes),
                language=hosted_language,
            )
        except GroqError as exc:
            print(f"Hosted speech transcription failed: {type(exc).__name__}")
            return jsonify({
                "error": (
                    "Groq speech recognition is unavailable. Check the server API key, "
                    "provider limits, and try again."
                )
            }), 502

        transcript = str(getattr(transcription, "text", "") or "").strip()
        if not transcript:
            return jsonify({
                "error": "Koi awaaz samajh nahi aayi. Mic dabakar dobara boliye."
            }), 422
        return jsonify({"text": transcript, "offline": False})

    try:
        transcript = resolve_main_attr("transcribe_audio", transcribe_audio)(
            audio_bytes, extension, language
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    except OfflineTranscriptionError as exc:
        print("Vision offline transcription error:", exc)
        return jsonify({"error": str(exc)}), 503

    return jsonify({"text": transcript, "offline": True})
