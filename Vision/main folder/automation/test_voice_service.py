import io
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

import automation.voice_service as voice_service
from automation.voice_service import (
    SPEAKING_RATE,
    VOICE_LANGUAGE,
    VOICE_NAME,
    VoiceSynthesisError,
    sanitize_text_for_speech,
    synthesize_speech,
)


def create_wav_audio():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio_file:
        audio_file.setnchannels(1)
        audio_file.setsampwidth(2)
        audio_file.setframerate(24_000)
        audio_file.writeframes(b"\0\0" * 24)
    return buffer.getvalue()


class FakeAsyncResult:
    def __init__(self, result=None):
        self.result = result

    def get(self):
        return self.result


class FakeSpeechStream:
    def __init__(self, audio_bytes):
        self.audio_bytes = audio_bytes
        self.size = len(audio_bytes)

    def get_input_stream_at(self, _position):
        return self

    def close(self):
        return None


class FakeDataReader:
    def __init__(self, stream):
        self.stream = stream

    def load_async(self, _size):
        return FakeAsyncResult()

    def read_buffer(self, _size):
        return bytearray(self.stream.audio_bytes)

    def close(self):
        return None


class FakeSpeechSynthesizer:
    all_voices = []
    default_voice = None
    audio_bytes = b""
    instance = None

    def __init__(self):
        self.voice = None
        self.ssml = ""
        type(self).instance = self

    def synthesize_ssml_to_stream_async(self, ssml):
        self.ssml = ssml
        return FakeAsyncResult(FakeSpeechStream(type(self).audio_bytes))


class VoiceSynthesisTests(unittest.TestCase):
    def setUp(self):
        default_voice = SimpleNamespace(
            id="ravi-id",
            display_name=VOICE_NAME,
            language=VOICE_LANGUAGE,
        )
        alternate_voice = SimpleNamespace(
            id="alternate-id",
            display_name="Alternate Voice",
            language="en-US",
        )
        hindi_voice = SimpleNamespace(
            id="kalpana-id",
            display_name="Microsoft Kalpana",
            language="hi-IN",
        )
        FakeSpeechSynthesizer.all_voices = [
            default_voice,
            alternate_voice,
            hindi_voice,
        ]
        FakeSpeechSynthesizer.default_voice = default_voice
        FakeSpeechSynthesizer.audio_bytes = create_wav_audio()
        FakeSpeechSynthesizer.instance = None
        self.synthesizer_patch = patch.object(
            voice_service, "SpeechSynthesizer", FakeSpeechSynthesizer
        )
        self.reader_patch = patch.object(voice_service, "DataReader", FakeDataReader)
        self.synthesizer_patch.start()
        self.reader_patch.start()
        self.addCleanup(self.synthesizer_patch.stop)
        self.addCleanup(self.reader_patch.stop)

    def test_synthesizes_valid_wav_with_selected_voice_and_ssml_rate(self):
        audio = synthesize_speech(
            "  Hello & welcome.  ",
            voice_id="alternate-id",
            speaking_rate=5,
        )

        self.assertEqual(audio, create_wav_audio())
        self.assertEqual(FakeSpeechSynthesizer.instance.voice.id, "alternate-id")
        self.assertIn('<prosody rate="+5%">Hello and welcome.</prosody>', FakeSpeechSynthesizer.instance.ssml)
        self.assertIn('voice name="Alternate Voice"', FakeSpeechSynthesizer.instance.ssml)

    def test_default_rate_uses_neutral_ssml_prosody(self):
        synthesize_speech("Hello")
        self.assertIn(f'<prosody rate="{SPEAKING_RATE}">', FakeSpeechSynthesizer.instance.ssml)

    def test_hindi_language_prefers_an_installed_hindi_voice(self):
        synthesize_speech("Namaste", language="hi-IN")

        self.assertEqual(
            FakeSpeechSynthesizer.instance.voice.id,
            "kalpana-id",
        )

    def test_rejects_unavailable_voice_and_invalid_speaking_rate(self):
        with self.assertRaisesRegex(VoiceSynthesisError, "no longer available"):
            synthesize_speech("Hello", voice_id="missing-id")
        with self.assertRaisesRegex(ValueError, "whole number from -15 to 15"):
            synthesize_speech("Hello", speaking_rate=16)

    def test_reports_when_no_installed_voices_are_available(self):
        FakeSpeechSynthesizer.all_voices = []
        FakeSpeechSynthesizer.default_voice = None

        with self.assertRaisesRegex(VoiceSynthesisError, "No Windows voices"):
            synthesize_speech("Hello")

    def test_reports_unavailable_windows_runtime_in_hosted_environments(self):
        with patch.object(voice_service, "SpeechSynthesizer", None):
            with self.assertRaisesRegex(
                VoiceSynthesisError, "unavailable in the hosted web app"
            ):
                voice_service.get_available_voices()

    def test_rejects_invalid_generated_wav(self):
        FakeSpeechSynthesizer.audio_bytes = b"not a wav file"

        with self.assertRaisesRegex(VoiceSynthesisError, "not a valid WAV file"):
            synthesize_speech("Hello")

    def test_speech_sanitizer_removes_urls_and_preserves_hindi(self):
        cleaned = sanitize_text_for_speech("Hello https://example.com नमस्ते!")

        self.assertEqual(cleaned, "Hello नमस्ते!")


if __name__ == "__main__":
    unittest.main()
