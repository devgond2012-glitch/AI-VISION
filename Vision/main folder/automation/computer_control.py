import os
import re
import subprocess
import threading
import time
import webbrowser
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.05
except Exception:
    pyautogui = None

try:
    import pygetwindow as gw
except Exception:
    gw = None


_stop_event = threading.Event()
_confirm_lock = threading.Lock()
_pending_confirmations: Dict[str, dict] = {}

APP_COMMANDS = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "file explorer": ["explorer.exe"],
    "explorer": ["explorer.exe"],
    "paint": ["mspaint.exe"],
    "chrome": ["cmd", "/c", "start", "chrome"],
    "google chrome": ["cmd", "/c", "start", "chrome"],
    "edge": ["cmd", "/c", "start", "msedge"],
    "microsoft edge": ["cmd", "/c", "start", "msedge"],
    "vscode": ["cmd", "/c", "start", "code"],
    "vs code": ["cmd", "/c", "start", "code"],
}

SENSITIVE_ACTION_PATTERN = re.compile(
    r"\b(?:delete|remove\s+file|erase|format|purchase|buy\s+now|checkout|pay\s+|"
    r"send\s+email|send\s+message|publish|post\s+publicly|uninstall)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    action: str
    detail: str
    verified: bool = False
    data: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


def request_stop() -> None:
    _stop_event.set()


def clear_stop() -> None:
    _stop_event.clear()


def is_stop_requested() -> bool:
    return _stop_event.is_set()


def requires_confirmation(text: str) -> bool:
    return bool(SENSITIVE_ACTION_PATTERN.search(text or ""))


def store_pending_confirmation(session_id: str, command: str) -> None:
    with _confirm_lock:
        _pending_confirmations[session_id] = {
            "command": command,
            "expires_at": time.monotonic() + 60.0,
        }


def pop_pending_confirmation(session_id: str) -> Optional[str]:
    with _confirm_lock:
        item = _pending_confirmations.pop(session_id, None)
    if not item or item["expires_at"] < time.monotonic():
        return None
    return item["command"]


def list_open_windows() -> List[str]:
    if gw is not None:
        try:
            titles = [w.title.strip() for w in gw.getAllWindows() if getattr(w, "title", "").strip()]
            return list(dict.fromkeys(titles))[:25]
        except Exception:
            pass
    return []


def focus_window(title_query: str) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "focus_window", "Stopped by user.")
    if gw is None:
        return ActionResult(False, "focus_window", "Window management is unavailable.")
    needle = (title_query or "").strip().lower()
    if not needle:
        return ActionResult(False, "focus_window", "Window title is required.")
    try:
        matches = [w for w in gw.getAllWindows() if needle in (w.title or "").lower()]
        if not matches:
            return ActionResult(False, "focus_window", f"No open window matched '{title_query}'.")
        win = matches[0]
        if getattr(win, "isMinimized", False):
            win.restore()
        win.activate()
        return ActionResult(True, "focus_window", f"Focused window '{win.title}'.", verified=True)
    except Exception as exc:
        return ActionResult(False, "focus_window", f"Could not focus window: {exc}")


def move_cursor(x: int, y: int) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "move_cursor", "Stopped by user.")
    if pyautogui is None:
        return ActionResult(False, "move_cursor", "pyautogui is not available.")
    try:
        screen_w, screen_h = pyautogui.size()
        tx = max(0, min(int(x), screen_w - 1))
        ty = max(0, min(int(y), screen_h - 1))
        pyautogui.moveTo(tx, ty, duration=0.15)
        cx, cy = pyautogui.position()
        verified = abs(cx - tx) <= 4 and abs(cy - ty) <= 4
        return ActionResult(
            True,
            "move_cursor",
            f"Cursor moved to ({cx}, {cy}).",
            verified=verified,
            data={"x": cx, "y": cy},
        )
    except Exception as exc:
        return ActionResult(False, "move_cursor", f"Cursor move failed: {exc}")


def click_at(x: Optional[int] = None, y: Optional[int] = None, button: str = "left", clicks: int = 1) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "click", "Stopped by user.")
    if pyautogui is None:
        return ActionResult(False, "click", "pyautogui is not available.")
    try:
        if x is not None and y is not None:
            cur_x, cur_y = pyautogui.position()
            if abs(cur_x - int(x)) > 4 or abs(cur_y - int(y)) > 4:
                move_res = move_cursor(x, y)
                if not move_res.ok:
                    return move_res
        pyautogui.click(button=button, clicks=clicks, _pause=False)
        cx, cy = pyautogui.position()
        return ActionResult(True, "click", f"Clicked {button} button at ({cx}, {cy}).", verified=True, data={"x": cx, "y": cy})
    except Exception as exc:
        return ActionResult(False, "click", f"Click failed: {exc}")


def type_text(text: str, press_enter: bool = False) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "type_text", "Stopped by user.")
    if pyautogui is None:
        return ActionResult(False, "type_text", "pyautogui is not available.")
    content = str(text or "")
    if not content:
        return ActionResult(False, "type_text", "No text provided to type.")
    try:
        pyautogui.write(content, interval=0.01)
        if press_enter:
            pyautogui.press("enter")
        return ActionResult(True, "type_text", f"Typed {len(content)} characters.", verified=True)
    except Exception as exc:
        return ActionResult(False, "type_text", f"Typing failed: {exc}")


def press_key(key_name: str) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "press_key", "Stopped by user.")
    if pyautogui is None:
        return ActionResult(False, "press_key", "pyautogui is not available.")
    try:
        keys = [k.strip().lower() for k in str(key_name or "").split("+") if k.strip()]
        if not keys:
            return ActionResult(False, "press_key", "No key specified.")
        if len(keys) == 1:
            pyautogui.press(keys[0])
        else:
            pyautogui.hotkey(*keys)
        return ActionResult(True, "press_key", f"Pressed {'+'.join(keys)}.", verified=True)
    except Exception as exc:
        return ActionResult(False, "press_key", f"Key press failed: {exc}")


def scroll_page(direction: str = "down", amount: int = 400) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "scroll", "Stopped by user.")
    if pyautogui is None:
        return ActionResult(False, "scroll", "pyautogui is not available.")
    try:
        delta = abs(int(amount)) if str(direction).lower() == "up" else -abs(int(amount))
        pyautogui.scroll(delta)
        return ActionResult(True, "scroll", f"Scrolled {direction} by {abs(delta)}.", verified=True)
    except Exception as exc:
        return ActionResult(False, "scroll", f"Scroll failed: {exc}")


def open_application(app_name: str) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "open_app", "Stopped by user.")
    key = (app_name or "").strip().lower()
    cmd = APP_COMMANDS.get(key)
    if not cmd:
        return ActionResult(False, "open_app", f"Unsupported application '{app_name}'.")
    if os.name != "nt":
        return ActionResult(False, "open_app", "Desktop application launch is only supported on Windows.")
    try:
        subprocess.Popen(cmd, shell=False)
        time.sleep(0.3)
        return ActionResult(True, "open_app", f"Launched {app_name}.", verified=True)
    except OSError as exc:
        return ActionResult(False, "open_app", f"Failed to launch {app_name}: {exc}")


def open_website(url: str) -> ActionResult:
    if is_stop_requested():
        return ActionResult(False, "open_website", "Stopped by user.")
    try:
        opened = webbrowser.open(url, new=2, autoraise=True)
        return ActionResult(
            bool(opened),
            "open_website",
            f"Opened {url} in browser." if opened else f"Could not open {url}.",
            verified=bool(opened),
            data={"url": url},
        )
    except Exception as exc:
        return ActionResult(False, "open_website", f"Browser open failed: {exc}")
