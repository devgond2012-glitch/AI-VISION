"""Tests for the Vision Image API server (api/server.py)."""

import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Ensure main folder is on the path so modular packages resolve
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_FOLDER = PROJECT_ROOT / "main folder"
if str(MAIN_FOLDER) not in sys.path:
    sys.path.insert(0, str(MAIN_FOLDER))

from api.server import app
from media.image_provider import ImageGenerationError


class ServerHealthTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_home_returns_json(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("name", data)
        self.assertIn("generate", data)

    def test_health_configured(self):
        with patch("api.server.check_image_engine", return_value={"configured": True, "model": "test"}):
            resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.get_json()["configured"])

    def test_health_not_configured(self):
        with patch("api.server.check_image_engine", return_value={"configured": False, "reason": "no token"}):
            resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 503)


class ServerGenerateTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def _make_png(self):
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), color=(100, 150, 200)).save(buf, format="PNG")
        return buf.getvalue()

    def test_generate_returns_png(self):
        with patch("api.server.generate_image", return_value=self._make_png()):
            resp = self.client.post("/generate", json={"prompt": "a cat"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content_type, "image/png")

    def test_generate_missing_prompt_returns_400(self):
        resp = self.client.post("/generate", json={"foo": "bar"})
        self.assertEqual(resp.status_code, 400)

    def test_generate_empty_body_returns_400(self):
        resp = self.client.post("/generate", data="not json", content_type="text/plain")
        self.assertEqual(resp.status_code, 400)

    def test_generate_image_error_returns_error_code(self):
        err = ImageGenerationError("no token", status_code=503)
        with patch("api.server.generate_image", side_effect=err):
            resp = self.client.post("/generate", json={"prompt": "a dog"})
        self.assertEqual(resp.status_code, 503)


if __name__ == "__main__":
    unittest.main()

