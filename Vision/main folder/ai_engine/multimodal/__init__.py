"""Multimodal visual planning, diagram detection, and 3D scene catalog."""

from ai_engine.visual_planner import (
    SCENE_3D_CATALOG,
    Scene3DHotspot,
    Scene3DSpec,
    detect_diagram_type,
    list_3d_scenes,
    match_3d_scene,
)

__all__ = [
    "SCENE_3D_CATALOG",
    "Scene3DHotspot",
    "Scene3DSpec",
    "detect_diagram_type",
    "list_3d_scenes",
    "match_3d_scene",
]
