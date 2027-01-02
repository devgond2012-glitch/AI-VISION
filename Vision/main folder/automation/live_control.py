import ast
import ctypes
from datetime import datetime
import math
import operator
import os
import platform
import re
import subprocess
import threading
import time
from ctypes import wintypes

import psutil

from ai_engine.task_engine import cancel_pending_screen_command, try_execute_workflow
from automation import computer_control
from automation.browser_tool import parse_open_command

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


def _calculate(expression):
    expression = re.sub(r"\bmultiplied by\b|\btimes\b", "*", expression)
    expression = re.sub(r"\bdivided by\b|\bdivide\b|\bover\b", "/", expression)
    expression = re.sub(r"\bplus\b", "+", expression)
    expression = re.sub(r"\bminus\b", "-", expression)
    expression = expression.replace("^", "**").strip()
    if not expression or len(expression) > 200:
        raise ValueError("Calculation is empty or too long.")

    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = node.value
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = evaluate(node.operand)
            value = operand if isinstance(node.op, ast.UAdd) else -operand
        elif isinstance(node, ast.BinOp) and type(node.op) in operators:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent must be between -100 and 100.")
            value = operators[type(node.op)](left, right)
        else:
            raise ValueError("Use numbers and basic arithmetic operators only.")

        if not isinstance(value, (int, float)):
            raise ValueError("Only real-number results are supported.")
        if isinstance(value, int) and value.bit_length() > 512:
            raise ValueError("Calculation result is too large.")
        if isinstance(value, float) and (not math.isfinite(value) or abs(value) > 1e100):
            raise ValueError("Calculation result is outside the supported range.")
        return value

    try:
        tree = ast.parse(expression, mode="eval")
        if sum(1 for _ in ast.walk(tree)) > 50:
            raise ValueError("Calculation is too complex.")
        result = evaluate(tree)
    except (SyntaxError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Check the expression and make sure you are not dividing by zero.") from exc

    if isinstance(result, float):
        result = round(result, 8)
        if result.is_integer():
            result = int(result)
    return str(result)


def _system_status():
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    details = [
        f"System: {platform.system()} {platform.release()}",
        f"CPU usage: {psutil.cpu_percent(interval=0.1):.0f}%",
        f"Memory usage: {memory.percent:.0f}% "
        f"({memory.available / (1024 ** 3):.1f} GB available)",
        f"Disk usage: {disk.percent:.0f}% "
        f"({disk.free / (1024 ** 3):.1f} GB free)",
    ]
    battery = psutil.sensors_battery()
    if battery is not None:
        charging = ", charging" if battery.power_plugged else ""
        details.append(f"Battery: {battery.percent:.0f}%{charging}")
    return "Device status:\n" + "\n".join(details)


def handle_utility_command(text):
    """Run safe local information and calculator commands, or return None."""
    normalized = _normalize(text)
    if not normalized:
        return None

    if re.fullmatch(r"(?:system(?:\s+(?:status|info))?|system usage|computer status|laptop status|pc status)", normalized):
        try:
            return {"reply": _system_status()}
        except (OSError, RuntimeError, psutil.Error) as exc:
            return {"reply": f"Device status nahi mil saka: {exc}"}

    if re.fullmatch(r"(?:date|today(?:'s)? date|what(?:'s| is) the date|what day is it)", normalized):
        return {"reply": datetime.now().strftime("Aaj %A, %d %B %Y hai.")}

    if re.fullmatch(r"(?:battery(?:\s+(?:status|percentage|level))?|laptop battery)", normalized):
        try:
            battery = psutil.sensors_battery()
        except (OSError, RuntimeError, NotImplementedError, psutil.Error) as exc:
            return {"reply": f"Battery status nahi mil saka: {exc}"}
        if battery is None:
            return {"reply": "Is device par battery status available nahi hai."}
        charging = "charging" if battery.power_plugged else "not charging"
        return {"reply": f"Battery {battery.percent:.0f}% hai, {charging}."}

    calculate_match = re.fullmatch(r"(?:calculate|compute|solve)\s+(.+)", normalized)
    has_url = re.search(
        r"(?:https?://|www\.)|(?:\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:[/:?#]|$))",
        normalized,
    )
    if calculate_match is None and not has_url:
        spoken_math = re.fullmatch(r"(?:what is\s+)?(.+)", normalized)
        if spoken_math and re.search(r"\d", spoken_math.group(1)) and re.search(
            r"\b(?:plus|minus|times|multiplied by|divided by|divide|over)\b|[+*/%^()]",
            spoken_math.group(1),
        ):
            calculate_match = spoken_math
    if calculate_match:
        try:
            return {"reply": f"Calculation result: {_calculate(calculate_match.group(1))}"}
        except ValueError as exc:
            return {"reply": f"Calculation nahi ho saki: {exc}"}

    return None


def handle_live_command(text, session_id="default"):
    """Run supported local actions; return None when the request needs a chat reply."""
    normalized = _normalize(text)
    session_id = str(session_id or "default")

    if not normalized:
        return {"reply": "Live command sunai nahi diya. Dobara boliye."}

    if normalized in ("stop", "stop action", "stop automation", "ruko", "band karo"):
        computer_control.request_stop()
        cancel_pending_screen_command(session_id)
        return {"reply": "Live automation rok diya gaya hai."}

    utility_result = handle_utility_command(normalized)
    if utility_result is not None:
        return utility_result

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

    workflow_result = try_execute_workflow(text, session_id=session_id)
    if workflow_result is not None:
        return workflow_result

    return None
