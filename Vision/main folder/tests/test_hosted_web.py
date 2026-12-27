import base64
import io
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from core.app_factory import create_app
from main import app


class HostedWebTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.hosted_environment = {
            "VISION_HOSTED_WEB": "true",
            "VISION_WEB_USERNAME": "vision-user",
            "VISION_WEB_PASSWORD": "test-password",
        }
        self.auth_header = "Basic " + base64.b64encode(
            b"vision-user:test-password"
        ).decode("ascii")

    def test_health_check_is_public_for_platform_probes(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"ok": True})

    def test_hosted_app_requires_basic_authentication(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 401)
        self.assertIn("Basic", response.headers["WWW-Authenticate"])

    def test_missing_hosted_credentials_fail_closed(self):
        environment = {
            "VISION_HOSTED_WEB": "true",
            "VISION_WEB_USERNAME": "",
            "VISION_WEB_PASSWORD": "",
        }
        with patch.dict(os.environ, environment, clear=False):
            response = self.client.get("/")

        self.assertEqual(response.status_code, 503)

    def test_valid_login_can_load_dashboard(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.get(
                "/", headers={"Authorization": self.auth_header}
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("Vision", response.get_data(as_text=True))

    @patch("main.handle_live_command")
    @patch("main.process_chat_message", return_value={"reply": "Hosted answer"})
    def test_hosted_live_voice_uses_chat_without_running_desktop_controls(
        self, process_chat, handle_live
    ):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.post(
                "/live/command",
                json={"text": "open calculator"},
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"reply": "Hosted answer"})
        handle_live.assert_not_called()
        process_chat.assert_called_once()

    @patch("main.ask_groq", return_value="The screen shows a spreadsheet.")
    @patch("main.process_attachment")
    @patch("main.handle_live_command")
    def test_hosted_live_voice_can_analyze_a_user_shared_screen(
        self, handle_live, process_attachment, ask_groq
    ):
        process_attachment.return_value = SimpleNamespace(
            kind="image",
            image_data_url="data:image/jpeg;base64,c2NyZWVu",
        )
        with (
            patch.dict(os.environ, self.hosted_environment, clear=False),
            patch("main.GEMINI_KEY", "configured"),
        ):
            response = self.client.post(
                "/live/command",
                data={
                    "text": "What is on my screen?",
                    "session_id": "live-session",
                    "model": "gemini",
                    "screen": (io.BytesIO(b"screen-image"), "vision-screen.jpg"),
                },
                content_type="multipart/form-data",
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json,
            {"reply": "The screen shows a spreadsheet."},
        )
        handle_live.assert_not_called()
        ask_groq.assert_called_once_with(
            "What is on my screen?",
            "live-session",
            voice_mode=True,
            auto_search=False,
            memory_enabled=False,
            model_provider="gemini",
            image_attachments=["data:image/jpeg;base64,c2NyZWVu"],
            include_history=False,
        )


    def test_hosted_voice_transcription_uses_groq(self):
        create = Mock(return_value=SimpleNamespace(text="नमस्ते Vision"))
        groq_client = SimpleNamespace(
            audio=SimpleNamespace(
                transcriptions=SimpleNamespace(create=create)
            )
        )
        with (
            patch.dict(os.environ, self.hosted_environment, clear=False),
            patch("main.groq_client", groq_client),
        ):
            response = self.client.post(
                "/voice/transcribe",
                data={
                    "audio": (io.BytesIO(b"browser audio"), "recording.webm"),
                    "language": "hi",
                },
                content_type="multipart/form-data",
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json,
            {"text": "नमस्ते Vision", "offline": False},
        )
        create.assert_called_once_with(
            model="whisper-large-v3-turbo",
            file=("vision-recording.webm", b"browser audio"),
            language="hi",
        )

    def test_hosted_voice_speech_uses_browser_fallback(self):
        with (
            patch.dict(os.environ, self.hosted_environment, clear=False),
            patch("main.synthesize_speech") as synthesize,
        ):
            response = self.client.post(
                "/voice/speak",
                json={"text": "नमस्ते"},
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("browser speech", response.json["error"].lower())
        synthesize.assert_not_called()

    def test_hosted_voice_transcription_reports_missing_groq_key(self):
        with (
            patch.dict(os.environ, self.hosted_environment, clear=False),
            patch("main.groq_client", None),
        ):
            response = self.client.post(
                "/voice/transcribe",
                data={
                    "audio": (io.BytesIO(b"browser audio"), "recording.webm"),
                    "language": "en",
                },
                content_type="multipart/form-data",
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("GROQ_API_KEY", response.json["error"])

    def test_hosted_voice_transcription_rejects_unsupported_audio_format(self):
        with (
            patch.dict(os.environ, self.hosted_environment, clear=False),
            patch("main.groq_client") as groq_client,
        ):
            response = self.client.post(
                "/voice/transcribe",
                data={
                    "audio": (io.BytesIO(b"not audio"), "recording.exe"),
                    "language": "en",
                },
                content_type="multipart/form-data",
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 422)
        groq_client.audio.transcriptions.create.assert_not_called()

    def test_hosted_mutations_reject_cross_origin_requests(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.post(
                "/clear_conversation",
                json={"session_id": "test"},
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "https://attacker.example",
                },
            )

        self.assertEqual(response.status_code, 403)
        self.assertIn("Cross-origin", response.json["error"])

    def test_hosted_mutations_reject_missing_origin_header(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.post(
                "/clear_conversation",
                json={"session_id": "test"},
                headers={"Authorization": self.auth_header},
            )

        self.assertEqual(response.status_code, 403)
        self.assertIn("Cross-origin", response.json["error"])

    def test_hosted_wrong_credentials_return_401(self):
        wrong_header = "Basic " + base64.b64encode(
            b"vision-user:wrong-password"
        ).decode("ascii")
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.get(
                "/", headers={"Authorization": wrong_header}
            )

        self.assertEqual(response.status_code, 401)
        self.assertIn("Basic", response.headers["WWW-Authenticate"])

    def test_app_factory_builds_standalone_app_with_security_and_routes(self):
        standalone = create_app()
        client = standalone.test_client()
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            health_response = client.get("/health")
            protected_response = client.get("/")

        self.assertEqual(health_response.status_code, 200)
        self.assertEqual(health_response.json, {"ok": True})
        self.assertEqual(protected_response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
