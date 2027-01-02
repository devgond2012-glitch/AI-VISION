import base64
from io import BytesIO
import logging
import os
import shutil
import sys
from pathlib import Path
from threading import Thread

from werkzeug.serving import make_server

if not getattr(sys, "frozen", False):
    main_directory = Path(__file__).resolve().parent
    if str(main_directory) not in sys.path:
        sys.path.insert(0, str(main_directory))

from ai_engine.sarvam_service import (
    EdgeTTSError,
    SarvamQuotaExceededError,
    SarvamServiceError,
    detect_tts_language,
    get_sarvam_status,
    is_edge_tts_available,
    is_sarvam_configured,
    speaking_rate_to_pace,
    synthesize_edge_tts_speech,
    synthesize_sarvam_speech,
)
from automation.voice_service import synthesize_speech
from core.config import OUTPUT_DIR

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
        from automation.screen_vision import set_screen_observation
        set_screen_observation(enabled)
        return {"enabled": enabled}

    def capture_screen(self):
        if not self._screen_capture_enabled:
            raise PermissionError(
                "Start Live Activity before requesting a desktop screen frame."
            )

        try:
            from PIL import ImageGrab

            image = ImageGrab.grab()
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

    def get_tts_status(self):
        status = get_sarvam_status()
        status["fallback_chain"] = ["sarvam", "edge-tts", "microsoft-local"]
        return status

    def synthesize_voice(
        self,
        text,
        language="auto",
        speaking_rate=0,
        provider="sarvam",
        speaker=None,
        edge_voice=None,
    ):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("The text field must be a non-empty string.")
        if isinstance(speaking_rate, bool) or not isinstance(speaking_rate, int):
            raise ValueError("speaking_rate must be an integer from -15 to 15.")

        resolved_language = detect_tts_language(text, language)
        selected_provider = str(provider or "sarvam").strip().lower()

        if selected_provider == "sarvam" and is_sarvam_configured():
            try:
                audio = synthesize_sarvam_speech(
                    text,
                    language_code=resolved_language,
                    speaker=speaker or None,
                    pace=speaking_rate_to_pace(speaking_rate),
                )
                return {
                    "audio_url": "data:audio/wav;base64,"
                    + base64.b64encode(audio).decode("ascii"),
                    "provider": "sarvam",
                    "language": resolved_language,
                    "fallback_reason": None,
                }
            except SarvamServiceError as error:
                reason = (
                    "quota_expired"
                    if isinstance(error, SarvamQuotaExceededError)
                    or getattr(error, "quota_exceeded", False)
                    else "sarvam_error"
                )
                logging.warning("Sarvam TTS failed (%s), switching to Edge TTS backup: %s", reason, error)
        else:
            reason = "sarvam_unconfigured" if selected_provider == "sarvam" else "requested"

        if selected_provider in {"sarvam", "edge"}:
            try:
                audio, chosen_voice, edge_lang = synthesize_edge_tts_speech(
                    text,
                    language_code=resolved_language,
                    voice=edge_voice or None,
                    speaking_rate=speaking_rate,
                )
                return {
                    "audio_url": "data:audio/mpeg;base64,"
                    + base64.b64encode(audio).decode("ascii"),
                    "provider": "edge-tts-fallback",
                    "language": edge_lang,
                    "voice": chosen_voice,
                    "fallback_reason": reason,
                }
            except EdgeTTSError as error:
                logging.warning("Edge TTS backup failed, switching to Microsoft local TTS: %s", error)

        ms_lang = resolved_language if resolved_language in {"en-IN", "hi-IN"} else "en-IN"
        audio = synthesize_speech(
            text,
            speaking_rate=max(-15, min(15, speaking_rate)),
            language=ms_lang,
        )
        return {
            "audio_url": "data:audio/wav;base64,"
            + base64.b64encode(audio).decode("ascii"),
            "provider": "microsoft-fallback" if selected_provider in {"sarvam", "edge"} else "microsoft",
            "language": ms_lang,
            "fallback_reason": reason if selected_provider in {"sarvam", "edge"} else None,
        }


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
    logging.info(
        "Vision TTS chain ready: Sarvam Bulbul configured=%s -> Edge TTS backup=%s -> Microsoft local TTS",
        is_sarvam_configured(),
        is_edge_tts_available(),
    )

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
