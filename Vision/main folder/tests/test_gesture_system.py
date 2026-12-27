import sys
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import main  # noqa: F401
from automation import computer_control
from automation.gesture_classifier import GestureStateMachine, compute_finger_states
from automation.gesture_cursor import HandGestureCursorController
from core.app_factory import create_app


@dataclass
class _Lm:
    x: float
    y: float
    z: float = 0.0


def _make_hand(
    thumb_ext=False,
    thumb_dir="up",
    index_ext=False,
    middle_ext=False,
    ring_ext=False,
    pinky_ext=False,
    pinch=False,
    shift_x=0.0,
    mirror=False,
):
    """Build a synthetic 21-landmark hand fixture (supports mirrored/left-right hands)."""
    pts = [_Lm(0.5 + shift_x, 0.8) for _ in range(21)]
    pts[0] = _Lm(0.5 + shift_x, 0.80)  # wrist

    # Thumb: 1..4
    pts[1] = _Lm(0.44 + shift_x, 0.74)
    pts[2] = _Lm(0.40 + shift_x, 0.67)
    if thumb_ext:
        pts[3] = _Lm(0.34 + shift_x, 0.60 if thumb_dir == "up" else 0.74)
        pts[4] = _Lm(0.28 + shift_x, 0.52 if thumb_dir == "up" else 0.82)
    else:
        pts[3] = _Lm(0.45 + shift_x, 0.66)
        pts[4] = _Lm(0.50 + shift_x, 0.65)

    # Fingers: (mcp, pip, dip, tip)
    configs = [
        (5, 6, 7, 8, 0.45, index_ext),
        (9, 10, 11, 12, 0.50, middle_ext),
        (13, 14, 15, 16, 0.55, ring_ext),
        (17, 18, 19, 20, 0.60, pinky_ext),
    ]
    for mcp, pip, dip, tip, bx, ext in configs:
        pts[mcp] = _Lm(bx + shift_x, 0.58)
        if ext:
            pts[pip] = _Lm(bx + shift_x, 0.46)
            pts[dip] = _Lm(bx + shift_x, 0.36)
            pts[tip] = _Lm(bx + shift_x, 0.28)
        else:
            pts[pip] = _Lm(bx + shift_x, 0.53)
            pts[dip] = _Lm(bx + shift_x, 0.60)
            pts[tip] = _Lm(bx + shift_x, 0.66)

    if pinch:
        pts[4] = _Lm(0.45 + shift_x, 0.36)
        pts[8] = _Lm(0.455 + shift_x, 0.365)

    if mirror:
        pts = [_Lm(1.0 - p.x, p.y, p.z) for p in pts]
    return pts


class GestureSystemTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()

    # 1. Gesture Detection Tests (All 9 Gestures + Both Hands)
    def test_all_gestures_detected_for_right_and_left_hands(self):
        for mirror in (False, True):
            sm = GestureStateMachine(stability_frames=3)
            cases = [
                (_make_hand(True, "up", True, True, True, True, mirror=mirror), "OPEN_PALM"),
                (_make_hand(False, "up", False, False, False, False, mirror=mirror), "CLOSED_FIST"),
                (_make_hand(True, "up", False, False, False, False, mirror=mirror), "THUMB_UP"),
                (_make_hand(True, "down", False, False, False, False, mirror=mirror), "THUMB_DOWN"),
                (_make_hand(False, "up", True, False, False, False, mirror=mirror), "INDEX_FINGER"),
                (_make_hand(False, "up", True, True, False, False, mirror=mirror), "TWO_FINGERS"),
                (_make_hand(False, "up", True, True, False, False, pinch=True, mirror=mirror), "PINCH"),
            ]
            for idx, (lm, expected) in enumerate(cases):
                sm.reset()
                obs = None
                triggered = None
                base_t = 100.0 + idx * 10.0
                for f in range(3):
                    obs, triggered = sm.update(lm, now=base_t + f * 0.03)
                self.assertEqual(obs.gesture, expected, f"Failed for {expected} (mirror={mirror})")
                self.assertEqual(triggered, expected)
                self.assertGreaterEqual(obs.confidence, 0.5)

    def test_swipe_left_right_and_double_pinch(self):
        sm = GestureStateMachine(stability_frames=2)
        # Swipe Right
        t = 10.0
        triggered = None
        for sx in (-0.15, -0.05, 0.05, 0.16):
            _, trig = sm.update(_make_hand(True, "up", True, True, True, True, shift_x=sx), now=t)
            if trig in ("SWIPE_RIGHT", "SWIPE_LEFT"):
                triggered = trig
            t += 0.04
        self.assertEqual(triggered, "SWIPE_RIGHT")

        # Swipe Left
        sm.reset()
        triggered = None
        t = 20.0
        for sx in (0.15, 0.05, -0.05, -0.16):
            _, trig = sm.update(_make_hand(True, "up", True, True, True, True, shift_x=sx), now=t)
            if trig in ("SWIPE_RIGHT", "SWIPE_LEFT"):
                triggered = trig
            t += 0.04
        self.assertEqual(triggered, "SWIPE_LEFT")

        # Double Pinch
        sm.reset()
        pinch_lm = _make_hand(False, "up", True, True, False, False, pinch=True)
        open_lm = _make_hand(False, "up", True, False, False, False)
        _, t1 = sm.update(pinch_lm, now=30.00)
        _, t2 = sm.update(pinch_lm, now=30.03)
        self.assertEqual(t2, "PINCH")
        sm.update(open_lm, now=30.10)
        _, d1 = sm.update(pinch_lm, now=30.20)
        _, d2 = sm.update(pinch_lm, now=30.23)
        self.assertEqual(d2, "DOUBLE_PINCH")

    # 2. Stability & False Detection Tests
    def test_stability_rejects_single_frame_noise_and_respects_cooldown(self):
        sm = GestureStateMachine(stability_frames=3)
        palm = _make_hand(True, "up", True, True, True, True)
        # Single transient frame must NOT trigger
        _, trig1 = sm.update(palm, now=1.00)
        self.assertIsNone(trig1)
        _, trig2 = sm.update(palm, now=1.03)
        self.assertIsNone(trig2)
        _, trig3 = sm.update(palm, now=1.06)
        self.assertEqual(trig3, "OPEN_PALM")
        # Immediate next frame blocked by cooldown
        _, trig4 = sm.update(palm, now=1.10)
        self.assertIsNone(trig4)

    # 3. Command Execution & Verification Tests
    def test_all_mapped_commands_execute_and_report_status(self):
        ctrl = HandGestureCursorController()
        lm = _make_hand(False, "up", True, True, False, False)

        self.assertIn("activated", ctrl._execute_command("activate", lm, 1920, 1080))
        self.assertFalse(ctrl.get_status()["paused"])

        with patch("automation.gesture_cursor.pyautogui.moveTo") as mock_move:
            st = ctrl._execute_command("cursor_move", lm, 1920, 1080)
            self.assertIn("Executed: Cursor", st)
            mock_move.assert_called_once()

        with patch.object(computer_control, "click_at", return_value=computer_control.ActionResult(True, "click", "Clicked", verified=True)) as m_click:
            self.assertIn("Executed:", ctrl._execute_command("click", lm, 1920, 1080))
            self.assertIn("Executed: Double click", ctrl._execute_command("double_click", lm, 1920, 1080))
            self.assertEqual(m_click.call_count, 2)

        with patch.object(computer_control, "scroll_page", return_value=computer_control.ActionResult(True, "scroll", "Scrolled down", verified=True)) as m_scroll:
            self.assertIn("Executed:", ctrl._execute_command("scroll", lm, 1920, 1080, scroll_delta_y=0.05))
            m_scroll.assert_called_once()

        with patch.object(computer_control, "press_key", return_value=computer_control.ActionResult(True, "press_key", "Pressed", verified=True)) as m_key:
            self.assertIn("Alt+Left", ctrl._execute_command("previous", lm, 1920, 1080))
            self.assertIn("Alt+Right", ctrl._execute_command("next", lm, 1920, 1080))
            self.assertIn("Confirm", ctrl._execute_command("confirm", lm, 1920, 1080))
            self.assertIn("Cancel", ctrl._execute_command("cancel", lm, 1920, 1080))
            self.assertEqual(m_key.call_count, 4)

        # Pause blocks subsequent actions until Open Palm activates
        self.assertIn("paused", ctrl._execute_command("pause", lm, 1920, 1080))
        self.assertIn("Paused", ctrl._execute_command("click", lm, 1920, 1080))

    # 4. Mapping API & Integration Tests
    def test_custom_mapping_api_and_telemetry(self):
        r1 = self.client.get("/live/gesture/mapping")
        self.assertEqual(r1.status_code, 200)
        self.assertIn("PINCH", r1.get_json()["mapping"])

        r2 = self.client.post("/live/gesture/mapping", json={"PINCH": "double_click"})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()["mapping"]["PINCH"], "double_click")

        # Restore default
        self.client.post("/live/gesture/mapping", json={"PINCH": "click"})

        st = self.client.get("/live/gesture/status").get_json()
        for key in ("recognized_gesture", "confidence", "assigned_command", "execution_status", "latency_ms", "fps", "paused"):
            self.assertIn(key, st)

    # 5. Performance Benchmark Test
    def test_classifier_performance_throughput(self):
        sm = GestureStateMachine(stability_frames=3)
        lm = _make_hand(False, "up", True, False, False, False)
        t0 = time.perf_counter()
        for i in range(1000):
            sm.update(lm, now=100.0 + i * 0.01)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 250.0, f"1000 classifications took {elapsed_ms:.1f}ms")

    # 6. Index-Only Pinch, Continuous Hold, Hysteresis, Release & Distance Normalization
    def test_index_only_pinch_triggers_single_click_and_requires_release(self):
        sm = GestureStateMachine(stability_frames=3, pinch_stability_frames=2, pinch_cooldown=0.30)
        index_cursor = _make_hand(False, "up", True, False, False, False)
        index_only_pinch = _make_hand(False, "up", True, False, False, False, pinch=True)

        # Move cursor first with index finger
        obs, trig = sm.update(index_cursor, now=1.00)
        self.assertEqual(obs.gesture, "INDEX_FINGER")
        self.assertEqual(trig, "INDEX_FINGER")

        # Frame 1 of pinch -> PINCH_CANDIDATE (no click yet)
        obs1, trig1 = sm.update(index_only_pinch, now=1.03)
        self.assertEqual(obs1.gesture, "PINCH")
        self.assertEqual(sm.pinch_state, "PINCH_CANDIDATE")
        self.assertIsNone(trig1)

        # Frame 2 of pinch -> PINCHED -> triggers exactly 1 click!
        obs2, trig2 = sm.update(index_only_pinch, now=1.06)
        self.assertEqual(obs2.gesture, "PINCH")
        self.assertEqual(sm.pinch_state, "PINCHED")
        self.assertEqual(trig2, "PINCH")

        # Holding pinch for 10 more frames -> NO repeated clicks!
        for k in range(10):
            _, trig_hold = sm.update(index_only_pinch, now=1.10 + k * 0.03)
            self.assertIsNone(trig_hold)

        # Release fingers -> returns to INDEX_FINGER / IDLE
        obs_rel, _ = sm.update(index_cursor, now=1.60)
        self.assertEqual(obs_rel.gesture, "INDEX_FINGER")

        # Pinch again after cooldown -> triggers 2nd click!
        sm.update(index_only_pinch, now=2.10)
        _, trig_second = sm.update(index_only_pinch, now=2.13)
        self.assertEqual(trig_second, "PINCH")

    def test_pinch_normalized_across_camera_distances_and_click_execution(self):
        sm = GestureStateMachine(stability_frames=3, pinch_stability_frames=2)
        base_pinch = _make_hand(False, "up", True, False, False, False, pinch=True)
        for scale in (0.5, 1.0, 1.8):
            sm.reset()
            scaled = [_Lm(p.x * scale, p.y * scale, p.z) for p in base_pinch]
            sm.update(scaled, now=5.00)
            obs, trig = sm.update(scaled, now=5.03)
            self.assertEqual(obs.gesture, "PINCH")
            self.assertEqual(trig, "PINCH")

        ctrl = HandGestureCursorController()
        with patch.object(computer_control, "click_at", return_value=computer_control.ActionResult(True, "click", "Clicked left button", verified=True)) as mock_click:
            status = ctrl._execute_command("click", base_pinch, 1920, 1080)
            mock_click.assert_called_once()
            self.assertIn("Executed:", status)
            self.assertEqual(ctrl.get_status()["click_count"], 1)


if __name__ == "__main__":
    unittest.main()
