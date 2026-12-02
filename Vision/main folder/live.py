import ctypes
import os
import re
import subprocess
import threading
import time
from ctypes import wintypes

from command import parse_open_command


WINDOWS_APPS = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "file explorer": ["explorer.exe"],
    "explorer": ["explorer.exe"],
    "paint": ["mspaint.exe"],
}
SHUTDOWN_CONFIRM_WINDOW = 30
_pending_shutdowns = {}
_shutdown_lock = threading.Lock()


def _normalize(text):
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _normalize_open_phrase(text):
    text = _normalize(text)
    site_first = re.match(
        r"^(youtube|you tube|yt|google|bing|github)\s+(?:open|khol(?:o|do)?)(.*)$",
        text,
    )
    if site_first:
        site = "youtube" if site_first.group(1) in {"you tube", "yt"} else site_first.group(1)
        tail = site_first.group(2).strip()
        tail = re.sub(r"^(?:karo|kar do|kar lo)\b", "", tail).strip()
        tail = re.sub(r"^(?:aur|and)\s+", "and ", tail)
        tail = re.sub(r"^and\s+(?:ye|this)\s+", "and ", tail)
        tail = re.sub(r"\bsearch\s+karo\b", "search for", tail)
        if tail and not re.match(r"^(?:and|aur)\b", tail):
            tail = "and " + tail
        return f"open {site} {tail}".strip()

    text = re.sub(r"^open\s+you tube\b", "open youtube", text)
    text = re.sub(r"^open\s+yt\b", "open youtube", text)
    text = re.sub(r"\bsearch\s+karo\b", "search for", text)
    return text


def _open_windows():
    if os.name != "nt":
        return None

    user32 = ctypes.windll.user32
    titles = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def collect_window(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        value = title.value.strip()
        if value and value not in titles:
            titles.append(value)
        return True

    user32.EnumWindows(callback_type(collect_window), 0)
    return titles


def _is_shutdown_request(text):
    return bool(re.search(
        r"\b(?:shut\s*down|turn\s+off)\b.*\b(?:laptop|computer|pc|system|it|my)\b|"
        r"\b(?:laptop|computer|pc|system)\s+(?:ko\s+)?(?:band|shutdown|shut\s*down)\b|"
        r"\bshutdown\s+(?:my\s+)?(?:laptop|computer|pc)\b",
        text,
    ))


def handle_live_command(text, session_id="default"):
    """Run supported local actions; return None when the request needs a chat reply."""
    normalized = _normalize(text)
    session_id = str(session_id or "default")

    if not normalized:
        return {"reply": "Live command sunai nahi diya. Dobara boliye."}

    if re.fullmatch(r"(?:confirm|yes|haan|ha)\s+(?:shutdown|shut down|laptop band)", normalized):
        with _shutdown_lock:
            expires_at = _pending_shutdowns.pop(session_id, 0)
        if expires_at < time.monotonic():
            return {"reply": "Shutdown confirmation expire ho gayi. Pehle shutdown request dobara boliye."}
        if os.name != "nt":
            return {"reply": "Laptop shutdown command sirf Windows par supported hai."}
        try:
            subprocess.run(["shutdown", "/s", "/t", "60"], check=True, capture_output=True, text=True)
            return {"reply": "Windows shutdown 60 seconds mein schedule hai. Rokne ke liye 'cancel shutdown' boliye."}
        except (OSError, subprocess.CalledProcessError) as exc:
            return {"reply": f"Shutdown schedule nahi hua: {exc}"}

    if re.search(r"\b(?:cancel|abort)\s+shutdown\b|\bshutdown\s+cancel\b", normalized):
        with _shutdown_lock:
            _pending_shutdowns.pop(session_id, None)
        if os.name != "nt":
            return {"reply": "Shutdown cancellation sirf Windows par supported hai."}
        try:
            subprocess.run(["shutdown", "/a"], check=True, capture_output=True, text=True)
            return {"reply": "Scheduled shutdown cancel kar diya."}
        except (OSError, subprocess.CalledProcessError):
            return {"reply": "Koi scheduled shutdown nahi mila, ya Windows usse cancel nahi kar saka."}

    if _is_shutdown_request(normalized):
        with _shutdown_lock:
            _pending_shutdowns[session_id] = time.monotonic() + SHUTDOWN_CONFIRM_WINDOW
        return {
            "reply": "Laptop shutdown karne se pehle confirm karein: 'confirm shutdown' boliye. "
            "Main bina confirmation shutdown nahi karunga."
        }

    if any(phrase in normalized for phrase in (
        "what is open", "what's open", "what is currently open", "open windows",
        "which windows are open", "laptop par kya open", "laptop mein kya open",
        "mere laptop par abhi kya", "abhi laptop par kya",
    )):
        titles = _open_windows()
        if titles is None:
            return {"reply": "Open-window details is device par available nahi hain; Windows laptop par try karein."}
        if not titles:
            return {"reply": "Koi visible open window nahi mili."}
        visible_titles = titles[:20]
        listing = "\n".join(f"- {title}" for title in visible_titles)
        extra = f"\n- Aur {len(titles) - 20} windows" if len(titles) > 20 else ""
        return {"reply": "Abhi visible open windows:\n" + listing + extra}

    normalized = _normalize_open_phrase(normalized)
    open_match = re.match(r"^open\s+(.+)$", normalized)
    if open_match:
        target = re.sub(r"\s+website$", "", open_match.group(1)).strip()
        app_command = WINDOWS_APPS.get(target)
        if app_command:
            if os.name != "nt":
                return {"reply": "Is Windows app ko sirf Windows laptop par khol sakta hoon."}
            try:
                subprocess.Popen(app_command)
                return {"reply": f"{target.title()} open kar diya."}
            except OSError as exc:
                return {"reply": f"{target.title()} open nahi hua: {exc}"}

        url = parse_open_command(normalized)
        if url:
            try:
                opened = __import__("webbrowser").open(url, new=2, autoraise=True)
            except Exception:
                opened = False
            hostname = re.sub(r"^https?://", "", url).split("/", 1)[0]
            reply = f"{hostname} browser mein khol diya." if opened else "Website khol nahi saka."
            return {"reply": reply, "url": url, "opened": opened}

    return None
