import os
import tempfile
import unittest

from PIL import Image

from main import app
from media.creative_engine.prompt_interpreter import interpret_creative_prompt
from media.creative_engine.image_engine import CreativeImageEngine
from media.creative_engine.video_engine import CreativeVideoEngine
from media.creative_engine.validators import validate_image


class CreativeEngineTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.tempdir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tempdir.cleanup()

    def test_prompt_interpreter_validates_scene_specification(self):
        spec = interpret_creative_prompt(
            "A cinematic futuristic city at night with neon rain reflections",
            "image",
        )
        self.assertTrue(spec["validated"])
        self.assertEqual(spec["environment"], "night")
        self.assertIn("rain", spec["effects"])
        self.assertGreater(spec["width"], 0)
        self.assertGreater(spec["height"], 0)

    def test_local_procedural_image_creates_a_real_png(self):
        engine = CreativeImageEngine(output_dir=self.tempdir.name)
        result = engine.render(
            "Create a neon futuristic city at night",
            method="procedural",
            output_format="png",
            aspect_ratio="16:9",
            resolution="720",
        )
        path = os.path.join(self.tempdir.name, result["filename"])
        validation = validate_image(
            path,
            width=result["width"],
            height=result["height"],
        )
        self.assertTrue(validation["valid"])
        with Image.open(path) as image:
            self.assertEqual(image.format, "PNG")

    def test_svg_image_creates_a_real_svg_file(self):
        engine = CreativeImageEngine(output_dir=self.tempdir.name)
        result = engine.render(
            "Minimal professional AI VISION logo",
            method="svg",
            output_format="svg",
            aspect_ratio="1:1",
            resolution="720",
        )
        path = os.path.join(self.tempdir.name, result["filename"])
        self.assertTrue(os.path.isfile(path))
        with open(path, "r", encoding="utf-8") as svg_file:
            content = svg_file.read()
        self.assertIn("<svg", content)

    def test_local_video_creates_a_playable_mp4(self):
        engine = CreativeVideoEngine(output_dir=self.tempdir.name)
        result = engine.render(
            "AI VISION technology product advertisement",
            duration=4,
            fps=24,
            aspect_ratio="16:9",
            resolution="720",
        )
        path = os.path.join(self.tempdir.name, result["filename"])
        self.assertTrue(os.path.isfile(path))
        self.assertGreater(os.path.getsize(path), 100)
        self.assertGreater(result["frames"], 0)
        self.assertTrue(result["storyboard"]["scenes"])

    def test_creative_image_api_works_without_external_provider(self):
        response = self.client.post(
            "/api/creative/image",
            json={
                "prompt": "Neon futuristic city at night",
                "method": "procedural",
                "aspect_ratio": "16:9",
                "resolution": "720",
                "format": "png",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "completed")
        self.assertTrue(response.json["image"].startswith("/generated/"))

    def test_creative_video_api_returns_a_job(self):
        response = self.client.post(
            "/api/creative/video",
            json={
                "prompt": "AI VISION technology promo",
                "duration": 4,
                "fps": 24,
                "aspect_ratio": "16:9",
                "resolution": "720",
            },
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json["status"], "queued")
        self.assertTrue(response.json["job_id"])


if __name__ == "__main__":
    unittest.main()
