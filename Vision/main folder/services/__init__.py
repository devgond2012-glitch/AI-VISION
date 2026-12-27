"""Reusable application services separated from Flask routes and UI."""

from automation.benchmark_runner import run_local_core_suite
from automation.browser_tool import handle_open_command
from automation.computer_control import (
    ActionResult,
    click_at,
    clear_stop,
    focus_window,
    is_stop_requested,
    list_open_windows,
    move_cursor,
    open_application,
    open_website,
    press_key,
    request_stop,
    requires_confirmation,
    scroll_page,
    type_text,
)
from automation.live_control import handle_live_command, handle_utility_command
from automation.tool_sandbox import (
    SandboxToolResult,
    analyze_code_snippet,
    evaluate_math,
    validate_json,
)
from automation.workspace_inspector import (
    WorkspaceUnavailableError,
    build_workspace_snapshot,
    resolve_workspace_root,
)
from services.document_service import (
    answer_document_question,
    extract_uploaded_document,
    generate_structured_document,
)

__all__ = [
    "ActionResult",
    "SandboxToolResult",
    "WorkspaceUnavailableError",
    "analyze_code_snippet",
    "answer_document_question",
    "build_workspace_snapshot",
    "clear_stop",
    "click_at",
    "evaluate_math",
    "extract_uploaded_document",
    "focus_window",
    "generate_structured_document",
    "handle_live_command",
    "handle_open_command",
    "handle_utility_command",
    "is_stop_requested",
    "list_open_windows",
    "move_cursor",
    "open_application",
    "open_website",
    "press_key",
    "request_stop",
    "requires_confirmation",
    "resolve_workspace_root",
    "run_local_core_suite",
    "scroll_page",
    "type_text",
    "validate_json",
]
