import urllib.error
import urllib.request
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from flask import Flask
from PIL import Image

from desktop import DesktopFileApi, run_desktop


class FakeDialogWindow:
    def __init__(self, selection=None):
        self.selection = selection
        self.dialog_args = None

    def create_file_dialog(self, *args, **kwargs):
        self.dialog_args = (args, kwargs)
        return self.selection


class FakeWebview:
    SAVE_DIALOG = "save"

    def __init__(self):
        self.window = None
        self.server_url = None
        self.native_window = FakeDialogWindow()

    def create_window(self, title, url, **options):
        self.window = (title, options)
        self.server_url = url
        return self.native_window

    def start(self, debug):
        self.assert_debug = debug
        with urllib.request.urlopen(self.server_url, timeout=5) as response:
            self.response_status = response.status
            self.response_body = response.read().decode("utf-8")


class DesktopAppTests(unittest.TestCase):
    def setUp(self):
        self.flask_app = Flask(__name__)

        @self.flask_app.get("/")
        def home():
            return "Vision desktop is ready"

        self.webview = FakeWebview()

    def test_runs_flask_inside_a_native_window_and_stops_server(self):
        run_desktop(webview_api=self.webview, flask_app=self.flask_app)

        self.assertEqual(self.webview.window[0], "AI VISION")
        self.assertEqual(self.webview.window[1]["min_size"], (960, 640))
        self.assertIsInstance(self.webview.window[1]["js_api"], DesktopFileApi)
        self.assertFalse(self.webview.assert_debug)
        self.assertEqual(self.webview.response_status, 200)
        self.assertEqual(self.webview.response_body, "Vision desktop is ready")
        with self.assertRaises((urllib.error.URLError, TimeoutError, OSError)):
            urllib.request.urlopen(self.webview.server_url, timeout=1)

    def test_stops_local_server_if_desktop_window_fails(self):
        self.webview.start = Mock(side_effect=RuntimeError("window failed"))

        with self.assertRaisesRegex(RuntimeError, "window failed"):
            run_desktop(webview_api=self.webview, flask_app=self.flask_app)

        with self.assertRaises((urllib.error.URLError, TimeoutError, OSError)):
            urllib.request.urlopen(self.webview.server_url, timeout=1)

    def test_saves_generated_pdf_through_native_save_dialog(self):
        with TemporaryDirectory() as directory:
            output_dir = Path(directory) / "generated"
            output_dir.mkdir()
            source = output_dir / "vision_summary_012345abcdef.pdf"
            source.write_bytes(b"%PDF-1.4 test")
            destination = Path(directory) / "chosen-name.pdf"
            webview = Mock(SAVE_DIALOG="save")
            window = FakeDialogWindow([str(destination)])
            api = DesktopFileApi(webview, output_dir)
            api.set_window(window)

            result = api.save_generated_pdf(source.name)

            self.assertEqual(result, {"saved": True, "filename": "chosen-name.pdf"})
            self.assertEqual(destination.read_bytes(), source.read_bytes())
            self.assertEqual(window.dialog_args[0], ("save",))

    def test_save_dialog_rejects_paths_and_reports_cancelled_dialog(self):
        with TemporaryDirectory() as directory:
            output_dir = Path(directory) / "generated"
            output_dir.mkdir()
            (output_dir / "vision_summary_012345abcdef.pdf").write_bytes(b"%PDF-1.4 test")
            webview = Mock(SAVE_DIALOG="save")
            api = DesktopFileApi(webview, output_dir)
            api.set_window(FakeDialogWindow(None))

            with self.assertRaises(ValueError):
                api.save_generated_pdf("..\\outside.pdf")
            self.assertEqual(
                api.save_generated_pdf("vision_summary_012345abcdef.pdf"),
                {"saved": False, "cancelled": True},
            )

    def test_desktop_screen_capture_requires_explicit_live_consent(self):
        api = DesktopFileApi(Mock())
        with patch("PIL.ImageGrab.grab") as image_grab:
            with self.assertRaisesRegex(PermissionError, "Start Live"):
                api.capture_screen()
            image_grab.assert_not_called()

    def test_desktop_screen_capture_returns_a_bounded_jpeg_data_url(self):
        api = DesktopFileApi(Mock())
        api.set_screen_capture_enabled(True)
        with patch("PIL.ImageGrab.grab", return_value=Image.new("RGB", (4, 3))) as grab:
            result = api.capture_screen()

        self.assertTrue(result.startswith("data:image/jpeg;base64,"))
        self.assertLess(len(result), 100_000)
        grab.assert_called_once_with(all_screens=True)


if __name__ == "__main__":
    unittest.main()
