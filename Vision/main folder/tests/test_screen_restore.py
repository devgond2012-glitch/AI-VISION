import unittest
from unittest.mock import patch
from main import app

from automation import screen_control, screen_vision


class ScreenFeatureRestoreTests(unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.client = app.test_client()
        screen_vision.set_screen_observation(False)

    def tearDown(self):
        screen_vision.set_screen_observation(False)

    def test_screen_observation_requires_explicit_consent(self):
        with self.assertRaises(PermissionError):
            screen_control.screen_controller.read_screen()

    def test_action_requires_confirmation_for_submission(self):
        action = {"type": "press_key", "key": "enter", "target": "submit button"}
        self.assertTrue(
            screen_control.screen_controller.action_requires_confirmation(
                action, "send this message"
            )
        )
        self.assertTrue(
            screen_control.screen_controller.action_requires_confirmation(
                {"type": "click", "target": "delete button"}, "delete this file"
            )
        )

    def test_desktop_bridge_enables_shared_consent(self):
        screen_vision.set_screen_observation(False)
        screen_vision.set_screen_observation(True)
        self.assertTrue(screen_vision.get_screen_status()["active"])

    def test_live_screen_start_requires_explicit_consent(self):
        response = self.client.post("/live/screen/start", json={})
        self.assertEqual(response.status_code, 400)

    def test_live_screen_status_reports_observation_state(self):
        screen_vision.set_screen_observation(True)
        response = self.client.get("/live/screen/status")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["active"])

    def test_live_duplicate_request_id_returns_cached_result(self):
        payload = {
            "text": "Hello",
            "session_id": "duplicate-screen-test",
            "request_id": "screen-request-001",
        }
        with patch("main.handle_live_command", return_value={"reply": "Same answer"}):
            first = self.client.post("/live/command", json=payload)
            second = self.client.post("/live/command", json=payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json, second.json)
