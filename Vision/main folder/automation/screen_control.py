import json
import re

from ai_engine.provider_router import execute_with_fallback
from automation import computer_control, screen_vision


class ScreenController:
    def read_screen(self) -> dict:
        if not screen_vision.get_screen_status()["active"]:
            raise PermissionError("Start Screen Observation before desktop control.")
        return screen_vision.capture_screen_context(force=True)

    def plan_next_action(self, instruction: str, context: dict) -> dict:
        frame = context["frame"]
        messages = [
            {
                "role": "system",
                "content": (
                    "Plan exactly one Windows desktop action for the screen image. "
                    "Return JSON only: status action/done/clarify, message, and action. "
                    "Use action types click, double_click, right_click, type_text, press_key, "
                    "scroll, or drag. Coordinates are frame pixels. Never expose credentials."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"User instruction: {instruction}\n"
                    f"Frame size: {frame['width']}x{frame['height']}\n"
                    f"Visible text: {context.get('ocr_text', '')}"
                ),
            },
        ]
        result = execute_with_fallback(
            primary="gemini",
            messages=messages,
            callers={},
            image_attachments=[frame["data_url"]],
            max_tokens=300,
        )
        candidate = result.text.strip()
        if candidate.startswith("```"):
            candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", candidate)
        plan = json.loads(candidate)
        if plan.get("status") not in {"action", "done", "clarify"}:
            raise ValueError("Screen planner returned an unsupported plan.")
        if plan["status"] == "action":
            action = plan.get("action")
            if not isinstance(action, dict) or action.get("type") not in {
                "click", "double_click", "right_click", "type_text",
                "press_key", "scroll", "drag",
            }:
                raise ValueError("Screen planner returned an unsupported action.")
            confidence = action.get("confidence")
            if (
                isinstance(confidence, bool)
                or not isinstance(confidence, (int, float))
                or confidence < 0.82
            ):
                raise ValueError("The target is not reliable enough to act on.")
        return plan

    def action_requires_confirmation(self, action: dict, instruction: str = "") -> bool:
        return bool(
            (action.get("type") == "press_key" and action.get("key") == "enter")
            or re.search(r"\b(send|submit|delete|remove|publish|pay|purchase)\b", instruction, re.I)
            or re.search(r"\b(send|submit|delete|remove|publish|pay|purchase)\b", action.get("target", ""), re.I)
        )

    def execute_action(self, action: dict, context: dict) -> computer_control.ActionResult:
        if not screen_vision.get_screen_status()["active"]:
            raise PermissionError("Screen control consent is not active.")
        kind = action["type"]
        frame = context["frame"]
        if kind in {"click", "double_click", "right_click"}:
            x = round(action["x"] * frame["desktop_width"] / frame["width"])
            y = round(action["y"] * frame["desktop_height"] / frame["height"])
            button = "right" if kind == "right_click" else "left"
            clicks = 2 if kind == "double_click" else 1
            return computer_control.click_at(x, y, button=button, clicks=clicks)
        if kind == "type_text":
            return computer_control.type_text(action["text"])
        if kind == "press_key":
            return computer_control.press_key(action["key"])
        if kind == "scroll":
            return computer_control.scroll_page(action["direction"], action["amount"])
        if kind == "drag":
            start = (
                round(action["from_x"] * frame["desktop_width"] / frame["width"]),
                round(action["from_y"] * frame["desktop_height"] / frame["height"]),
            )
            end = (
                round(action["to_x"] * frame["desktop_width"] / frame["width"]),
                round(action["to_y"] * frame["desktop_height"] / frame["height"]),
            )
            return computer_control.drag_to(*start, *end)
        return computer_control.ActionResult(False, kind, "Unsupported screen action.")


screen_controller = ScreenController()
