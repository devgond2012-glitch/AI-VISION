import math
import time
from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


DEFAULT_GESTURE_COMMAND_MAP: Dict[str, str] = {
    "OPEN_PALM": "activate",
    "CLOSED_FIST": "pause",
    "THUMB_UP": "confirm",
    "THUMB_DOWN": "cancel",
    "INDEX_FINGER": "cursor_move",
    "TWO_FINGERS": "scroll",
    "PINCH": "click",
    "DOUBLE_PINCH": "double_click",
    "SWIPE_LEFT": "previous",
    "SWIPE_RIGHT": "next",
}

SUPPORTED_COMMANDS = frozenset({
    "activate",
    "pause",
    "confirm",
    "cancel",
    "cursor_move",
    "scroll",
    "click",
    "double_click",
    "previous",
    "next",
    "none",
})


@dataclass(frozen=True)
class GestureObservation:
    gesture: str
    confidence: float
    finger_states: Tuple[int, int, int, int, int]
    pinch_ratio: float
    is_discrete: bool
    scroll_delta_y: float = 0.0


def _dist(a, b) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def compute_palm_size(landmarks) -> float:
    return max(1e-4, _dist(landmarks[0], landmarks[9]))


def compute_pinch_ratio(landmarks) -> float:
    palm = compute_palm_size(landmarks)
    return _dist(landmarks[4], landmarks[8]) / palm


def compute_finger_states(landmarks) -> Tuple[Tuple[int, int, int, int, int], float]:
    """
    Orientation- and handedness-invariant finger extension vector:
    [thumb, index, middle, ring, pinky], plus confidence score (0..1).
    """
    wrist = landmarks[0]
    palm = compute_palm_size(landmarks)

    # Thumb: compare tip(4) vs ip(3) distance to pinky_mcp(17) and index_mcp(5)
    d_tip_pinky = _dist(landmarks[4], landmarks[17])
    d_ip_pinky = _dist(landmarks[3], landmarks[17])
    d_tip_index_mcp = _dist(landmarks[4], landmarks[5])
    thumb_ext = 1 if (d_tip_pinky > d_ip_pinky * 1.12 and d_tip_index_mcp > palm * 0.36) else 0

    states = [thumb_ext]
    margins = [min(1.0, abs(d_tip_pinky - d_ip_pinky) / max(1e-4, palm * 0.35))]

    # Index(8,6,5), Middle(12,10,9), Ring(16,14,13), Pinky(20,18,17)
    for mcp_idx, pip_idx, tip_idx in ((5, 6, 8), (9, 10, 12), (13, 14, 16), (17, 18, 20)):
        d_tip_wrist = _dist(landmarks[tip_idx], wrist)
        d_pip_wrist = _dist(landmarks[pip_idx], wrist)
        d_tip_mcp = _dist(landmarks[tip_idx], landmarks[mcp_idx])
        d_pip_mcp = _dist(landmarks[pip_idx], landmarks[mcp_idx])
        extended = 1 if (d_tip_wrist > d_pip_wrist * 1.07 and d_tip_mcp > d_pip_mcp * 1.10) else 0
        states.append(extended)
        margin = abs(d_tip_wrist - d_pip_wrist) / max(1e-4, palm * 0.4)
        margins.append(min(1.0, max(0.35, margin)))

    avg_conf = sum(margins) / len(margins)
    return (states[0], states[1], states[2], states[3], states[4]), round(min(0.99, max(0.5, avg_conf)), 2)


class GestureStateMachine:
    """Temporal stability filter, pinch hysteresis FSM, swipe detector, and cooldown manager."""

    def __init__(
        self,
        stability_frames: int = 3,
        pinch_activate_ratio: float = 0.38,
        pinch_release_ratio: float = 0.52,
        pinch_stability_frames: Optional[int] = None,
        pinch_cooldown: float = 0.35,
    ) -> None:
        self.stability_frames = max(2, int(stability_frames))
        self.pinch_activate_ratio = float(pinch_activate_ratio)
        self.pinch_release_ratio = max(self.pinch_activate_ratio + 0.06, float(pinch_release_ratio))
        self.pinch_stability_frames = (
            max(1, int(pinch_stability_frames))
            if pinch_stability_frames is not None
            else self.stability_frames
        )
        self._palm_history: deque = deque(maxlen=10)
        self._candidate_gesture: Optional[str] = None
        self._candidate_count: int = 0
        self._last_fired_at: Dict[str, float] = {}
        self._last_pinch_time: float = 0.0
        self._pinch_active: bool = False
        self._pinch_state: str = "IDLE"  # IDLE -> PINCH_CANDIDATE -> PINCHED -> RELEASED -> IDLE
        self._pinch_candidate_frames: int = 0
        self._prev_scroll_y: Optional[float] = None
        self._cooldowns: Dict[str, float] = {
            "OPEN_PALM": 1.1,
            "CLOSED_FIST": 1.1,
            "THUMB_UP": 1.0,
            "THUMB_DOWN": 1.0,
            "PINCH": float(pinch_cooldown),
            "DOUBLE_PINCH": 0.75,
            "SWIPE_LEFT": 0.85,
            "SWIPE_RIGHT": 0.85,
        }

    @property
    def pinch_state(self) -> str:
        return self._pinch_state

    def configure_pinch(
        self,
        activate_ratio: Optional[float] = None,
        release_ratio: Optional[float] = None,
        cooldown: Optional[float] = None,
    ) -> None:
        if activate_ratio is not None:
            self.pinch_activate_ratio = max(0.18, min(0.60, float(activate_ratio)))
        if release_ratio is not None:
            self.pinch_release_ratio = max(self.pinch_activate_ratio + 0.06, min(0.85, float(release_ratio)))
        if cooldown is not None:
            self._cooldowns["PINCH"] = max(0.15, min(2.0, float(cooldown)))

    def reset(self) -> None:
        self._palm_history.clear()
        self._candidate_gesture = None
        self._candidate_count = 0
        self._last_fired_at.clear()
        self._pinch_active = False
        self._pinch_state = "IDLE"
        self._pinch_candidate_frames = 0
        self._last_pinch_time = 0.0
        self._prev_scroll_y = None

    def _detect_swipe(self, landmarks, states: Tuple[int, int, int, int, int], now: float) -> Optional[str]:
        palm_x = (landmarks[0].x + landmarks[9].x) * 0.5
        palm_y = (landmarks[0].y + landmarks[9].y) * 0.5
        self._palm_history.append((now, palm_x, palm_y))

        # Only detect swipes when at least 3 fingers are open (open/flat hand)
        if sum(states[1:]) < 3 or len(self._palm_history) < 4:
            return None

        t0, x0, y0 = self._palm_history[0]
        for ts, px, py in self._palm_history:
            if now - ts <= 0.28:
                t0, x0, y0 = ts, px, py
                break

        dt = now - t0
        if dt <= 0.02 or dt > 0.32:
            return None

        dx = palm_x - x0
        dy = palm_y - y0
        if abs(dx) >= 0.17 and abs(dx) > abs(dy) * 1.8:
            self._palm_history.clear()
            return "SWIPE_RIGHT" if dx > 0 else "SWIPE_LEFT"
        return None

    def _is_pinch_pose(self, landmarks, states: Tuple[int, int, int, int, int], pinch_ratio: float) -> bool:
        """
        Detect thumb+index pinch with hysteresis, supporting both:
        - Index-only cursor mode (middle/ring/pinky curled) -> pinch to click
        - Multi-finger open hand -> pinch to click
        Excludes a tight closed fist where all fingers are curled into the palm.
        """
        if self._pinch_state in ("PINCH_CANDIDATE", "PINCHED"):
            return pinch_ratio < self.pinch_release_ratio

        if pinch_ratio >= self.pinch_activate_ratio:
            return False

        # Not a tight closed fist: either at least one non-thumb finger is extended,
        # OR the index fingertip is positioned above/forward of its MCP (pinching, not tucked in fist)
        index_not_tucked = _dist(landmarks[8], landmarks[0]) > _dist(landmarks[5], landmarks[0]) * 1.05
        return (sum(states[1:]) >= 1) or index_not_tucked

    def classify_raw(self, landmarks, now: Optional[float] = None) -> GestureObservation:
        ts = time.monotonic() if now is None else now
        states, base_conf = compute_finger_states(landmarks)
        pinch_ratio = compute_pinch_ratio(landmarks)

        # 1. Check pinch with hysteresis (works with index-only OR other fingers extended)
        if self._is_pinch_pose(landmarks, states, pinch_ratio):
            self._prev_scroll_y = None
            conf = round(min(0.99, max(0.60, 1.05 - pinch_ratio * 0.6)), 2)
            return GestureObservation("PINCH", conf, states, pinch_ratio, is_discrete=True)

        # 2. Check horizontal swipe
        swipe = self._detect_swipe(landmarks, states, ts)
        if swipe:
            self._prev_scroll_y = None
            return GestureObservation(swipe, 0.92, states, pinch_ratio, is_discrete=True)

        # 3. Static finger poses
        thumb, index, middle, ring, pinky = states

        if states == (1, 1, 1, 1, 1):
            self._prev_scroll_y = None
            return GestureObservation("OPEN_PALM", base_conf, states, pinch_ratio, is_discrete=True)

        if states == (0, 0, 0, 0, 0):
            self._prev_scroll_y = None
            return GestureObservation("CLOSED_FIST", base_conf, states, pinch_ratio, is_discrete=True)

        if states == (1, 0, 0, 0, 0):
            self._prev_scroll_y = None
            dy = landmarks[4].y - landmarks[2].y
            if dy < -0.04:
                return GestureObservation("THUMB_UP", round(min(0.98, base_conf + 0.05), 2), states, pinch_ratio, is_discrete=True)
            if dy > 0.04:
                return GestureObservation("THUMB_DOWN", round(min(0.98, base_conf + 0.05), 2), states, pinch_ratio, is_discrete=True)

        if index == 1 and middle == 1 and ring == 0 and pinky == 0:
            cur_y = (landmarks[8].y + landmarks[12].y) * 0.5
            delta_y = 0.0 if self._prev_scroll_y is None else (cur_y - self._prev_scroll_y)
            self._prev_scroll_y = cur_y
            return GestureObservation("TWO_FINGERS", base_conf, states, pinch_ratio, is_discrete=False, scroll_delta_y=delta_y)

        self._prev_scroll_y = None
        if index == 1 and middle == 0 and ring == 0 and pinky == 0:
            return GestureObservation("INDEX_FINGER", base_conf, states, pinch_ratio, is_discrete=False)

        return GestureObservation("UNKNOWN", 0.4, states, pinch_ratio, is_discrete=False)

    def update(self, landmarks, now: Optional[float] = None) -> Tuple[GestureObservation, Optional[str]]:
        """
        Return (observation, triggered_gesture_or_None).
        Continuous gestures ('INDEX_FINGER', 'TWO_FINGERS') trigger on every stable frame.
        Discrete gestures trigger once after stability_frames and respect per-gesture cooldowns.
        """
        ts = time.monotonic() if now is None else now
        obs = self.classify_raw(landmarks, now=ts)

        if obs.gesture == "UNKNOWN":
            self._candidate_gesture = None
            self._candidate_count = 0
            if self._pinch_state == "PINCHED":
                self._pinch_state = "RELEASED"
            else:
                self._pinch_state = "IDLE"
            self._pinch_active = False
            self._pinch_candidate_frames = 0
            return obs, None

        if obs.gesture != "PINCH":
            if self._pinch_state == "PINCHED":
                self._pinch_state = "RELEASED"
            elif self._pinch_state == "RELEASED" and obs.pinch_ratio >= self.pinch_release_ratio:
                self._pinch_state = "IDLE"
            elif self._pinch_state == "PINCH_CANDIDATE":
                self._pinch_state = "IDLE"
            self._pinch_active = False
            self._pinch_candidate_frames = 0

        # Swipes already have velocity window; fire immediately subject to cooldown
        if obs.gesture in ("SWIPE_LEFT", "SWIPE_RIGHT"):
            last = self._last_fired_at.get(obs.gesture, -1e9)
            if ts - last >= self._cooldowns.get(obs.gesture, 0.85):
                self._last_fired_at[obs.gesture] = ts
                return obs, obs.gesture
            return obs, None

        if not obs.is_discrete:
            self._candidate_gesture = obs.gesture
            self._candidate_count = self.stability_frames
            if self._pinch_state == "RELEASED":
                self._pinch_state = "IDLE"
            return obs, obs.gesture

        if obs.gesture == "PINCH":
            # Explicit FSM: IDLE -> PINCH_CANDIDATE -> PINCHED -> RELEASED -> IDLE
            if self._pinch_state == "PINCHED":
                # Hold state: never repeat-click while fingers remain pinched
                return obs, None

            if self._pinch_state in ("IDLE", "RELEASED"):
                self._pinch_state = "PINCH_CANDIDATE"
                self._pinch_candidate_frames = 1
            elif self._pinch_state == "PINCH_CANDIDATE":
                self._pinch_candidate_frames += 1

            if self._pinch_candidate_frames < self.pinch_stability_frames:
                return obs, None

            # Transition to PINCHED and fire exactly one click (or double click)
            self._pinch_state = "PINCHED"
            self._pinch_active = True
            if ts - self._last_pinch_time <= 0.45:
                self._last_pinch_time = 0.0
                if ts - self._last_fired_at.get("DOUBLE_PINCH", -1e9) >= self._cooldowns["DOUBLE_PINCH"]:
                    self._last_fired_at["DOUBLE_PINCH"] = ts
                    return obs, "DOUBLE_PINCH"
                return obs, None
            if ts - self._last_fired_at.get("PINCH", -1e9) >= self._cooldowns["PINCH"]:
                self._last_fired_at["PINCH"] = ts
                self._last_pinch_time = ts
                return obs, "PINCH"
            return obs, None

        # Other discrete static gesture stability check
        if self._candidate_gesture == obs.gesture:
            self._candidate_count += 1
        else:
            self._candidate_gesture = obs.gesture
            self._candidate_count = 1

        if self._candidate_count < self.stability_frames:
            return obs, None

        cooldown = self._cooldowns.get(obs.gesture, 1.0)
        if ts - self._last_fired_at.get(obs.gesture, -1e9) >= cooldown:
            self._last_fired_at[obs.gesture] = ts
            return obs, obs.gesture
        return obs, None
