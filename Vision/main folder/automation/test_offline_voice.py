import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from automation import offline_voice
from automation.offline_voice import (
    OfflineTranscriptionError,
    transcribe_audio,
)
from main import app


class OfflineTranscriptionTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_transcribes_audio_using_a_local_model(self):
        model = SimpleNamespace(transcribe=Mock(return_value={"text": "नमस्ते Vision"}))
        observed = {}

        def verify_local_recording(path, **options):
            recording = Path(path)
            observed["exists_during_transcription"] = recording.is_file()
            observed["audio_bytes"] = recording.read_bytes()
            observed["options"] = options
            return {"text": "नमस्ते Vision"}

        model.transcribe.side_effect = verify_local_recording
        with patch("automation.offline_voice._load_model", return_value=model):
            text = transcribe_audio(b"local microphone sample", ".webm", "hi-IN")

        self.assertEqual(text, "नमस्ते Vision")
        self.assertTrue(observed["exists_during_transcription"])
        self.assertEqual(observed["audio_bytes"], b"local microphone sample")
        self.assertEqual(observed["options"]["language"], "hi")
        self.assertEqual(observed["options"]["task"], "transcribe")
        self.assertFalse(observed["options"]["fp16"])
        self.assertFalse(Path(model.transcribe.call_args.args[0]).exists())

    def test_uses_language_detection_for_unsupported_language(self):
        model = SimpleNamespace(transcribe=Mock(return_value={"text": "Hello"}))
        with patch("automation.offline_voice._load_model", return_value=model):
            transcribe_audio(b"sample", ".wav", "fr-FR")
        self.assertIsNone(model.transcribe.call_args.kwargs["language"])

    def test_rejects_empty_or_oversized_recordings(self):
        with self.assertRaisesRegex(ValueError, "audio nahi mila"):
            transcribe_audio(b"")
        with (
            patch("automation.offline_voice.MAX_AUDIO_BYTES", 2),
            self.assertRaisesRegex(ValueError, "20 MB"),
        ):
            transcribe_audio(b"abc")

    def test_rejects_unknown_audio_format(self):
        with self.assertRaisesRegex(ValueError, "Unsupported recording format"):
            transcribe_audio(b"sample", ".exe")

    def test_reports_missing_local_model_without_downloading(self):
        with (
            patch(
                "automation.offline_voice.WHISPER_MODEL_PATH",
                Path(tempfile.gettempdir()) / "vision-missing-whisper-model.pt",
            ),
            patch.dict(sys.modules, {"whisper": None, "torch": None}),
            self.assertRaisesRegex(OfflineTranscriptionError, "Offline speech model is missing"),
        ):
            offline_voice._MODEL = None
            offline_voice._load_model()

    def test_reports_empty_transcription(self):
        model = SimpleNamespace(transcribe=Mock(return_value={"text": "  "}))
        with (
            patch("automation.offline_voice._load_model", return_value=model),
            self.assertRaisesRegex(ValueError, "Koi awaaz samajh nahi aayi"),
        ):
            transcribe_audio(b"sample", ".ogg")

    def test_transcription_route_returns_local_result(self):
        with patch("main.transcribe_audio", return_value="offline transcript") as transcribe:
            response = self.client.post(
                "/voice/transcribe",
                data={
                    "audio": (io.BytesIO(b"local audio"), "recording.webm"),
                    "language": "hi",
                },
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"text": "offline transcript", "offline": True})
        transcribe.assert_called_once_with(b"local audio", ".webm", "hi")

    def test_transcription_route_requires_audio(self):
        response = self.client.post("/voice/transcribe", data={"language": "hi"})
        self.assertEqual(response.status_code, 400)

    def test_transcription_route_rejects_empty_audio(self):
        response = self.client.post(
            "/voice/transcribe",
            data={"audio": (io.BytesIO(b""), "recording.webm")},
            content_type="multipart/form-data",
        )
        self.assertEqual(response.status_code, 400)

    def test_transcription_route_enforces_upload_limit(self):
        with patch("main.MAX_AUDIO_BYTES", 4):
            response = self.client.post(
                "/voice/transcribe",
                data={"audio": (io.BytesIO(b"audio!"), "recording.webm")},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 413)

    def test_transcription_route_reports_local_model_errors(self):
        with patch(
            "main.transcribe_audio",
            side_effect=OfflineTranscriptionError("Offline Whisper model missing"),
        ):
            response = self.client.post(
                "/voice/transcribe",
                data={"audio": (io.BytesIO(b"local audio"), "recording.webm")},
                content_type="multipart/form-data",
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("Offline Whisper model missing", response.json["error"])


if __name__ == "__main__":
    unittest.main()
