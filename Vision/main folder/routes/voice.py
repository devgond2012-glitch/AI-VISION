from io import BytesIO
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from groq import GroqError

from ai_engine.intelligence_core import get_emotional_tone
from ai_engine.llm_service import client as groq_client
from ai_engine.sarvam_service import (
    MAX_SARVAM_TTS_CHARS,
    EdgeTTSError,
    SarvamQuotaExceededError,
    SarvamServiceError,
    detect_tts_language,
    get_sarvam_status,
    get_tts_voices_catalog,
    is_sarvam_configured,
    speaking_rate_to_pace,
    synthesize_edge_tts_speech,
    synthesize_sarvam_speech,
)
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


def _build_audio_response(audio, mimetype, download_name, provider, language=None, voice=None, fallback_reason=None):
    response = send_file(
        BytesIO(audio),
        mimetype=mimetype,
        as_attachment=False,
        download_name=download_name,
    )
    response.headers["X-TTS-Provider"] = provider
    if language:
        response.headers["X-TTS-Language"] = language
    if voice:
        response.headers["X-TTS-Voice"] = voice
    if fallback_reason:
        response.headers["X-TTS-Fallback-Reason"] = fallback_reason
    return response


def _try_edge_tts_fallback(text, language_code, speaking_rate, edge_voice=None, reason="sarvam_error"):
    audio, chosen_voice, resolved_lang = resolve_main_attr(
        "synthesize_edge_tts_speech", synthesize_edge_tts_speech
    )(
        text,
        language_code=language_code,
        voice=edge_voice or None,
        speaking_rate=speaking_rate,
    )
    return _build_audio_response(
        audio,
        mimetype="audio/mpeg",
        download_name="vision-edge-voice.mp3",
        provider="edge-tts-fallback",
        language=resolved_lang,
        voice=chosen_voice,
        fallback_reason=reason,
    )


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
    language = data.get("language", "auto")
    if not isinstance(language, str) or language not in {"auto", "en-IN", "hi-IN"}:
        return jsonify({"error": "Language must be auto, en-IN, or hi-IN."}), 400
    resolved_language = detect_tts_language(text, language)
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

    provider = str(data.get("provider", "") or "").strip().lower()
    use_sarvam = provider == "sarvam" or (
        not provider and hosted_web_enabled() and is_sarvam_configured()
    )
    use_edge = provider == "edge"
    if use_edge:
        try:
            return _try_edge_tts_fallback(
                text,
                resolved_language,
                speaking_rate,
                edge_voice=data.get("edge_voice") or None,
                reason="requested",
            )
        except EdgeTTSError as exc:
            print("Microsoft Edge TTS error:", exc)
            if hosted_web_enabled():
                return jsonify({"error": str(exc)}), 503

    if use_sarvam:
        try:
            audio = resolve_main_attr("synthesize_sarvam_speech", synthesize_sarvam_speech)(
                text,
                language_code=resolved_language,
                speaker=data.get("speaker") or None,
                model=data.get("model") or None,
                pace=speaking_rate_to_pace(speaking_rate),
            )
            return _build_audio_response(
                audio,
                mimetype="audio/wav",
                download_name="vision-sarvam-voice.wav",
                provider="sarvam",
                language=resolved_language,
                voice=data.get("speaker") or None,
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except SarvamServiceError as exc:
            fallback_reason = (
                "quota_expired"
                if isinstance(exc, SarvamQuotaExceededError) or getattr(exc, "quota_exceeded", False)
                else "sarvam_error"
            )
            print(f"Sarvam AI voice error ({fallback_reason}), trying Microsoft Edge TTS backup:", exc)
            try:
                return _try_edge_tts_fallback(
                    text,
                    resolved_language,
                    speaking_rate,
                    edge_voice=data.get("edge_voice") or None,
                    reason=fallback_reason,
                )
            except (EdgeTTSError, ValueError) as edge_exc:
                print("Microsoft Edge TTS backup error:", edge_exc)
                if hosted_web_enabled():
                    return jsonify({
                        "error": (
                            "Browser speech fallback is available. "
                            f"{edge_exc}"
                        )
                    }), 503

    if hosted_web_enabled():
        try:
            return _try_edge_tts_fallback(
                text,
                resolved_language,
                speaking_rate,
                edge_voice=data.get("edge_voice") or None,
                reason="hosted_default",
            )
        except (EdgeTTSError, ValueError) as edge_exc:
            print("Hosted Edge TTS error:", edge_exc)
            return jsonify({
                "error": (
                    "Server speech synthesis is unavailable in the hosted app. "
                    "Browser speech fallback is available. Configure SARVAM_API_KEY "
                    "or use browser speech playback instead."
                )
            }), 503

    try:
        audio = resolve_main_attr("synthesize_speech", synthesize_speech)(
            text,
            voice_id=voice_id or None,
            speaking_rate=speaking_rate,
            language=resolved_language,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except VoiceSynthesisError as exc:
        print("Vision local voice error:", exc)
        return jsonify({"error": str(exc)}), 503

    return _build_audio_response(
        audio,
        mimetype="audio/wav",
        download_name="vision-jarvis-voice.wav",
        provider="microsoft-fallback" if (use_sarvam or use_edge) else "microsoft",
        language=resolved_language,
    )


@bp.route("/voice/sarvam/status", methods=["GET"])
def sarvam_status_route():
    status = get_sarvam_status()
    return jsonify(status), 200 if status["configured"] else 503


@bp.route("/voice/sarvam/voices", methods=["GET"])
def sarvam_voices_route():
    return jsonify(get_tts_voices_catalog()), 200


@bp.route("/voice/sarvam/speak", methods=["POST"])
def sarvam_speak_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Send a JSON object containing text."}), 400
    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "The text field must be a non-empty string."}), 400
    if len(text) > MAX_SARVAM_TTS_CHARS:
        return jsonify({
            "error": f"Text must be {MAX_SARVAM_TTS_CHARS} characters or fewer."
        }), 413

    requested_language = data.get("language_code") or data.get("language") or "auto"
    resolved_language = detect_tts_language(text, requested_language)
    speaker = data.get("speaker")
    model = data.get("model")
    pace = data.get("pace")
    speaking_rate = data.get("speaking_rate", 0)
    if isinstance(speaking_rate, bool) or not isinstance(speaking_rate, int):
        return jsonify({"error": "speaking_rate must be an integer from -15 to 15."}), 400
    if pace is None:
        pace = speaking_rate_to_pace(speaking_rate)

    sample_rate = data.get("speech_sample_rate", 22050)
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int):
        return jsonify({"error": "speech_sample_rate must be an integer."}), 400

    allow_fallback = data.get("fallback", True) is not False

    try:
        audio = resolve_main_attr("synthesize_sarvam_speech", synthesize_sarvam_speech)(
            text,
            language_code=resolved_language,
            speaker=speaker or None,
            model=model or None,
            pace=pace,
            speech_sample_rate=sample_rate,
        )
        return _build_audio_response(
            audio,
            mimetype="audio/wav",
            download_name="vision-sarvam-voice.wav",
            provider="sarvam",
            language=resolved_language,
            voice=speaker or None,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except SarvamServiceError as exc:
        fallback_reason = (
            "quota_expired"
            if isinstance(exc, SarvamQuotaExceededError) or getattr(exc, "quota_exceeded", False)
            else "sarvam_error"
        )
        print(f"Sarvam AI TTS error ({fallback_reason}):", exc)
        if not allow_fallback:
            return jsonify({"error": str(exc), "quota_exceeded": fallback_reason == "quota_expired"}), 503

        try:
            return _try_edge_tts_fallback(
                text,
                resolved_language,
                speaking_rate,
                edge_voice=data.get("edge_voice") or None,
                reason=fallback_reason,
            )
        except (EdgeTTSError, ValueError) as edge_exc:
            print("Microsoft Edge TTS backup error:", edge_exc)

        if not hosted_web_enabled():
            ms_language = resolved_language if resolved_language in {"en-IN", "hi-IN"} else "en-IN"
            ms_rate = max(-15, min(15, speaking_rate))
            try:
                audio = resolve_main_attr("synthesize_speech", synthesize_speech)(
                    text,
                    voice_id=data.get("voice_id") or None,
                    speaking_rate=ms_rate,
                    language=ms_language,
                )
                return _build_audio_response(
                    audio,
                    mimetype="audio/wav",
                    download_name="vision-jarvis-voice.wav",
                    provider="microsoft-fallback",
                    language=ms_language,
                    fallback_reason=fallback_reason,
                )
            except (ValueError, VoiceSynthesisError) as ms_exc:
                print("Microsoft local TTS backup error:", ms_exc)

        return jsonify({"error": str(exc), "quota_exceeded": fallback_reason == "quota_expired"}), 503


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
