import re
import threading
from typing import Dict, List, Optional

from automation import computer_control
from automation.browser_tool import parse_open_command

_task_lock = threading.Lock()
_active_tasks: Dict[str, dict] = {}


def set_task_state(session_id: str, status: str, steps: List[dict], current_step: str = "") -> None:
    with _task_lock:
        _active_tasks[session_id] = {
            "status": status,
            "current_step": current_step,
            "steps": steps,
        }


def get_task_state(session_id: str) -> dict:
    with _task_lock:
        return dict(_active_tasks.get(session_id, {"status": "idle", "current_step": "", "steps": []}))


def _split_compound_clauses(text: str) -> List[str]:
    parts = re.split(r"\s+(?:and then|then|aur|and)\s+", (text or "").strip(), flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _execute_single_action(clause: str) -> Optional[computer_control.ActionResult]:
    lower = clause.lower().strip()

    # Cursor move: "move cursor to 400 300" or "move mouse to 400, 300"
    m_move = re.match(r"^(?:move\s+(?:cursor|mouse)\s+(?:to\s+)?)(-?\d+)\s*[, ]\s*(-?\d+)$", lower)
    if m_move:
        return computer_control.move_cursor(int(m_move.group(1)), int(m_move.group(2)))

    # Click: "click at 400 300" or "click" or "double click"
    m_click_at = re.match(r"^(?:(double|right)\s+)?click(?:\s+at)?\s+(-?\d+)\s*[, ]\s*(-?\d+)$", lower)
    if m_click_at:
        kind = m_click_at.group(1) or "left"
        clicks = 2 if kind == "double" else 1
        button = "right" if kind == "right" else "left"
        return computer_control.click_at(int(m_click_at.group(2)), int(m_click_at.group(3)), button=button, clicks=clicks)
    if lower in ("click", "left click", "double click", "right click"):
        clicks = 2 if "double" in lower else 1
        button = "right" if "right" in lower else "left"
        return computer_control.click_at(button=button, clicks=clicks)

    # Type text: "type hello world"
    m_type = re.match(r"^type\s+(.+)$", clause.strip(), flags=re.IGNORECASE)
    if m_type:
        return computer_control.type_text(m_type.group(1).strip().strip('"').strip("'"))

    # Press key/hotkey: "press enter" or "press ctrl+c"
    m_key = re.match(r"^press\s+([a-z0-9_+]+)$", lower)
    if m_key:
        return computer_control.press_key(m_key.group(1))

    # Scroll: "scroll down" / "scroll up 500"
    m_scroll = re.match(r"^scroll\s+(up|down)(?:\s+(\d+))?$", lower)
    if m_scroll:
        return computer_control.scroll_page(m_scroll.group(1), int(m_scroll.group(2) or 400))

    # Focus window: "switch to chrome" / "focus notepad"
    m_focus = re.match(r"^(?:focus|switch\s+to)\s+(.+)$", lower)
    if m_focus:
        return computer_control.focus_window(m_focus.group(1))

    # Open app or website: "chrome kholo" / "open chrome" / "github open karo"
    normalized_open = lower
    site_first = re.match(r"^([a-z0-9 ._-]+?)\s+(?:open\s+karo|kholo|khol\s+do|open)$", normalized_open)
    if site_first:
        normalized_open = f"open {site_first.group(1).strip()}"

    if normalized_open.startswith("open "):
        target = normalized_open[5:].strip()
        if target in computer_control.APP_COMMANDS:
            return computer_control.open_application(target)
        url = parse_open_command(normalized_open)
        if url:
            return computer_control.open_website(url)

    return None


def try_execute_workflow(text: str, session_id: str = "default") -> Optional[dict]:
    """Execute single or multi-step computer workflows with verification and safety gates."""
    raw = (text or "").strip()
    if not raw:
        return None

    # Handle confirmation of a pending sensitive action
    if re.fullmatch(r"(?:confirm|yes|haan|ha)\s+(?:action|it|proceed)", raw.lower()):
        pending = computer_control.pop_pending_confirmation(session_id)
        if not pending:
            return {"reply": "No pending action confirmation found or it expired."}
        raw = pending
    elif computer_control.requires_confirmation(raw):
        computer_control.store_pending_confirmation(session_id, raw)
        return {
            "reply": (
                f"Confirmation required before executing a sensitive action: '{raw}'. "
                "Reply 'confirm action' to proceed, or 'stop' to cancel."
            ),
            "requires_confirmation": True,
        }

    clauses = _split_compound_clauses(raw)
    if not clauses:
        return None

    # Check if at least one clause is a computer/browser action
    probe_results = []
    computer_control.clear_stop()
    steps = [{"step": idx + 1, "instruction": c, "status": "pending"} for idx, c in enumerate(clauses)]
    set_task_state(session_id, "running", steps, clauses[0])

    executed_any = False
    all_ok = True
    url_opened = None
    for idx, clause in enumerate(clauses):
        if computer_control.is_stop_requested():
            steps[idx]["status"] = "stopped"
            all_ok = False
            break
        set_task_state(session_id, "running", steps, clause)
        res = _execute_single_action(clause)
        if res is None:
            if not executed_any:
                set_task_state(session_id, "idle", [], "")
                return None
            steps[idx]["status"] = "skipped"
            steps[idx]["detail"] = "No matching local action handler for this step."
            all_ok = False
            continue
        executed_any = True
        steps[idx]["status"] = "completed" if res.ok else "failed"
        steps[idx]["detail"] = res.detail
        steps[idx]["verified"] = res.verified
        if res.data and res.data.get("url"):
            url_opened = res.data["url"]
        if not res.ok:
            all_ok = False
            break
        probe_results.append(res)

    if not executed_any:
        set_task_state(session_id, "idle", [], "")
        return None

    final_status = "completed" if all_ok else "partial"
    set_task_state(session_id, final_status, steps, "")
    lines = [
        f"{'✓' if s['status'] == 'completed' else '✗'} Step {s['step']}: {s['instruction']} — {s.get('detail', s['status'])}"
        for s in steps
    ]
    summary_prefix = "Task completed and verified:" if all_ok else "Task partially completed / stopped:"
    payload = {
        "reply": f"{summary_prefix}\n" + "\n".join(lines),
        "task_report": {
            "status": final_status,
            "steps": steps,
            "verified": all_ok,
        },
    }
    if url_opened:
        payload["url"] = url_opened
    return payload
