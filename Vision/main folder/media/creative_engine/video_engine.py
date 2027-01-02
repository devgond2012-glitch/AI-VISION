import os
import shutil
import threading
import uuid
from pathlib import Path

import cv2
import numpy as np

from core.config import OUTPUT_DIR
from .prompt_interpreter import interpret_creative_prompt
from .image_engine import CreativeImageEngine


class CreativeVideoEngine:
    """Frame-based local MP4 renderer using OpenCV and Pillow."""

    def __init__(self, output_dir=None):
        self.output_dir = Path(output_dir or OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.image_engine = CreativeImageEngine(self.output_dir)

    def create_storyboard(self, prompt: str, duration: float = 12.0) -> dict:
        spec = interpret_creative_prompt(prompt, "video")
        duration = max(4.0, min(float(duration), 60.0))
        count = 5
        per_scene = duration / count
        scenes = [
            {"index": 1, "title": "Opening atmosphere", "duration": per_scene, "subject": spec["subject"], "camera": "slow zoom in"},
            {"index": 2, "title": "Main subject", "duration": per_scene, "subject": spec["subject"], "camera": "pan right"},
            {"index": 3, "title": "Visual development", "duration": per_scene, "subject": spec["subject"], "camera": "orbit"},
            {"index": 4, "title": "Key reveal", "duration": per_scene, "subject": spec["subject"], "camera": "push forward"},
            {"index": 5, "title": "Closing message", "duration": per_scene, "subject": "AI VISION", "camera": "fade out"},
        ]
        return {"scene": spec, "duration": duration, "scenes": scenes}

    def render(self, prompt: str, duration: float = 12.0, fps: int = 24, aspect_ratio: str = "16:9", resolution: str = "720") -> dict:
        storyboard = self.create_storyboard(prompt, duration)
        storyboard["scene"]["aspect_ratio"] = aspect_ratio
        storyboard["scene"]["resolution"] = resolution
        width, height = {
            ("16:9", "720"): (1280, 720),
            ("16:9", "1080"): (1920, 1080),
            ("9:16", "720"): (720, 1280),
            ("9:16", "1080"): (1080, 1920),
            ("1:1", "720"): (720, 720),
            ("1:1", "1080"): (1080, 1080),
        }.get((aspect_ratio, resolution), (1280, 720))
        fps = max(12, min(int(fps), 60))
        total_frames = max(1, int(float(duration) * fps))
        if total_frames > 30 * 60:
            total_frames = 30 * 60

        job_id = uuid.uuid4().hex
        filename = f"{job_id}_creative.mp4"
        path = self.output_dir / filename
        temp_dir = self.output_dir / f"{job_id}_frames"
        temp_dir.mkdir(parents=True, exist_ok=True)
        cancel_event = threading.Event()

        try:
            image = self.image_engine._render_pillow(
                storyboard["scene"],
                "procedural",
            ).resize((width, height))
            base = np.array(image)[..., ::-1]

            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(str(path), fourcc, fps, (width, height))
            if not writer.isOpened():
                raise RuntimeError("MP4 writer could not initialize.")

            scene_count = len(storyboard["scenes"])
            for frame_index in range(total_frames):
                if cancel_event.is_set():
                    raise RuntimeError("Rendering cancelled.")
                progress = frame_index / max(1, total_frames - 1)
                scene_index = min(scene_count - 1, int(progress * scene_count))
                zoom = 1.0 + progress * 0.12
                cx, cy = width // 2, height // 2
                crop_w = max(1, int(width / zoom))
                crop_h = max(1, int(height / zoom))
                left = max(0, cx - crop_w // 2)
                top = max(0, cy - crop_h // 2)
                right = min(width, left + crop_w)
                bottom = min(height, top + crop_h)
                frame = cv2.resize(base[top:bottom, left:right], (width, height))

                overlay = frame.copy()
                alpha = 0.35
                title = storyboard["scenes"][scene_index]["title"]
                cv2.rectangle(overlay, (0, int(height*.78)), (width, height), (2, 8, 24), -1)
                cv2.addWeighted(overlay, alpha, frame, 1-alpha, 0, frame)
                font_scale = max(0.8, min(width, height) / 900)
                cv2.putText(frame, title[:48], (int(width*.07), int(height*.88)), cv2.FONT_HERSHEY_SIMPLEX, font_scale, (240, 248, 255), max(1, int(width/800)), cv2.LINE_AA)
                writer.write(frame)

            writer.release()
            if not path.is_file() or path.stat().st_size < 100:
                raise RuntimeError("MP4 output file was not created.")
            return {
                "video_url": f"/generated/{filename}",
                "filename": filename,
                "width": width,
                "height": height,
                "fps": fps,
                "duration": float(duration),
                "frames": total_frames,
                "storyboard": storyboard,
            }
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
