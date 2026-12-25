import logging
import threading
import time
from pathlib import Path
from typing import Dict, Optional

from automation import computer_control
from automation.gesture_classifier import (
    DEFAULT_GESTURE_COMMAND_MAP,
    SUPPORTED_COMMANDS,
    GestureStateMachine,
)
from core.config import RESOURCE_DIR

logger = logging.getLogger("vision.gesture")

try:
    import cv2
except Exception:
    cv2 = None

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_tasks
    from mediapipe.tasks.python import vision as mp_vision
except Exception:
    mp = None
    mp_tasks = None
    mp_vision = None

try:
    import pyautogui
    pyautogui.FAILSAFE = False
except Exception:
    pyautogui = None


def _resolve_model_path() -> Optional[Path]:
    candidates = [
        Path(RESOURCE_DIR) / "Gesture tech" / "hand_landmarker.task",
        Path(__file__).resolve().parent.parent.parent / "Gesture tech" / "hand_landmarker.task",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


class HandGestureCursorController:
    """Real-time local webcam hand-tracking and gesture command controller."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = False
        self._paused = False
        self._gestures_enabled = True
        self._thread: Optional[threading.Thread] = None
        self._cap = None
        self._landmarker = None
        self._latest_jpeg: Optional[bytes] = None
        self._feed_clients = 0
        self._hand_detected = False
        self._handedness = "Unknown"
        self._cursor_x = 0
        self._cursor_y = 0
        self._smooth_x: Optional[float] = None
        self._smooth_y: Optional[float] = None
        self._sensitivity = 1.35
        self._smoothing = 0.35
        self._margin_x = 0.14
        self._margin_y = 0.14
        self._calibrated = False
        self._last_norm_x: Optional[float] = None
        self._last_norm_y: Optional[float] = None
        self._recognized_gesture = "NONE"
        self._confidence = 0.0
        self._assigned_command = "none"
        self._execution_status = "Idle"
        self._feedback_label = "Idle"
        self._pinch_state = "IDLE"
        self._click_count = 0
        self._last_click_flash_until = 0.0
        self._latency_ms = 0.0
        self._error: Optional[str] = None
        self._fps = 0.0
        self._mapping: Dict[str, str] = dict(DEFAULT_GESTURE_COMMAND_MAP)
        self._state_machine = GestureStateMachine(stability_frames=3)

    def get_mapping(self) -> Dict[str, str]:
        with self._lock:
            return dict(self._mapping)

    def update_mapping(self, updates: dict) -> Dict[str, str]:
        if not isinstance(updates, dict):
            raise ValueError("Mapping payload must be a JSON object.")
        with self._lock:
            for gesture_key, command_name in updates.items():
                g_key = str(gesture_key or "").strip().upper()
                c_val = str(command_name or "").strip().lower()
                if g_key in DEFAULT_GESTURE_COMMAND_MAP and c_val in SUPPORTED_COMMANDS:
                    self._mapping[g_key] = c_val
            return dict(self._mapping)

    def register_feed_client(self, delta: int) -> None:
        with self._lock:
            self._feed_clients = max(0, self._feed_clients + delta)

    def get_status(self) -> dict:
        screen_w, screen_h = (1920, 1080)
        if pyautogui is not None:
            try:
                screen_w, screen_h = pyautogui.size()
            except Exception:
                pass
        with self._lock:
            return {
                "active": self._active,
                "paused": self._paused,
                "gestures_enabled": self._gestures_enabled,
                "hand_detected": self._hand_detected,
                "handedness": self._handedness,
                "recognized_gesture": self._recognized_gesture,
                "confidence": self._confidence,
                "assigned_command": self._assigned_command,
                "execution_status": self._execution_status,
                "feedback_label": self._feedback_label,
                "pinch_state": self._pinch_state,
                "click_count": self._click_count,
                "pinch_activate_ratio": self._state_machine.pinch_activate_ratio,
                "pinch_release_ratio": self._state_machine.pinch_release_ratio,
                "latency_ms": round(self._latency_ms, 1),
                "cursor_x": self._cursor_x,
                "cursor_y": self._cursor_y,
                "screen_width": screen_w,
                "screen_height": screen_h,
                "sensitivity": self._sensitivity,
                "smoothing": self._smoothing,
                "calibrated": self._calibrated,
                "fps": round(self._fps, 1),
                "mapping": dict(self._mapping),
                "error": self._error,
                "dependencies_ready": bool(
                    cv2 is not None
                    and mp_vision is not None
                    and pyautogui is not None
                    and _resolve_model_path() is not None
                ),
            }

    def update_settings(
        self,
        sensitivity: Optional[float] = None,
        smoothing: Optional[float] = None,
        gestures_enabled: Optional[bool] = None,
        pinch_activate_ratio: Optional[float] = None,
        pinch_release_ratio: Optional[float] = None,
        pinch_cooldown: Optional[float] = None,
    ) -> dict:
        with self._lock:
            if sensitivity is not None:
                self._sensitivity = max(0.5, min(3.0, float(sensitivity)))
            if smoothing is not None:
                self._smoothing = max(0.05, min(0.9, float(smoothing)))
            if gestures_enabled is not None:
                self._gestures_enabled = bool(gestures_enabled)
            self._state_machine.configure_pinch(
                activate_ratio=pinch_activate_ratio,
                release_ratio=pinch_release_ratio,
                cooldown=pinch_cooldown,
            )
        return self.get_status()

    def calibrate(self) -> dict:
        with self._lock:
            if self._last_norm_x is not None and self._last_norm_y is not None:
                dx = abs(self._last_norm_x - 0.5)
                dy = abs(self._last_norm_y - 0.5)
                self._margin_x = max(0.06, min(0.28, 0.42 - dx * 0.5))
                self._margin_y = max(0.06, min(0.28, 0.42 - dy * 0.5))
            else:
                self._margin_x = 0.14
                self._margin_y = 0.14
            self._calibrated = True
            self._smooth_x = None
            self._smooth_y = None
        return self.get_status()

    def start(
        self,
        sensitivity: Optional[float] = None,
        smoothing: Optional[float] = None,
        gestures_enabled: Optional[bool] = None,
    ) -> dict:
        if cv2 is None or mp_vision is None or pyautogui is None:
            with self._lock:
                self._error = "Hand gesture control requires opencv-python, mediapipe, and pyautogui."
            return self.get_status()
        model_path = _resolve_model_path()
        if model_path is None:
            with self._lock:
                self._error = "Hand landmarker model (hand_landmarker.task) was not found."
            return self.get_status()

        self.update_settings(
            sensitivity=sensitivity,
            smoothing=smoothing,
            gestures_enabled=gestures_enabled,
        )
        with self._lock:
            if self._active:
                return self.get_status()
            self._error = None
            self._paused = False
            self._hand_detected = False
            self._handedness = "Unknown"
            self._recognized_gesture = "NONE"
            self._confidence = 0.0
            self._assigned_command = "none"
            self._execution_status = "Starting camera..."
            self._smooth_x = None
            self._smooth_y = None
            self._state_machine.reset()

        cap = cv2.VideoCapture(0)
        if not cap or not cap.isOpened():
            if cap:
                cap.release()
            with self._lock:
                self._error = "Could not open webcam. Check camera permissions or if another app is using it."
                self._execution_status = "Camera error"
            return self.get_status()

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, 30)

        try:
            options = mp_vision.HandLandmarkerOptions(
                base_options=mp_tasks.BaseOptions(model_asset_path=str(model_path)),
                running_mode=mp_vision.RunningMode.VIDEO,
                num_hands=1,
                min_hand_detection_confidence=0.55,
                min_hand_presence_confidence=0.55,
                min_tracking_confidence=0.55,
            )
            landmarker = mp_vision.HandLandmarker.create_from_options(options)
        except Exception as exc:
            cap.release()
            with self._lock:
                self._error = f"Could not initialize MediaPipe HandLandmarker: {exc}"
                self._execution_status = "Model error"
            return self.get_status()

        with self._lock:
            self._cap = cap
            self._landmarker = landmarker
            self._active = True
            self._execution_status = "Active"
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
        return self.get_status()

    def stop(self) -> dict:
        with self._lock:
            self._active = False
            thread = self._thread
        if thread and thread.is_alive() and threading.current_thread() is not thread:
            thread.join(timeout=1.5)
        self._cleanup_resources()
        return self.get_status()

    def _cleanup_resources(self) -> None:
        with self._lock:
            cap = self._cap
            landmarker = self._landmarker
            self._cap = None
            self._landmarker = None
            self._thread = None
            self._hand_detected = False
            self._latest_jpeg = None
            self._smooth_x = None
            self._smooth_y = None
            self._recognized_gesture = "NONE"
            self._confidence = 0.0
            self._assigned_command = "none"
            self._execution_status = "Stopped"
            self._state_machine.reset()
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        if landmarker is not None:
            try:
                landmarker.close()
            except Exception:
                pass

    def _map_coordinate(self, norm_val: float, margin: float, sensitivity: float, span: int) -> float:
        low = margin
        high = 1.0 - margin
        clamped = max(low, min(high, norm_val))
        ratio = (clamped - low) / max(0.05, high - low)
        centered = 0.5 + (ratio - 0.5) * sensitivity
        return max(0.0, min(float(span - 1), centered * span))

    def _execute_command(self, command: str, landmarks, screen_w: int, screen_h: int, scroll_delta_y: float = 0.0) -> str:
        """Execute a mapped command and return a verified execution status string."""
        with self._lock:
            paused = self._paused
            sens = self._sensitivity
            smooth = self._smoothing
            mx = self._margin_x
            my = self._margin_y
            cx, cy = self._cursor_x, self._cursor_y

        if command == "activate":
            with self._lock:
                self._paused = False
            return "Executed: Gesture control activated"

        if command == "pause":
            with self._lock:
                self._paused = True
            return "Executed: Gesture control paused"

        if paused or command == "none":
            return "Paused (show Open Palm to resume)" if paused else "Ignored (no command)"

        if command == "cursor_move":
            tip = landmarks[8]
            target_x = self._map_coordinate(tip.x, mx, sens, screen_w)
            target_y = self._map_coordinate(tip.y, my, sens, screen_h)
            with self._lock:
                self._last_norm_x = tip.x
                self._last_norm_y = tip.y
                if self._smooth_x is None or self._smooth_y is None:
                    self._smooth_x = target_x
                    self._smooth_y = target_y
                else:
                    dx = target_x - self._smooth_x
                    dy = target_y - self._smooth_y
                    if (dx * dx + dy * dy) < 4.0:
                        return f"Executed: Cursor -> ({self._cursor_x}, {self._cursor_y})"
                    alpha = max(0.05, min(0.95, 1.0 - smooth))
                    self._smooth_x += alpha * dx
                    self._smooth_y += alpha * dy
                ix = int(round(self._smooth_x))
                iy = int(round(self._smooth_y))
                self._cursor_x = ix
                self._cursor_y = iy
            try:
                pyautogui.moveTo(ix, iy, _pause=False)
                return f"Executed: Cursor -> ({ix}, {iy})"
            except Exception as exc:
                return f"Failed: Cursor move ({exc})"

        if command == "click":
            computer_control.clear_stop()
            res = computer_control.click_at(cx, cy, button="left", clicks=1)
            if res.ok:
                with self._lock:
                    self._click_count += 1
                    self._last_click_flash_until = time.monotonic() + 0.35
                logger.info("Gesture click executed at (%d, %d)", cx, cy)
            return f"Executed: {res.detail}" if res.ok else f"Failed: {res.detail}"

        if command == "double_click":
            computer_control.clear_stop()
            res = computer_control.click_at(cx, cy, button="left", clicks=2)
            if res.ok:
                with self._lock:
                    self._click_count += 1
                    self._last_click_flash_until = time.monotonic() + 0.35
                logger.info("Gesture double-click executed at (%d, %d)", cx, cy)
            return f"Executed: Double click at ({cx}, {cy})" if res.ok else f"Failed: {res.detail}"

        if command == "scroll":
            if abs(scroll_delta_y) < 0.004:
                return "Tracking: Two-finger scroll ready"
            direction = "up" if scroll_delta_y < 0 else "down"
            amount = max(120, min(700, int(abs(scroll_delta_y) * 4500)))
            computer_control.clear_stop()
            res = computer_control.scroll_page(direction=direction, amount=amount)
            return f"Executed: {res.detail}" if res.ok else f"Failed: {res.detail}"

        if command == "previous":
            computer_control.clear_stop()
            res = computer_control.press_key("alt+left")
            return "Executed: Previous (Alt+Left)" if res.ok else f"Failed: {res.detail}"

        if command == "next":
            computer_control.clear_stop()
            res = computer_control.press_key("alt+right")
            return "Executed: Next (Alt+Right)" if res.ok else f"Failed: {res.detail}"

        if command == "confirm":
            computer_control.clear_stop()
            res = computer_control.press_key("enter")
            return "Executed: Confirm (Enter)" if res.ok else f"Failed: {res.detail}"

        if command == "cancel":
            computer_control.clear_stop()
            res = computer_control.press_key("esc")
            return "Executed: Cancel (Esc)" if res.ok else f"Failed: {res.detail}"

        return f"Unknown command: {command}"

    def _run_loop(self) -> None:
        screen_w, screen_h = pyautogui.size()
        last_ts_ms = 0
        frame_counter = 0
        fps_start = time.perf_counter()
        consecutive_read_failures = 0

        try:
            while True:
                t_frame_start = time.perf_counter()
                with self._lock:
                    if not self._active or self._cap is None or self._landmarker is None:
                        break
                    cap = self._cap
                    landmarker = self._landmarker
                    gestures_on = self._gestures_enabled
                    need_jpeg = self._feed_clients > 0
                    mapping = dict(self._mapping)

                ok, frame = cap.read()
                if not ok or frame is None:
                    consecutive_read_failures += 1
                    if consecutive_read_failures >= 30:
                        with self._lock:
                            self._error = "Webcam disconnected or stopped sending frames."
                            self._execution_status = "Camera disconnected"
                            self._feedback_label = "Camera Disconnected"
                        break
                    time.sleep(0.015)
                    continue
                consecutive_read_failures = 0

                frame = cv2.flip(frame, 1)
                # Lightweight dim-lighting compensation
                if frame.mean() < 55:
                    frame = cv2.convertScaleAbs(frame, alpha=1.35, beta=18)

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                ts_ms = int(time.monotonic() * 1000)
                if ts_ms <= last_ts_ms:
                    ts_ms = last_ts_ms + 1
                last_ts_ms = ts_ms

                result = landmarker.detect_for_video(mp_image, ts_ms)
                detected = bool(result and result.hand_landmarks)

                if detected:
                    landmarks = result.hand_landmarks[0]
                    handedness = "Unknown"
                    if getattr(result, "handedness", None) and result.handedness[0]:
                        handedness = result.handedness[0][0].category_name or "Unknown"

                    if gestures_on:
                        obs, triggered = self._state_machine.update(landmarks)
                        cmd = mapping.get(triggered or obs.gesture, "none")
                        if triggered:
                            exec_status = self._execute_command(
                                cmd, landmarks, screen_w, screen_h, scroll_delta_y=obs.scroll_delta_y
                            )
                        else:
                            exec_status = "Stabilizing..." if obs.is_discrete else "Tracking"
                        rec_gesture = triggered or obs.gesture
                        conf = obs.confidence
                    else:
                        rec_gesture = "CURSOR_ONLY"
                        conf = 1.0
                        cmd = "cursor_move"
                        exec_status = self._execute_command("cursor_move", landmarks, screen_w, screen_h)

                    with self._lock:
                        self._hand_detected = True
                        self._handedness = handedness
                        self._recognized_gesture = rec_gesture
                        self._confidence = conf
                        self._assigned_command = cmd
                        self._execution_status = exec_status
                        self._pinch_state = self._state_machine.pinch_state
                        if self._paused:
                            self._feedback_label = "Paused (Open Palm to resume)"
                        elif time.monotonic() < self._last_click_flash_until:
                            self._feedback_label = "Click Triggered"
                        elif rec_gesture in ("PINCH", "DOUBLE_PINCH") or self._pinch_state in ("PINCH_CANDIDATE", "PINCHED"):
                            self._feedback_label = "Pinch Detected"
                        elif rec_gesture == "INDEX_FINGER" or cmd == "cursor_move":
                            self._feedback_label = "Cursor Active"
                        else:
                            self._feedback_label = "Hand Detected"

                    if need_jpeg:
                        h, w, _ = frame.shape
                        for lm in landmarks:
                            cv2.circle(frame, (int(lm.x * w), int(lm.y * h)), 3, (255, 220, 40), -1)
                        tip = landmarks[8]
                        thumb_tip = landmarks[4]
                        tx, ty = int(thumb_tip.x * w), int(thumb_tip.y * h)
                        ix_px, iy_px = int(tip.x * w), int(tip.y * h)
                        is_pinch_visual = self._state_machine.pinch_state in ("PINCH_CANDIDATE", "PINCHED")
                        cv2.line(frame, (tx, ty), (ix_px, iy_px), (20, 255, 120) if is_pinch_visual else (120, 180, 255), 2)
                        cv2.circle(frame, (ix_px, iy_px), 9 if is_pinch_visual else 7, (20, 255, 120) if is_pinch_visual else (20, 255, 180), 2)
                        if time.monotonic() < self._last_click_flash_until:
                            cv2.circle(frame, ((tx + ix_px) // 2, (ty + iy_px) // 2), 18, (0, 255, 255), 3)
                else:
                    self._state_machine.reset()
                    with self._lock:
                        self._hand_detected = False
                        self._smooth_x = None
                        self._smooth_y = None
                        self._recognized_gesture = "NONE"
                        self._confidence = 0.0
                        self._assigned_command = "none"
                        self._execution_status = "Tracking lost"
                        self._pinch_state = "IDLE"
                        self._feedback_label = "Tracking Lost"

                if need_jpeg:
                    with self._lock:
                        label = (
                            f"{self._feedback_label} | {self._recognized_gesture} ({int(self._confidence * 100)}%)"
                            if detected
                            else "Tracking Lost"
                        )
                    cv2.putText(
                        frame,
                        label[:52],
                        (12, 28),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (30, 235, 160) if detected else (80, 120, 255),
                        2,
                    )
                    enc_ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                    if enc_ok:
                        with self._lock:
                            self._latest_jpeg = buf.tobytes()

                latency_ms = (time.perf_counter() - t_frame_start) * 1000.0
                frame_counter += 1
                elapsed = time.perf_counter() - fps_start
                with self._lock:
                    self._latency_ms = latency_ms
                    if elapsed >= 1.0:
                        self._fps = frame_counter / elapsed
                        frame_counter = 0
                        fps_start = time.perf_counter()

                time.sleep(0.005)
        except Exception as exc:
            logger.exception("Hand gesture loop error")
            with self._lock:
                self._error = str(exc)
                self._execution_status = f"Error: {exc}"
        finally:
            with self._lock:
                self._active = False
            self._cleanup_resources()

    def get_latest_frame(self) -> Optional[bytes]:
        with self._lock:
            return self._latest_jpeg


gesture_controller = HandGestureCursorController()
