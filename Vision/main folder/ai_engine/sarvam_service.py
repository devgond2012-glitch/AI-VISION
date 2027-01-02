"""Sarvam AI Bulbul TTS (Hindi + English) with Microsoft Edge TTS backup."""

import asyncio
import base64
import binascii
import re
from typing import Optional, Tuple

import requests

from core.config import (
    SARVAM_BASE_URL,
    SARVAM_KEY,
    SARVAM_TTS_MODEL,
    SARVAM_TTS_SPEAKER,
)

try:
    import edge_tts
except ImportError:
    edge_tts = None

MAX_SARVAM_TTS_CHARS = 2500
ALLOWED_SARVAM_LANGUAGES = frozenset({
    "hi-IN",
    "en-IN",
    "bn-IN",
    "gu-IN",
    "kn-IN",
    "ml-IN",
    "mr-IN",
    "od-IN",
    "pa-IN",
    "ta-IN",
    "te-IN",
})
ALLOWED_SAMPLE_RATES = frozenset({8000, 16000, 22050, 24000, 32000, 44100, 48000})

SARVAM_DEFAULT_SPEAKERS = {
    "hi-IN": SARVAM_TTS_SPEAKER or "shubh",
    "en-IN": SARVAM_TTS_SPEAKER or "shubh",
}

EDGE_TTS_VOICES = {
    "hi-IN": {
        "default": "hi-IN-MadhurNeural",
        "male": "hi-IN-MadhurNeural",
        "female": "hi-IN-SwaraNeural",
    },
    "en-IN": {
        "default": "en-IN-PrabhatNeural",
        "male": "en-IN-PrabhatNeural",
        "female": "en-IN-NeerjaNeural",
    },
}

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_HINGLISH_RE = re.compile(
    r"\b(hai|hain|nahi|karo|kya|aur|mein|aap|hum|kaise|namaste|batao|mera|tum|mujhe|tumhe|chahiye|raha|rahi|hua|hui|tha|the|ho)\b",
    re.IGNORECASE,
)
_QUOTA_ERROR_RE = re.compile(
    r"quota|credit|insufficient|exhausted|rate[\s_-]*limit|too many requests|billing|subscription|expired",
    re.IGNORECASE,
)


class SarvamServiceError(RuntimeError):
    """Raised when a Sarvam AI API request fails or is misconfigured."""

    def __init__(self, message: str, *, status_code: Optional[int] = None, quota_exceeded: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.quota_exceeded = quota_exceeded


class SarvamQuotaExceededError(SarvamServiceError):
    """Raised when the Sarvam AI API quota/credits are exhausted or rate-limited."""

    def __init__(self, message: str, *, status_code: Optional[int] = None):
        super().__init__(message, status_code=status_code, quota_exceeded=True)


class EdgeTTSError(RuntimeError):
    """Raised when Microsoft Edge TTS fallback synthesis fails."""


def is_sarvam_configured() -> bool:
    return bool(SARVAM_KEY)


def is_edge_tts_available() -> bool:
    return edge_tts is not None


def detect_tts_language(text: str, requested_language: Optional[str] = None) -> str:
    """Resolve hi-IN vs en-IN automatically when requested_language is omitted or 'auto'."""
    req = str(requested_language or "").strip()
    if req and req.lower() != "auto":
        return req
    content = str(text or "")
    if _DEVANAGARI_RE.search(content):
        return "hi-IN"
    if _HINGLISH_RE.search(content):
        return "hi-IN"
    return "en-IN"


def select_edge_tts_voice(
    text: str,
    language_code: Optional[str] = None,
    voice: Optional[str] = None,
) -> Tuple[str, str]:
    """Return (edge_voice_name, resolved_language_code) for Hindi or English."""
    lang = detect_tts_language(text, language_code)
    normalized_lang = "hi-IN" if lang.lower().startswith("hi") else "en-IN"
    if voice and str(voice).strip():
        return str(voice).strip(), normalized_lang
    return EDGE_TTS_VOICES[normalized_lang]["default"], normalized_lang


def get_tts_voices_catalog() -> dict:
    """Return configured Sarvam Bulbul and Microsoft Edge TTS Hindi/English voices."""
    return {
        "sarvam": {
            "model": SARVAM_TTS_MODEL,
            "configured": is_sarvam_configured(),
            "languages": {
                "hi-IN": {
                    "label": "Hindi (India)",
                    "default_speaker": SARVAM_DEFAULT_SPEAKERS["hi-IN"],
                },
                "en-IN": {
                    "label": "English (India)",
                    "default_speaker": SARVAM_DEFAULT_SPEAKERS["en-IN"],
                },
            },
        },
        "edge_tts_backup": {
            "available": is_edge_tts_available(),
            "languages": {
                "hi-IN": {
                    "label": "Hindi (India) - Neural Backup",
                    "voices": [
                        EDGE_TTS_VOICES["hi-IN"]["male"],
                        EDGE_TTS_VOICES["hi-IN"]["female"],
                    ],
                    "default_voice": EDGE_TTS_VOICES["hi-IN"]["default"],
                },
                "en-IN": {
                    "label": "English (India) - Neural Backup",
                    "voices": [
                        EDGE_TTS_VOICES["en-IN"]["male"],
                        EDGE_TTS_VOICES["en-IN"]["female"],
                    ],
                    "default_voice": EDGE_TTS_VOICES["en-IN"]["default"],
                },
            },
        },
    }


def get_sarvam_status() -> dict:
    return {
        "configured": is_sarvam_configured(),
        "base_url": SARVAM_BASE_URL,
        "tts_model": SARVAM_TTS_MODEL,
        "default_speaker": SARVAM_TTS_SPEAKER,
        "supported_languages": sorted(ALLOWED_SARVAM_LANGUAGES),
        "primary_languages": ["hi-IN", "en-IN"],
        "max_tts_chars": MAX_SARVAM_TTS_CHARS,
        "edge_tts_backup_available": is_edge_tts_available(),
        "edge_tts_voices": EDGE_TTS_VOICES,
    }


def speaking_rate_to_pace(speaking_rate: int) -> float:
    """Map Vision's -15..15 speaking rate integer to Sarvam pace (0.5..2.0)."""
    clamped = max(-15, min(15, int(speaking_rate)))
    return round(1.0 + (clamped / 30.0), 2)


def speaking_rate_to_edge_rate(speaking_rate: int) -> str:
    """Map Vision's -15..15 speaking rate integer to Edge TTS percentage string."""
    clamped = max(-15, min(15, int(speaking_rate)))
    percent = clamped * 2
    return f"{percent:+d}%"


def synthesize_sarvam_speech(
    text: str,
    *,
    language_code: Optional[str] = None,
    speaker: Optional[str] = None,
    model: Optional[str] = None,
    pace: float = 1.0,
    speech_sample_rate: int = 22050,
    timeout: int = 30,
) -> bytes:
    """Call Sarvam AI Bulbul TTS and return decoded WAV audio bytes."""
    if not SARVAM_KEY:
        raise SarvamServiceError(
            "Sarvam AI is not configured. Set SARVAM_API_KEY in .env.local."
        )

    cleaned_text = str(text or "").strip()
    if not cleaned_text:
        raise ValueError("The text field must be a non-empty string.")
    if len(cleaned_text) > MAX_SARVAM_TTS_CHARS:
        raise ValueError(
            f"Sarvam AI TTS text must be {MAX_SARVAM_TTS_CHARS} characters or fewer."
        )

    lang = detect_tts_language(cleaned_text, language_code)
    if lang not in ALLOWED_SARVAM_LANGUAGES:
        raise ValueError(
            "Unsupported language_code. Use one of: "
            + ", ".join(sorted(ALLOWED_SARVAM_LANGUAGES))
        )

    try:
        pace_value = float(pace)
    except (TypeError, ValueError) as exc:
        raise ValueError("pace must be a number between 0.5 and 2.0.") from exc
    if not 0.5 <= pace_value <= 2.0:
        raise ValueError("pace must be between 0.5 and 2.0.")

    if speech_sample_rate not in ALLOWED_SAMPLE_RATES:
        raise ValueError(
            "speech_sample_rate must be one of: "
            + ", ".join(str(rate) for rate in sorted(ALLOWED_SAMPLE_RATES))
        )

    chosen_speaker = str(
        speaker or SARVAM_DEFAULT_SPEAKERS.get(lang, SARVAM_TTS_SPEAKER)
    ).strip()

    payload = {
        "text": cleaned_text,
        "language_code": lang,
        "model": str(model or SARVAM_TTS_MODEL).strip(),
        "speaker": chosen_speaker,
        "pace": pace_value,
        "speech_sample_rate": int(speech_sample_rate),
        "output_audio_codec": "wav",
    }
    headers = {
        "api-subscription-key": SARVAM_KEY,
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(
            f"{SARVAM_BASE_URL}/text-to-speech",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise SarvamServiceError(f"Could not reach Sarvam AI API: {exc}") from exc

    if response.status_code != 200:
        detail = response.text.strip()[:240]
        is_quota = response.status_code in {402, 429} or bool(
            _QUOTA_ERROR_RE.search(detail)
        )
        message = (
            f"Sarvam AI TTS failed ({response.status_code}): "
            f"{detail or 'Unknown error'}"
        )
        if is_quota:
            raise SarvamQuotaExceededError(message, status_code=response.status_code)
        raise SarvamServiceError(message, status_code=response.status_code)

    try:
        body = response.json()
    except ValueError as exc:
        raise SarvamServiceError("Sarvam AI returned invalid JSON.") from exc

    audios = body.get("audios")
    if not isinstance(audios, list) or not audios or not isinstance(audios[0], str):
        raise SarvamServiceError("Sarvam AI response did not include audio data.")

    try:
        audio_bytes = base64.b64decode(audios[0], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SarvamServiceError("Sarvam AI returned invalid base64 audio.") from exc

    if not audio_bytes:
        raise SarvamServiceError("Sarvam AI returned empty audio bytes.")
    return audio_bytes


async def _stream_edge_tts(text: str, voice: str, rate: str) -> bytes:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.extend(chunk["data"])
    return bytes(chunks)


def synthesize_edge_tts_speech(
    text: str,
    *,
    language_code: Optional[str] = None,
    voice: Optional[str] = None,
    speaking_rate: int = 0,
) -> Tuple[bytes, str, str]:
    """Synthesize Hindi or English speech via Microsoft Edge TTS and return (mp3_bytes, voice, lang)."""
    if edge_tts is None:
        raise EdgeTTSError("Microsoft Edge TTS (edge-tts) is not installed.")

    cleaned_text = str(text or "").strip()
    if not cleaned_text:
        raise ValueError("The text field must be a non-empty string.")

    chosen_voice, resolved_lang = select_edge_tts_voice(
        cleaned_text, language_code=language_code, voice=voice
    )
    edge_rate = speaking_rate_to_edge_rate(speaking_rate)

    try:
        audio_bytes = asyncio.run(_stream_edge_tts(cleaned_text, chosen_voice, edge_rate))
    except Exception as exc:
        raise EdgeTTSError(f"Microsoft Edge TTS failed: {exc}") from exc

    if not audio_bytes:
        raise EdgeTTSError("Microsoft Edge TTS returned empty audio.")
    return audio_bytes, chosen_voice, resolved_lang
