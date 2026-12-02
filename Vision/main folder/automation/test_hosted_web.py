import base64
import os
import unittest
from unittest.mock import patch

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

    def test_hosted_live_controls_are_disabled_even_after_login(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.post(
                "/live/command",
                json={"text": "open calculator"},
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 403)
        self.assertIn("Windows desktop app", response.json["error"])

    def test_hosted_local_voice_transcription_is_disabled(self):
        with patch.dict(os.environ, self.hosted_environment, clear=False):
            response = self.client.post(
                "/voice/transcribe",
                headers={
                    "Authorization": self.auth_header,
                    "Origin": "http://localhost",
                },
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("desktop app only", response.json["error"])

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


if __name__ == "__main__":
    unittest.main()
