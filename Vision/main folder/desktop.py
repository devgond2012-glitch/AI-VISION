import base64
from io import BytesIO
import logging
import os
import shutil
import sys
from pathlib import Path
from threading import Thread

from werkzeug.serving import make_server

from core.config import OUTPUT_DIR


if not getattr(sys, "frozen", False):
    
    main_directory = Path(__file__).resolve().parent
    if str(main_directory) not in sys.path:
        sys.path.insert(0, str(main_directory))

LOG_DIRECTORY = Path(
    os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")
) / "Vision"
LOG_FILE = LOG_DIRECTORY / "desktop.log"


class DesktopFileApi:
    def __init__(self, webview_api, output_dir=OUTPUT_DIR):
        self._webview_api = webview_api
        self._output_dir = Path(output_dir).resolve()
        self._window = None
        self._screen_capture_enabled = False

    def set_window(self, window):
        self._window = window

    def set_screen_capture_enabled(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError("Screen capture consent must be a boolean.")
        self._screen_capture_enabled = enabled
        return {"enabled": enabled}

    def capture_screen(self):
        if not self._screen_capture_enabled:
            raise PermissionError(
                "Start Live Activity before requesting a desktop screen frame."
            )

        try:
            from PIL import ImageGrab

            image = ImageGrab.grab(all_screens=True)
            image.thumbnail((1280, 1280))
            if image.mode != "RGB":
                image = image.convert("RGB")
            output = BytesIO()
            image.save(output, format="JPEG", quality=78, optimize=True)
            if output.tell() > 10 * 1024 * 1024:
                image.thumbnail((960, 960))
                output = BytesIO()
                image.save(output, format="JPEG", quality=65, optimize=True)
            if output.tell() > 10 * 1024 * 1024:
                raise RuntimeError("The captured screen image exceeds the upload limit.")
        except RuntimeError:
            raise
        except Exception as error:
            raise RuntimeError(
                "The desktop screen could not be captured. Check the display and try again."
            ) from error

        return "data:image/jpeg;base64," + base64.b64encode(
            output.getvalue()
        ).decode("ascii")

    def save_generated_pdf(self, filename):
        if (
            not isinstance(filename, str)
            or Path(filename).name != filename
            or Path(filename).suffix.casefold() != ".pdf"
        ):
            raise ValueError("Choose a generated PDF file to save.")
        if self._window is None:
            raise RuntimeError("The desktop save dialog is not available.")

        source = (self._output_dir / filename).resolve()
        if source.parent != self._output_dir or not source.is_file():
            raise FileNotFoundError("The generated PDF is no longer available. Create it again and retry.")

        selected = self._window.create_file_dialog(
            self._webview_api.SAVE_DIALOG,
            save_filename=filename,
            file_types=("PDF files (*.pdf)",),
        )
        if not selected:
            return {"saved": False, "cancelled": True}

        selected_path = selected[0] if isinstance(selected, (list, tuple)) else selected
        destination = Path(selected_path)
        if destination.suffix.casefold() != ".pdf":
            destination = destination.with_suffix(".pdf")
        shutil.copyfile(source, destination)
        return {"saved": True, "filename": destination.name}


def configure_logging():
    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_FILE,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )


def start_local_server(flask_app):
    server = make_server("127.0.0.1", 0, flask_app, threaded=True)
    thread = Thread(
        target=server.serve_forever,
        name="vision-flask-server",
        daemon=True,
    )
    thread.start()
    return server, thread


def run_desktop(webview_api=None, flask_app=None):
    if webview_api is None:
        import webview as webview_api
    if flask_app is None:
        from main import app as flask_app

    configure_logging()
    server, server_thread = start_local_server(flask_app)
    url = f"http://127.0.0.1:{server.server_port}/"
    logging.info("Vision desktop server started at %s", url)

    try:
        desktop_api = DesktopFileApi(webview_api)
        window = webview_api.create_window(
            "AI VISION",
            url,
            width=1440,
            height=900,
            min_size=(960, 640),
            background_color="#020711",
            js_api=desktop_api,
        )
        desktop_api.set_window(window)
        webview_api.start(debug=False)
    finally:
        logging.info("Stopping Vision desktop server")
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)


def main():
    configure_logging()
    try:
        run_desktop()
    except Exception as error:
        logging.exception("Vision desktop could not start")
        message = (
            f"Vision desktop could not start:\n{error}\n\n"
            f"See the log for details:\n{LOG_FILE}"
        )
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, message, "AI VISION", 0x10)
        else:
            print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
