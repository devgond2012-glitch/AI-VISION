import base64
import ctypes
import hashlib
import os
import threading
import time
from dataclasses import asdict, dataclass
from io import BytesIO
from typing import List

from PIL import Image, ImageGrab

try:
    import psutil
except Exception:
    psutil = None

try:
    import pygetwindow as gw
except Exception:
    gw = None


_lock = threading.Lock()
_capture_enabled = False
_last_hash = None
_last_capture_at = 0.0


@dataclass(frozen=True)
class ScreenFrame:
    data_url: str
    width: int
    height: int
    desktop_width: int
    desktop_height: int
    changed: bool
    captured_at: float


def set_screen_observation(enabled: bool) -> dict:
    global _capture_enabled, _last_hash
    if not isinstance(enabled, bool):
        raise ValueError("Screen observation consent must be a boolean.")
    with _lock:
        _capture_enabled = enabled
        if not enabled:
            _last_hash = None
    return {"active": enabled}


def get_screen_status() -> dict:
    with _lock:
        return {
            "active": _capture_enabled,
            "last_capture_at": _last_capture_at,
            "changed": _last_hash is not None,
        }


def get_active_window() -> dict:
    if os.name != "nt":
        return {}
    try:
        user32 = ctypes.windll.user32
        handle = user32.GetForegroundWindow()
        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))
        title_length = user32.GetWindowTextLengthW(handle)
        title_buffer = ctypes.create_unicode_buffer(title_length + 1)
        user32.GetWindowTextW(handle, title_buffer, title_length)
        result = {"title": title_buffer.value.strip()}
        if psutil is not None:
            try:
                result["process"] = psutil.Process(process_id.value).name()
            except Exception:
                result["process_error"] = "Process name unavailable."
        if gw is not None:
            window = gw.getActiveWindow()
            if window is not None:
                left, top = int(window.left), int(window.top)
                result["bounds"] = {
                    "left": left,
                    "top": top,
                    "right": left + int(window.width),
                    "bottom": top + int(window.height),
                }
        return result
    except Exception:
        return {"error": "Active application could not be identified."}


def capture_screen_frame(force: bool = False) -> ScreenFrame:
    global _last_hash, _last_capture_at
    if os.name != "nt":
        raise RuntimeError("Desktop screen observation is currently supported on Windows.")
    with _lock:
        if not _capture_enabled:
            raise PermissionError("Screen observation is not active.")
    now = time.time()
    if not force and now - _last_capture_at < 1.0:
        raise RuntimeError("Wait before capturing another screen frame.")
    try:
        image = ImageGrab.grab()
    except Exception as exc:
        raise RuntimeError("The desktop screen could not be captured.") from exc
    desktop_width, desktop_height = image.size
    image.thumbnail((1280, 1280))
    if image.mode != "RGB":
        image = image.convert("RGB")
    digest = hashlib.sha256(image.tobytes()).hexdigest()
    changed = digest != _last_hash
    _last_hash = digest
    _last_capture_at = now
    output = BytesIO()
    image.save(output, format="JPEG", quality=78, optimize=True)
    data_url = "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    return ScreenFrame(
        data_url=data_url,
        width=image.width,
        height=image.height,
        desktop_width=desktop_width,
        desktop_height=desktop_height,
        changed=changed,
        captured_at=now,
    )


def capture_screen_context(force: bool = False) -> dict:
    frame = capture_screen_frame(force=force)
    ocr_text = ""
    ocr_error = ""
    try:
        import pytesseract
        image = Image.open(BytesIO(base64.b64decode(frame.data_url.split(",", 1)[1])))
        ocr_text = "\n".join(
            line.strip()
            for line in pytesseract.image_to_string(image).splitlines()
            if line.strip()
        )[:4000]
    except ImportError:
        ocr_error = "OCR is unavailable because pytesseract is not installed."
    except Exception:
        ocr_error = "OCR could not read this screen."
    return {
        "frame": asdict(frame),
        "ocr_text": ocr_text,
        "ocr_error": ocr_error,
        "active_window": get_active_window(),
    }
