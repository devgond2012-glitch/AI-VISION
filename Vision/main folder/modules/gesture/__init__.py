"""Webcam hand gesture classification and OS cursor control."""

from automation.gesture_classifier import (
    DEFAULT_GESTURE_COMMAND_MAP,
    GestureObservation,
    GestureStateMachine,
    SUPPORTED_COMMANDS,
    compute_finger_states,
    compute_palm_size,
    compute_pinch_ratio,
)
from automation.gesture_cursor import (
    HandGestureCursorController,
    gesture_controller,
)

__all__ = [
    "DEFAULT_GESTURE_COMMAND_MAP",
    "GestureObservation",
    "GestureStateMachine",
    "HandGestureCursorController",
    "SUPPORTED_COMMANDS",
    "compute_finger_states",
    "compute_palm_size",
    "compute_pinch_ratio",
    "gesture_controller",
]
