import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import main  # noqa: F401
from ai_engine import provider_router, task_engine
from automation import attachment_tool, computer_control, pdf_tool
from core.app_factory import create_app
from core.config import OUTPUT_DIR


class UpgradeModulesTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.created_files = []

    def tearDown(self):
        computer_control.clear_stop()
        with provider_router._health_lock:
            provider_router._provider_health.clear()
        for p in self.created_files:
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass

    # 1. PDF Generation (Unicode/Hindi, Tables, Multi-page, Download)
    def test_unicode_hindi_and_table_pdf_generation(self):
        md = (
            "# AI Vision रिपोर्ट\n\n"
            "## सारांश\n"
            "यह दस्तावेज़ हिंदी और English दोनों में है।\n\n"
            "| Module | Status |\n"
            "| --- | --- |\n"
            "| PDF Engine | Active |\n"
            "| Live Control | Active |\n"
        )
        res = pdf_tool.create_structured_pdf(md)
        pdf_path = os.path.join(OUTPUT_DIR, res["filename"])
        self.created_files.append(pdf_path)
        self.assertTrue(os.path.isfile(pdf_path))
        self.assertGreater(os.path.getsize(pdf_path), 1000)

        dl = self.client.get(res["pdf_url"])
        self.assertEqual(dl.status_code, 200)
        self.assertTrue(dl.data.startswith(b"%PDF-"))
        dl.close()

    # 2. Multi-page PDF Reading
    def test_multipage_pdf_extraction_preserves_all_pages(self):
        p1 = Image.new("RGB", (400, 200), (255, 255, 255))
        p2 = Image.new("RGB", (400, 200), (255, 255, 255))
        buf = io.BytesIO()
        p1.save(buf, format="PDF", save_all=True, append_images=[p2])
        raw_pdf = buf.getvalue()

        with patch.object(attachment_tool, "_ocr_image_bytes", side_effect=["Page One Text", "Page Two Text"]):
            # Simulate scanned PDF with embedded image fallback when extract_text is empty
            class FakeImg:
                name = "scan.png"
                data = b"fake"
            class FakePage:
                def __init__(self, txt):
                    self._txt = txt
                    self.images = [FakeImg()]
                def extract_text(self):
                    return self._txt
            class FakeReader:
                is_encrypted = False
                pages = [FakePage("Selectable Page 1"), FakePage("")]
            with patch.object(attachment_tool, "PdfReader", return_value=FakeReader()):
                out = attachment_tool._extract_pdf(raw_pdf)
        self.assertIn("[Page 1]", out)
        self.assertIn("Selectable Page 1", out)
        self.assertIn("[Page 2]", out)
        self.assertIn("[OCR Extracted]", out)
        self.assertIn("Page One Text", out)

    # 3. Provider Failure & Automatic Fallback
    def test_provider_model_404_is_classified_and_config_uses_available_defaults(self):
        error = RuntimeError("model_not_found")
        error.status_code = 404

        category, should_fallback = provider_router.classify_exception(error)

        self.assertEqual(category, "model_error")
        self.assertTrue(should_fallback)
        self.assertEqual(provider_router.GROQ_MODEL, "openai/gpt-oss-120b")
        self.assertEqual(provider_router.GEMINI_MODEL, "gemini-3.5-flash-lite")

    def test_multi_provider_fallback_on_rate_limit_and_health_route(self):
        def failing_groq(msgs, max_tokens=None):
            err = RuntimeError("Rate limit 429")
            err.status_code = 429
            raise err

        def ok_gemini(msgs, max_tokens=None):
            return "Fallback answer from Gemini."

        with patch.object(
            provider_router,
            "get_configured_providers",
            return_value={"groq": True, "gemini": True, "huggingface": False},
        ), patch.object(provider_router, "_call_gemini_messages", return_value="Fallback answer from Gemini."):
            res = provider_router.execute_with_fallback(
                primary="groq",
                messages=[{"role": "user", "content": "Hello"}],
                callers={"groq": failing_groq},
            )
        self.assertEqual(res.provider, "gemini")
        self.assertTrue(res.fallback_used)
        self.assertEqual(res.fallback_reason, "rate_limit")
        self.assertEqual(res.text, "Fallback answer from Gemini.")

        health_res = self.client.get("/api/providers/health")
        self.assertEqual(health_res.status_code, 200)
        self.assertIn("providers", health_res.get_json())

    # 4. Cursor Movement, Clicking, Typing, Multi-step Task Completion & Safety Gates
    def test_computer_control_cursor_and_multistep_workflow(self):
        # Safe cursor movement check (using real pyautogui if available or mocked)
        if computer_control.pyautogui is not None:
            cx, cy = computer_control.pyautogui.position()
            move_res = computer_control.move_cursor(cx, cy)
            self.assertTrue(move_res.ok)
            self.assertTrue(move_res.verified)

        # Multi-step workflow: "Chrome kholo aur GitHub open karo"
        with patch.object(computer_control, "open_application", return_value=computer_control.ActionResult(True, "open_app", "Launched chrome.", verified=True)) as app_mock, \
             patch.object(computer_control, "open_website", return_value=computer_control.ActionResult(True, "open_website", "Opened https://github.com in browser.", verified=True, data={"url": "https://github.com"})) as web_mock:
            res = self.client.post("/live/command", json={
                "text": "Chrome kholo aur GitHub open karo",
                "session_id": "live-test",
                "model": "groq",
            })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["task_report"]["verified"])
        self.assertEqual(data["task_report"]["status"], "completed")
        self.assertEqual(len(data["task_report"]["steps"]), 2)
        app_mock.assert_called_once_with("chrome")
        web_mock.assert_called_once_with("https://github.com")

    def test_sensitive_action_confirmation_and_emergency_stop(self):
        res = self.client.post("/live/command", json={
            "text": "delete file report.pdf",
            "session_id": "safety-test",
            "model": "groq",
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json().get("requires_confirmation"))

        stop_res = self.client.post("/live/stop")
        self.assertEqual(stop_res.status_code, 200)
        self.assertTrue(stop_res.get_json()["stopped"])
        self.assertTrue(computer_control.is_stop_requested())

        status_res = self.client.get("/live/status?session_id=safety-test")
        self.assertEqual(status_res.status_code, 200)

    def test_real_pdf_docx_csv_execution_and_capability_awareness(self):
        from ai_engine import llm_service

        msgs = llm_service.build_messages("Can you make a PDF?", "cap-test", "")
        self.assertIn("Local PDF generation", msgs[0]["content"])
        self.assertIn("Never claim 'I cannot create or host PDFs'", msgs[0]["content"])

        # Topic-based PDF creation via /chat (without pasting source text)
        pdf_res = self.client.post("/chat", json={
            "message": "Create a report on AI in Hindi and English as a PDF",
            "session_id": "real-task-test",
            "model": "groq",
        })
        self.assertEqual(pdf_res.status_code, 200)
        pdf_data = pdf_res.get_json()
        self.assertTrue(pdf_data.get("pdf_url", "").startswith("/generated/"))
        self.assertIn("Your PDF has been generated successfully", pdf_data["reply"])
        pdf_path = os.path.join(OUTPUT_DIR, pdf_data["filename"])
        self.created_files.append(pdf_path)
        self.assertTrue(os.path.isfile(pdf_path))

        dl_pdf = self.client.get(pdf_data["pdf_url"])
        self.assertEqual(dl_pdf.status_code, 200)
        self.assertTrue(dl_pdf.data.startswith(b"%PDF-"))
        dl_pdf.close()

        # Real DOCX and CSV creation via /chat
        for prompt, ext in (("Create a DOCX report on Vision", ".docx"), ("Create a CSV for Vision metrics", ".csv")):
            res = self.client.post("/chat", json={"message": prompt, "session_id": "real-task-test", "model": "groq"})
            self.assertEqual(res.status_code, 200)
            body = res.get_json()
            self.assertTrue(body["filename"].endswith(ext))
            fpath = os.path.join(OUTPUT_DIR, body["filename"])
            self.created_files.append(fpath)
            self.assertTrue(os.path.isfile(fpath))
            dl = self.client.get(body["download_url"])
            self.assertEqual(dl.status_code, 200)
            dl.close()

    def test_no_openai_runtime_dependency_and_document_studio_api(self):
        from routes import SUPPORTED_MODEL_PROVIDERS
        self.assertEqual(SUPPORTED_MODEL_PROVIDERS, frozenset({"groq", "gemini"}))

        home_html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("openAIAvailable", home_html)
        self.assertIn("geminiAvailable", home_html)

        for fmt, magic in (("pdf", b"%PDF-"), ("docx", b"PK")):
            res = self.client.post("/api/documents/generate", json={
                "format": fmt,
                "prompt": "Artificial Intelligence par Hindi aur English report",
                "model": "groq",
            })
            self.assertEqual(res.status_code, 200)
            data = res.get_json()
            self.assertEqual(data["format"], fmt)
            fpath = os.path.join(OUTPUT_DIR, data["filename"])
            self.created_files.append(fpath)
            self.assertTrue(os.path.isfile(fpath))
            dl = self.client.get(data["download_url"])
            self.assertEqual(dl.status_code, 200)
            self.assertTrue(dl.data.startswith(magic))
            dl.close()

    def test_hand_gesture_controller_and_live_two_mode_ui(self):
        from automation.gesture_cursor import HandGestureCursorController

        ctrl = HandGestureCursorController()
        st = ctrl.get_status()
        self.assertFalse(st["active"])
        self.assertTrue(st["dependencies_ready"])

        # Coordinate mapping & calibration
        self.assertEqual(ctrl._map_coordinate(0.5, 0.14, 1.0, 1920), 960.0)
        ctrl.update_settings(sensitivity=2.0, smoothing=0.5)
        st2 = ctrl.calibrate()
        self.assertTrue(st2["calibrated"])
        self.assertEqual(st2["sensitivity"], 2.0)

        # HTTP routes
        r_status = self.client.get("/live/gesture/status")
        self.assertEqual(r_status.status_code, 200)
        r_settings = self.client.post("/live/gesture/settings", json={"sensitivity": 1.6, "smoothing": 0.4})
        self.assertEqual(r_settings.status_code, 200)
        self.assertEqual(r_settings.get_json()["sensitivity"], 1.6)
        r_stop = self.client.post("/live/gesture/stop")
        self.assertEqual(r_stop.status_code, 200)
        self.assertFalse(r_stop.get_json()["active"])

        # Verify Two-Mode Live UI & Document Studio UI in module-app.js
        js_src = (MAIN_DIR / "static" / "js" / "module-app.js").read_text(encoding="utf-8")
        for token in (
            "Mode 1: Voice AI Assistant",
            "Mode 2: Hand Gesture Cursor Control",
            "/live/gesture/start",
            "/live/gesture/stop",
            "/live/gesture/calibrate",
            "/api/documents/generate",
            "/api/providers/health",
        ):
            self.assertIn(token, js_src)


if __name__ == "__main__":
    unittest.main()
