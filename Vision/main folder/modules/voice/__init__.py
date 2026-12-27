"""Voice synthesis (TTS) and offline speech transcription (Whisper)."""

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

__all__ = [
    "ALLOWED_AUDIO_EXTENSIONS",
    "MAX_AUDIO_BYTES",
    "MAX_SPEECH_CHARACTERS",
    "OfflineTranscriptionError",
    "VoiceSynthesisError",
    "get_available_voices",
    "get_selected_voice",
    "synthesize_speech",
    "transcribe_audio",
]
