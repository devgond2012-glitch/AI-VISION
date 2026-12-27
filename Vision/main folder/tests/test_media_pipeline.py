import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests
from PIL import Image

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import main  # noqa: F401
from core.app_factory import create_app
from core.config import ENV_CANDIDATES, OUTPUT_DIR
from media import image_provider, media_service


def _make_png_bytes(width=1024, height=1024, color=(20, 120, 220)):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


class MediaPipelineTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.created_files = []

    def tearDown(self):
        for p in self.created_files:
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass

    def test_index_html_video_polling_uses_checkVideoStatus_and_timeout(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("pollVideoStatus(", html)
        self.assertIn("checkVideoStatus(", html)
        self.assertIn("checkingBubble.remove()", html)
        self.assertIn("not_found", html)
        self.assertIn("timed out", html)

    def test_config_env_candidates_and_non_overwriting_load(self):
        self.assertGreaterEqual(len(ENV_CANDIDATES), 2)
        config_src = (MAIN_DIR / "core" / "config.py").read_text(encoding="utf-8")
        self.assertIn("override=False", config_src)

    def test_image_provider_no_deprecated_urls_and_fail_fast_on_401_402(self):
        src = (MAIN_DIR / "media" / "image_provider.py").read_text(encoding="utf-8")
        self.assertNotIn("api-inference.huggingface.co", src)

        for status_code in (401, 402):
            mock_resp = MagicMock()
            mock_resp.status_code = status_code
            mock_resp.json.return_value = {"error": "Auth or billing error"}
            mock_resp.text = "Auth or billing error"
            with patch.object(image_provider, "get_hf_token", return_value="hf_test_token"), \
                 patch.object(image_provider.requests, "post", return_value=mock_resp) as post_mock:
                with self.assertRaises(image_provider.ImageGenerationError) as ctx:
                    image_provider.generate_image("A blue mountain")
                self.assertEqual(ctx.exception.status_code, status_code)
                self.assertEqual(post_mock.call_count, 1)

    def test_image_provider_rate_limit_and_timeout(self):
        rate_resp = MagicMock()
        rate_resp.status_code = 429
        rate_resp.json.return_value = {"error": "Rate limit exceeded"}
        rate_resp.text = "Rate limit exceeded"

        with patch.object(image_provider, "get_hf_token", return_value="hf_test"), \
             patch.object(image_provider.requests, "post", return_value=rate_resp):
            with self.assertRaises(image_provider.ImageGenerationError) as ctx:
                image_provider.generate_image("A sunset")
            self.assertEqual(ctx.exception.status_code, 429)

        with patch.object(image_provider, "get_hf_token", return_value="hf_test"), \
             patch.object(image_provider.requests, "post", side_effect=requests.exceptions.Timeout("slow")):
            with self.assertRaises(image_provider.ImageGenerationError) as ctx:
                image_provider.generate_image("A sunset")
            self.assertEqual(ctx.exception.status_code, 504)

    def test_chat_and_media_studio_image_generation_end_to_end(self):
        png_bytes = _make_png_bytes(128, 128)
        with patch.object(main, "check_image_engine", return_value={"configured": True}), \
             patch.object(main, "generate_image", return_value=png_bytes):
            res = self.client.post("/chat", json={"message": "Generate image: glowing globe", "model": "groq"})
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertTrue(data["image"].startswith("data:image/png;base64,"))

            # Media Studio uses same /chat endpoint with prefix
            studio_res = self.client.post("/chat", json={
                "message": "Generate image: neon skyline",
                "session_id": "studio-test",
                "memory_enabled": False,
                "model": "groq",
            })
            self.assertEqual(studio_res.status_code, 200)
            self.assertTrue(studio_res.get_json()["image"].startswith("data:image/png;base64,"))

    def test_hindi_and_english_edge_tts_voice_selection(self):
        self.assertEqual(media_service.select_edge_tts_voice("सफलता की कहानी शुरू होती है।"), "hi-IN-MadhurNeural")
        self.assertEqual(media_service.select_edge_tts_voice("Aaj ka din bahut accha hai."), "hi-IN-MadhurNeural")
        self.assertEqual(media_service.select_edge_tts_voice("Success starts with daily discipline."), "en-GB-RyanNeural")

    def test_concurrent_scene_images_9_16_crop_and_video_job_persistence(self):
        job_id = "testjob916"
        png_bytes = _make_png_bytes(1024, 1024, (10, 180, 240))
        with patch.object(media_service, "generate_image", return_value=png_bytes):
            paths = media_service.generate_images("Ocean waves", count=3, job_id=job_id)

        self.created_files.extend(paths)
        self.assertEqual(len(paths), 3)
        for p in paths:
            self.assertTrue(os.path.isfile(p))
            with Image.open(p) as im:
                self.assertEqual(im.size, (media_service.VIDEO_WIDTH, media_service.VIDEO_HEIGHT))

        # Create a short real audio + MP4 end-to-end
        import wave, struct
        wav_path = os.path.join(OUTPUT_DIR, f"{job_id}_voice.wav")
        silent_mp4 = os.path.join(OUTPUT_DIR, f"{job_id}_silent.mp4")
        final_mp4 = os.path.join(OUTPUT_DIR, f"{job_id}_final.mp4")
        job_json = os.path.join(OUTPUT_DIR, f"{job_id}_job.json")
        self.created_files.extend([wav_path, silent_mp4, final_mp4, job_json])

        with wave.open(wav_path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(16000)
            wf.writeframes(struct.pack("<" + "h" * 8000, *([0] * 8000)))  # 0.5s

        media_service.images_to_video(paths, silent_mp4, 0.5)
        media_service.merge_all(silent_mp4, wav_path, final_mp4)
        self.assertTrue(os.path.isfile(final_mp4))
        self.assertGreater(os.path.getsize(final_mp4), 0)

        from moviepy import VideoFileClip
        clip = VideoFileClip(final_mp4)
        try:
            self.assertEqual(tuple(clip.size), (720, 1280))
        finally:
            clip.close()

        # Verify job persistence across simulated server restart
        media_service.update_video_job(
            job_id,
            status="completed",
            video_url=f"/generated/{os.path.basename(final_mp4)}",
        )
        with media_service.video_jobs_lock:
            media_service.video_jobs.pop(job_id, None)

        status_res = self.client.get(f"/video_status/{job_id}")
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.get_json()["status"], "completed")

        # Also verify /generated/<file> serves the created MP4
        gen_res = self.client.get(f"/generated/{os.path.basename(final_mp4)}")
        self.assertEqual(gen_res.status_code, 200)
        gen_res.close()


if __name__ == "__main__":
    unittest.main()
