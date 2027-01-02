"""Vision AI Cinematic Image Generation Engine V3.

Multi-layer float32 HDR procedural compositing using NumPy, OpenCV, and Pillow
with structured scene specs, 10 art-direction styles, dedicated lighting/reflection
passes, quantitative quality validation, and honest capability reporting.
"""

import math
import os
import random
import uuid
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core.config import OUTPUT_DIR
from .lighting_engine import (
    add_radial_glow,
    add_volumetric_shafts,
    apply_atmospheric_fog,
    apply_rippled_reflection,
    build_sky_canvas,
    cinematic_grade,
    fbm_noise_2d,
)
from .prompt_interpreter import STYLE_CONFIGS, interpret_creative_prompt
from .quality_validator import (
    apply_controlled_correction,
    check_local_ai_capability,
    evaluate_image_quality,
)


_PALETTES: Dict[str, Dict[str, Tuple[int, int, int]]] = {
    "purple blue night": {
        "sky_top": (7, 10, 32),
        "sky_mid": (28, 22, 78),
        "sky_horizon": (88, 52, 148),
        "nebula": (126, 72, 206),
        "fog": (66, 52, 128),
        "primary": (64, 218, 255),
        "secondary": (176, 98, 255),
        "warm": (255, 194, 118),
        "surface": (12, 16, 36),
    },
    "sunset amber": {
        "sky_top": (22, 28, 68),
        "sky_mid": (132, 62, 86),
        "sky_horizon": (246, 152, 92),
        "nebula": (255, 186, 122),
        "fog": (214, 142, 112),
        "primary": (255, 196, 102),
        "secondary": (255, 112, 76),
        "warm": (255, 226, 164),
        "surface": (24, 20, 32),
    },
    "emerald twilight": {
        "sky_top": (8, 22, 34),
        "sky_mid": (18, 64, 72),
        "sky_horizon": (78, 156, 142),
        "nebula": (110, 204, 178),
        "fog": (88, 148, 138),
        "primary": (92, 240, 198),
        "secondary": (70, 186, 255),
        "warm": (255, 208, 132),
        "surface": (12, 28, 26),
    },
    "pink purple violet": {
        "sky_top": (16, 6, 34),
        "sky_mid": (68, 18, 104),
        "sky_horizon": (184, 58, 152),
        "nebula": (228, 92, 192),
        "fog": (118, 48, 136),
        "primary": (64, 236, 255),
        "secondary": (255, 78, 192),
        "warm": (255, 204, 126),
        "surface": (18, 10, 32),
    },
    "obsidian gold": {
        "sky_top": (6, 8, 14),
        "sky_mid": (18, 22, 32),
        "sky_horizon": (42, 48, 68),
        "nebula": (96, 78, 48),
        "fog": (28, 30, 42),
        "primary": (246, 202, 118),
        "secondary": (128, 188, 255),
        "warm": (255, 228, 168),
        "surface": (10, 11, 16),
    },
    "twilight warm cool": {
        "sky_top": (14, 24, 52),
        "sky_mid": (46, 64, 108),
        "sky_horizon": (176, 132, 118),
        "nebula": (224, 168, 132),
        "fog": (112, 116, 142),
        "primary": (255, 198, 124),
        "secondary": (112, 182, 236),
        "warm": (255, 214, 142),
        "surface": (18, 24, 34),
    },
}


def _to_f32(rgb: Tuple[int, int, int]) -> np.ndarray:
    return np.array(rgb, dtype=np.float32) / 255.0


def _font(size: int, bold: bool = False):
    candidates = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def _draw_poly_f32(canvas: np.ndarray, pts: np.ndarray, rgb, alpha: float = 1.0):
    """Anti-aliased filled polygon blend on float32 RGB canvas."""
    col = _to_f32(rgb)
    if alpha >= 0.999:
        cv2.fillPoly(canvas, [pts.astype(np.int32)], col.tolist(), lineType=cv2.LINE_AA)
        return
    overlay = canvas.copy()
    cv2.fillPoly(overlay, [pts.astype(np.int32)], col.tolist(), lineType=cv2.LINE_AA)
    cv2.addWeighted(overlay, float(alpha), canvas, 1.0 - float(alpha), 0.0, canvas)


def _draw_line_f32(canvas: np.ndarray, p1, p2, rgb, thickness: int = 1, alpha: float = 1.0):
    col = _to_f32(rgb)
    pt1 = (int(p1[0]), int(p1[1]))
    pt2 = (int(p2[0]), int(p2[1]))
    if alpha >= 0.999:
        cv2.line(canvas, pt1, pt2, col.tolist(), max(1, int(thickness)), lineType=cv2.LINE_AA)
        return
    overlay = canvas.copy()
    cv2.line(overlay, pt1, pt2, col.tolist(), max(1, int(thickness)), lineType=cv2.LINE_AA)
    cv2.addWeighted(overlay, float(alpha), canvas, 1.0 - float(alpha), 0.0, canvas)


def _add_glow_line_f32(canvas: np.ndarray, p1, p2, rgb, thickness: int = 2, intensity: float = 1.15):
    col = (_to_f32(rgb) * float(intensity)).tolist()
    pt1 = (int(p1[0]), int(p1[1]))
    pt2 = (int(p2[0]), int(p2[1]))
    cv2.line(canvas, pt1, pt2, col, max(1, int(thickness)), lineType=cv2.LINE_AA)


class CreativeImageEngine:
    """Local V3 cinematic compositing engine using NumPy, OpenCV, and Pillow."""

    VERSION = "3.0"

    def __init__(self, output_dir=None):
        self.output_dir = Path(output_dir or OUTPUT_DIR)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def get_capabilities(cls) -> dict:
        return {
            "version": cls.VERSION,
            "styles": [
                {"id": key, "label": cfg["label"]}
                for key, cfg in STYLE_CONFIGS.items()
            ],
            "methods": ["procedural", "svg", "3d"],
            "aspect_ratios": ["16:9", "9:16", "1:1", "4:3"],
            "resolutions": ["720", "1080", "4k"],
            "formats": ["png", "jpg", "webp", "svg"],
            "hardware": check_local_ai_capability(),
        }

    def render(
        self,
        prompt: str,
        method: str = "procedural",
        output_format: str = "png",
        aspect_ratio: str = None,
        resolution: str = None,
        style: str = None,
        seed: int = None,
        progress_callback=None,
    ) -> dict:
        if progress_callback:
            progress_callback(10, "Interpreting scene specification")

        spec = interpret_creative_prompt(
            prompt,
            "image",
            style=style,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
        )
        if seed is None:
            seed = sum((idx + 1) * ord(ch) for idx, ch in enumerate(spec["subject"][:240])) % 999983
        spec["seed"] = int(seed)

        method = str(method or "procedural").lower()
        if method not in {"procedural", "svg", "canvas", "3d"}:
            method = "procedural"
        output_format = str(output_format or "png").lower()
        if output_format not in {"png", "jpg", "jpeg", "webp", "svg"}:
            output_format = "png"

        image_id = uuid.uuid4().hex
        if method == "svg" or output_format == "svg":
            suffix = "svg"
            filename = f"{image_id}_creative.svg"
            (self.output_dir / filename).write_text(self._render_svg(spec), encoding="utf-8")
            quality = {
                "valid": True,
                "mode": "svg",
                "render_classification": "vector_artwork",
                "is_photorealistic_model": False,
                "issues": [],
            }
        else:
            if progress_callback:
                progress_callback(32, f"Rendering {spec['subject_type']} scene")
            hdr = self._render_composition(spec, method)

            if progress_callback:
                progress_callback(74, "Applying cinematic lighting & ACES tone mapping")
            style_cfg = spec["style_config"]
            bgr = cinematic_grade(
                hdr,
                bloom_strength=style_cfg["bloom_strength"],
                contrast=style_cfg["contrast"],
                saturation=style_cfg["saturation"],
                vignette=style_cfg["vignette"],
                grain=style_cfg["grain"],
                seed=int(seed),
            )

            if progress_callback:
                progress_callback(88, "Validating image quality")
            quality = evaluate_image_quality(
                bgr,
                expected_width=spec["width"],
                expected_height=spec["height"],
                style=spec["style"],
            )
            if not quality["valid"]:
                corrected = apply_controlled_correction(bgr, quality)
                recheck = evaluate_image_quality(
                    corrected,
                    expected_width=spec["width"],
                    expected_height=spec["height"],
                    style=spec["style"],
                )
                if recheck["quality_score"] >= quality["quality_score"]:
                    bgr = corrected
                    quality = recheck
                    quality["correction_applied"] = True

            suffix = "jpg" if output_format == "jpeg" else output_format
            filename = f"{image_id}_creative.{suffix}"
            path = self.output_dir / filename
            if suffix in {"jpg", "jpeg"}:
                cv2.imwrite(str(path), bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
            elif suffix == "webp":
                cv2.imwrite(str(path), bgr, [cv2.IMWRITE_WEBP_QUALITY, 94])
            else:
                cv2.imwrite(str(path), bgr, [cv2.IMWRITE_PNG_COMPRESSION, 3])

        if progress_callback:
            progress_callback(100, "Completed")

        return {
            "image_url": f"/generated/{filename}",
            "filename": filename,
            "width": spec["width"],
            "height": spec["height"],
            "method": method,
            "engine_version": self.VERSION,
            "format": suffix,
            "style": spec["style"],
            "style_label": spec["style_label"],
            "scene": spec,
            "quality": quality,
            "capabilities": {
                "render_classification": quality.get("render_classification"),
                "is_photorealistic_model": False,
                "local_ai_note": check_local_ai_capability()["note"],
            },
        }

    def _render_pillow(self, spec: dict, method: str = "procedural") -> Image.Image:
        """Render a scene spec via the V3 HDR pipeline and return a PIL RGB Image."""
        work_spec = dict(spec or {})
        ar = work_spec.get("aspect_ratio", "16:9")
        res = str(work_spec.get("resolution", "720")).lower()
        size_map = {
            ("16:9", "720"): (1280, 720),
            ("16:9", "1080"): (1920, 1080),
            ("16:9", "4k"): (2560, 1440),
            ("9:16", "720"): (720, 1280),
            ("9:16", "1080"): (1080, 1920),
            ("1:1", "720"): (720, 720),
            ("1:1", "1080"): (1080, 1080),
            ("4:3", "720"): (960, 720),
            ("4:3", "1080"): (1440, 1080),
        }
        w, h = size_map.get((ar, res), (1280, 720))
        work_spec.setdefault("width", w)
        work_spec.setdefault("height", h)
        if "seed" not in work_spec:
            subject = str(work_spec.get("subject", "ai vision"))
            work_spec["seed"] = sum((idx + 1) * ord(ch) for idx, ch in enumerate(subject[:240])) % 999983
        style_cfg = work_spec.get("style_config") or STYLE_CONFIGS.get(
            work_spec.get("style", "futuristic_scifi"),
            STYLE_CONFIGS["futuristic_scifi"],
        )
        hdr = self._render_composition(work_spec, method)
        bgr = cinematic_grade(
            hdr,
            bloom_strength=style_cfg["bloom_strength"],
            contrast=style_cfg["contrast"],
            saturation=style_cfg["saturation"],
            vignette=style_cfg["vignette"],
            grain=style_cfg["grain"],
            seed=int(work_spec["seed"]),
        )
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb, mode="RGB")

    # ------------------------------------------------------------------
    # SCENE DISPATCH
    # ------------------------------------------------------------------

    def _render_composition(self, spec: dict, method: str) -> np.ndarray:
        subject_type = spec["subject_type"]
        if subject_type == "city":
            return self._render_cinematic_city(spec)
        if subject_type == "phone":
            return self._render_smartphone_ad(spec)
        if subject_type == "architecture":
            return self._render_archviz_villa(spec)
        if subject_type == "vehicle":
            return self._render_futuristic_vehicle(spec)
        if subject_type == "mountain":
            return self._render_mountain_landscape(spec)
        if subject_type == "poster":
            return self._render_tech_poster(spec)
        return self._render_abstract(spec)

    # ------------------------------------------------------------------
    # 1. FUTURISTIC INDIAN SMART CITY (2080)
    # ------------------------------------------------------------------

    def _building_polygon(self, cx: float, bottom: float, w: float, h: float, shape: str, side_bias: float = 0.0) -> Tuple[np.ndarray, float]:
        """Return anti-aliased architectural silhouette polygon and top_y."""
        top = bottom - h
        hw = w * 0.5
        if shape == "lotus_spire":
            pts = [
                [cx - hw * 1.02, bottom],
                [cx - hw * 0.90, bottom - h * 0.35],
                [cx - hw * 0.72, bottom - h * 0.72],
                [cx - hw * 0.42, top + h * 0.14],
                [cx - hw * 0.16, top + h * 0.04],
                [cx, top - h * 0.06],
                [cx + hw * 0.16, top + h * 0.04],
                [cx + hw * 0.42, top + h * 0.14],
                [cx + hw * 0.72, bottom - h * 0.72],
                [cx + hw * 0.90, bottom - h * 0.35],
                [cx + hw * 1.02, bottom],
            ]
        elif shape == "diagrid_sail":
            lean = hw * 0.42 * (1.0 if side_bias >= 0 else -1.0)
            pts = [
                [cx - hw * 0.95, bottom],
                [cx - hw * 0.98 + lean * 0.3, bottom - h * 0.45],
                [cx - hw * 0.65 + lean * 0.8, top + h * 0.16],
                [cx + lean, top],
                [cx + hw * 0.58 + lean * 0.5, top + h * 0.24],
                [cx + hw * 0.92, bottom - h * 0.42],
                [cx + hw * 1.02, bottom],
            ]
        elif shape == "stepped_terrace":
            pts = [
                [cx - hw * 1.08, bottom],
                [cx - hw * 1.08, bottom - h * 0.32],
                [cx - hw * 0.84, bottom - h * 0.36],
                [cx - hw * 0.84, bottom - h * 0.64],
                [cx - hw * 0.58, bottom - h * 0.68],
                [cx - hw * 0.58, top + h * 0.12],
                [cx - hw * 0.28, top + h * 0.04],
                [cx + hw * 0.28, top + h * 0.04],
                [cx + hw * 0.58, top + h * 0.12],
                [cx + hw * 0.58, bottom - h * 0.68],
                [cx + hw * 0.84, bottom - h * 0.64],
                [cx + hw * 0.84, bottom - h * 0.36],
                [cx + hw * 1.08, bottom - h * 0.32],
                [cx + hw * 1.08, bottom],
            ]
        elif shape == "tapered_twist":
            pts = [
                [cx - hw, bottom],
                [cx - hw * 0.88, bottom - h * 0.4],
                [cx - hw * 0.56, top + h * 0.12],
                [cx - hw * 0.28, top],
                [cx + hw * 0.30, top + h * 0.06],
                [cx + hw * 0.68, top + h * 0.22],
                [cx + hw * 0.94, bottom - h * 0.42],
                [cx + hw, bottom],
            ]
        else:  # sculpted_dome
            pts = [
                [cx - hw, bottom],
                [cx - hw * 0.96, bottom - h * 0.62],
                [cx - hw * 0.72, top + h * 0.18],
                [cx - hw * 0.38, top + h * 0.04],
                [cx, top],
                [cx + hw * 0.38, top + h * 0.04],
                [cx + hw * 0.72, top + h * 0.18],
                [cx + hw * 0.96, bottom - h * 0.62],
                [cx + hw, bottom],
            ]
        return np.array(pts, dtype=np.float32), top

    def _paint_skyscraper(
        self,
        canvas: np.ndarray,
        rng: random.Random,
        cx: float,
        bottom: float,
        w: float,
        h: float,
        shape: str,
        pal: dict,
        depth_t: float,
        hero: bool = False,
    ) -> Tuple[float, float]:
        """Paint a richly detailed skyscraper clipped precisely to its silhouette."""
        ch, cw = canvas.shape[:2]
        poly, top = self._building_polygon(cx, bottom, w, h, shape, side_bias=(cx - cw * 0.5))
        x0 = max(0, int(np.floor(poly[:, 0].min())) - 2)
        y0 = max(0, int(np.floor(poly[:, 1].min())) - 2)
        x1 = min(cw, int(np.ceil(poly[:, 0].max())) + 3)
        y1 = min(ch, int(np.ceil(poly[:, 1].max())) + 3)
        if x1 <= x0 or y1 <= y0:
            return cx, top

        rw, rh = x1 - x0, y1 - y0
        local_poly = (poly - np.array([x0, y0], dtype=np.float32)).astype(np.int32)
        mask = np.zeros((rh, rw), dtype=np.uint8)
        cv2.fillPoly(mask, [local_poly], 255, lineType=cv2.LINE_AA)

        # Base glass curtain-wall gradient with vertical depth shading + rim lighting
        yy = np.linspace(0.0, 1.0, rh, dtype=np.float32)[:, None]
        xx = np.linspace(0.0, 1.0, rw, dtype=np.float32)[None, :]
        base_dark = _to_f32((12 + int(22 * depth_t), 15 + int(24 * depth_t), 34 + int(38 * depth_t)))
        base_mid = _to_f32((28 + int(32 * depth_t), 30 + int(36 * depth_t), 66 + int(46 * depth_t)))
        facade = base_dark[None, None, :] * (1.0 - yy[..., None] * 0.65) + base_mid[None, None, :] * (yy[..., None] * 0.65)

        # Directional rim light on left/right faces simulating 3D glass curvature
        rim_col = _to_f32(pal["primary"] if rng.random() > 0.45 else pal["secondary"])
        side_shade = np.clip((xx - 0.52) * 2.1, 0.0, 1.0)
        left_rim = np.clip((0.18 - xx) / 0.18, 0.0, 1.0) ** 1.8
        right_rim = np.clip((xx - 0.82) / 0.18, 0.0, 1.0) ** 1.8
        facade = facade * (0.72 + 0.45 * (1.0 - side_shade[..., None]))
        facade += left_rim[..., None] * rim_col * (0.48 if hero else 0.28)
        facade += right_rim[..., None] * _to_f32(pal["secondary"]) * (0.28 if hero else 0.16)

        # Sky reflection diagonal sheen on glass
        sheen = np.exp(-((xx * 0.8 + yy * 0.35 - 0.46) / 0.16) ** 2) * 0.22
        facade += sheen[..., None] * _to_f32(pal["sky_horizon"])

        # Non-repetitive interior floor bands & clustered office illumination
        floor_h = max(4, int(rh / max(10, rng.randint(24, 42))))
        bay_w = max(4, int(rw / max(6, rng.randint(9, 17))))
        lit_colors = [
            _to_f32(pal["primary"]) * 1.15,
            _to_f32(pal["warm"]) * 1.25,
            _to_f32(pal["secondary"]) * 1.10,
            _to_f32((215, 238, 255)) * 1.15,
        ]

        # Occasional dark mechanical floors & lush vertical garden terraces
        mech_floors = set(rng.sample(range(2, max(3, rh // floor_h - 2)), k=min(3, max(1, rh // (floor_h * 11)))))
        garden_floors = set()
        if hero or rng.random() > 0.35:
            garden_floors = set(
                rng.sample(range(3, max(4, rh // floor_h - 2)), k=min(4, max(1, rh // (floor_h * 9))))
            )

        for fi, fy in enumerate(range(max(4, floor_h), rh - floor_h, floor_h)):
            if fi in mech_floors:
                facade[fy:fy + max(2, floor_h // 2), :] *= 0.45
                continue
            if fi in garden_floors:
                # Glowing biophilic vertical garden strip
                gh = max(3, int(floor_h * 0.72))
                green = _to_f32((32, 128, 86))
                leaf_hi = _to_f32((96, 224, 148))
                facade[fy:fy + gh, :] = facade[fy:fy + gh, :] * 0.35 + green * 0.65
                for gx in range(2, rw - 4, max(4, bay_w // 2)):
                    if rng.random() > 0.35:
                        g_end = min(rw, gx + rng.randint(3, max(4, bay_w)))
                        facade[fy:min(rh, fy + max(2, gh // 2)), gx:g_end] = leaf_hi * rng.uniform(0.55, 0.95)
                continue

            # Floor slab divider
            facade[fy:min(rh, fy + 1), :] *= 0.52

            # Clustered occupied bays (organic, NOT uniform checkerboard)
            cluster_on = rng.random() > 0.42
            row_tint = rng.choice(lit_colors)
            for bx in range(2, rw - 3, bay_w):
                if rng.random() < 0.16:
                    cluster_on = not cluster_on
                if cluster_on and rng.random() > 0.28:
                    bh_lit = max(2, int(floor_h * rng.uniform(0.42, 0.66)))
                    bw_lit = max(2, int(bay_w * rng.uniform(0.45, 0.78)))
                    br = rng.uniform(0.35, 1.05) * (1.0 - 0.38 * depth_t)
                    col = row_tint if rng.random() > 0.22 else rng.choice(lit_colors)
                    facade[fy + 1:min(rh, fy + 1 + bh_lit), bx:min(rw, bx + bw_lit)] += col * br

        # Subtle architectural mullions / exoskeleton diagrid lines
        mullion_col = _to_f32((110, 145, 196))
        if shape in {"diagrid_sail", "tapered_twist"}:
            step = max(14, rw // 4)
            for offset in range(-rh, rw + rh, step):
                cv2.line(facade, (offset, 0), (offset + rh // 2, rh), (mullion_col * 0.28).tolist(), 1, cv2.LINE_AA)
                cv2.line(facade, (offset + rh // 2, 0), (offset, rh), (mullion_col * 0.24).tolist(), 1, cv2.LINE_AA)
        elif hero:
            for vx in range(bay_w * 2, rw, max(12, bay_w * 2)):
                facade[:, vx:min(rw, vx + 1)] *= 0.72

        # Blend clipped building back onto HDR canvas
        alpha = (mask.astype(np.float32) / 255.0)[..., None]
        roi = canvas[y0:y1, x0:x1]
        canvas[y0:y1, x0:x1] = roi * (1.0 - alpha) + facade * alpha

        # Crisp illuminated edge contour & Indian neo-futuristic spire/crown light
        edge_color = pal["primary"] if rng.random() > 0.4 else pal["secondary"]
        cv2.polylines(
            canvas,
            [poly.astype(np.int32)],
            True,
            (_to_f32(edge_color) * (0.72 if hero else 0.38)).tolist(),
            1 if not hero else max(1, cw // 1100),
            lineType=cv2.LINE_AA,
        )
        if hero and top > 24:
            spire_top = max(8, int(top - h * rng.uniform(0.08, 0.17)))
            _add_glow_line_f32(canvas, (cx, top + 6), (cx, spire_top), edge_color, thickness=max(2, cw // 820), intensity=1.2)
            canvas = add_radial_glow(canvas, cx, spire_top, max(6, cw * 0.012), max(6, cw * 0.012), edge_color, intensity=0.85)
        return cx, top

    def _render_cinematic_city(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["purple blue night"])
        rng = random.Random(spec["seed"])
        horizon = int(h * 0.61)
        water_y = int(h * 0.73)

        # 1. Atmospheric night sky with clouds + stars + distant city dome glow
        canvas = build_sky_canvas(
            w, h,
            pal["sky_top"], pal["sky_mid"], pal["sky_horizon"],
            horizon_ratio=horizon / h,
            stars=spec["environment"] == "night",
            nebula_color=pal["nebula"],
            seed=spec["seed"] % 997,
        )
        canvas = add_radial_glow(canvas, w * 0.50, horizon - h * 0.02, w * 0.44, h * 0.22, pal["secondary"], intensity=0.52)
        canvas = add_radial_glow(canvas, w * 0.28, horizon - h * 0.05, w * 0.28, h * 0.16, pal["primary"], intensity=0.28)
        canvas = add_volumetric_shafts(canvas, w * 0.52, horizon - h * 0.18, pal["secondary"], strength=0.14, ray_count=6)

        # 2. Far skyline layer (Layer 1 — deep atmospheric silhouette)
        shapes = ["lotus_spire", "diagrid_sail", "stepped_terrace", "tapered_twist", "sculpted_dome"]
        far_x = -w * 0.02
        while far_x < w * 1.04:
            bw = rng.uniform(w * 0.028, w * 0.060)
            bh = rng.uniform(h * 0.12, h * 0.30)
            self._paint_skyscraper(
                canvas, rng, far_x + bw * 0.5, horizon + h * 0.02, bw, bh,
                rng.choice(shapes), pal, depth_t=0.88, hero=False,
            )
            far_x += bw * rng.uniform(0.72, 1.08)
        canvas = apply_atmospheric_fog(canvas, horizon, pal["fog"], strength=0.44, band_height_ratio=0.16)

        # 3. Mid skyline layer (Layer 2)
        mid_anchors = []
        mid_x = w * 0.01
        while mid_x < w * 0.99:
            bw = rng.uniform(w * 0.042, w * 0.082)
            # Keep a subtle central canyon vista for cinematic composition
            center_dist = abs((mid_x + bw * 0.5) / w - 0.5)
            bh = rng.uniform(h * 0.20, h * 0.44) * (0.72 + 0.55 * min(1.0, center_dist * 2.2))
            cx, top = self._paint_skyscraper(
                canvas, rng, mid_x + bw * 0.5, water_y - h * 0.04, bw, bh,
                rng.choice(shapes), pal, depth_t=0.48, hero=(center_dist > 0.12 and center_dist < 0.38 and rng.random() > 0.4),
            )
            mid_anchors.append((cx, top + bh * 0.45))
            mid_x += bw * rng.uniform(0.84, 1.18)

        # 4. Illuminated skybridges between nearby towers
        for i in range(len(mid_anchors) - 1):
            p1, p2 = mid_anchors[i], mid_anchors[i + 1]
            if abs(p2[0] - p1[0]) < w * 0.16 and rng.random() > 0.48:
                _draw_line_f32(canvas, p1, p2, (28, 36, 62), thickness=max(4, h // 150), alpha=0.92)
                _add_glow_line_f32(canvas, (p1[0], p1[1] - 2), (p2[0], p2[1] - 2), pal["primary"], thickness=max(1, h // 540), intensity=0.95)

        canvas = apply_atmospheric_fog(canvas, water_y - h * 0.06, pal["fog"], strength=0.22, band_height_ratio=0.11)

        # 5. Hero Landmark Towers framing the skyline (Layer 3 — lotus & diagrid icons)
        hero_specs = [
            (w * 0.11, water_y - h * 0.01, w * 0.095, h * 0.52, "stepped_terrace"),
            (w * 0.25, water_y - h * 0.02, w * 0.088, h * 0.56, "diagrid_sail"),
            (w * 0.49, water_y - h * 0.03, w * 0.074, h * 0.49, "lotus_spire"),
            (w * 0.74, water_y - h * 0.02, w * 0.090, h * 0.55, "tapered_twist"),
            (w * 0.89, water_y - h * 0.01, w * 0.098, h * 0.50, "sculpted_dome"),
        ]
        for hx, hy, hw, hh, hshape in hero_specs:
            self._paint_skyscraper(canvas, rng, hx, hy, hw, hh, hshape, pal, depth_t=0.12, hero=True)

        # 6. Sweeping Elevated Metro Viaducts & Maglev Light Trails
        for track_idx, (y_off, col_key) in enumerate(((0.035, "primary"), (0.068, "secondary"))):
            xs = np.linspace(0, w, 90)
            ys = water_y - h * y_off - np.sin(xs / w * math.pi * 1.15 + track_idx * 0.8) * h * 0.038
            pts = np.stack([xs, ys], axis=1).astype(np.int32)
            # Support piers
            for px in range(int(w * 0.06), w, int(w * 0.11)):
                idx = min(len(xs) - 1, int(px / w * (len(xs) - 1)))
                _draw_line_f32(canvas, (px, ys[idx] + 4), (px, water_y + 2), (20, 26, 48), thickness=max(5, w // 240), alpha=0.95)
            # Viaduct deck
            cv2.polylines(canvas, [pts], False, _to_f32((24, 30, 56)).tolist(), max(9, h // 92), lineType=cv2.LINE_AA)
            cv2.polylines(canvas, [pts - np.array([0, 3])], False, (_to_f32(pal[col_key]) * 1.25).tolist(), max(2, h // 380), lineType=cv2.LINE_AA)
            # Illuminated sleek maglev train
            t_start = 18 + track_idx * 34
            train_pts = pts[t_start:t_start + 12]
            if len(train_pts) > 2:
                cv2.polylines(canvas, [train_pts - np.array([0, 5])], False, (_to_f32((235, 248, 255)) * 1.4).tolist(), max(4, h // 190), lineType=cv2.LINE_AA)

        # 7. Waterfront / Lush Urban Promenade Edge (organic multi-puff foliage, no hard bullseye circles)
        prom_y = water_y - h * 0.01
        _draw_poly_f32(
            canvas,
            np.array([[0, prom_y], [w, prom_y], [w, water_y + 4], [0, water_y + 4]]),
            (14, 22, 34),
            alpha=0.98,
        )
        for tx in range(int(w * 0.01), w, int(w * 0.026)):
            base_r = rng.uniform(w * 0.007, w * 0.013)
            for _ in range(3):
                ox = rng.uniform(-base_r * 0.9, base_r * 0.9)
                oy = rng.uniform(-base_r * 0.65, base_r * 0.1)
                rr = max(3, int(base_r * rng.uniform(0.65, 1.15)))
                col = (16 + rng.randint(0, 14), 56 + rng.randint(0, 32), 40 + rng.randint(0, 18))
                cv2.circle(canvas, (int(tx + ox), int(prom_y - base_r * 0.25 + oy)), rr, _to_f32(col).tolist(), -1, lineType=cv2.LINE_AA)
            if rng.random() > 0.55:
                cv2.circle(canvas, (int(tx), int(prom_y - base_r * 0.55)), max(2, int(base_r * 0.35)), (_to_f32(pal["primary"]) * 0.28).tolist(), -1, lineType=cv2.LINE_AA)

        # 8. Real Rippled Waterfront / Wet-Plaza Reflection
        canvas = apply_rippled_reflection(
            canvas,
            water_y,
            ripple_strength=max(2.0, w / 520.0),
            tint_rgb=(12, 16, 38),
            fresnel_base=0.28,
            blur_sigma=max(1.8, w / 720.0),
            seed=spec["seed"] % 503,
        )

        # 9. Sweeping Foreground Smart Highway Overlay with Light Trails
        vp_x = w * 0.50
        road_poly = np.array([
            [vp_x - w * 0.075, water_y + h * 0.02],
            [vp_x + w * 0.075, water_y + h * 0.02],
            [w * 0.90, h],
            [w * 0.10, h],
        ], dtype=np.float32)
        _draw_poly_f32(canvas, road_poly, (10, 13, 28), alpha=0.68)

        # Perspective road lanes & glowing smart edges
        for frac, col_key, lw in ((-1.0, "primary", 3), (-0.33, "primary", 1), (0.0, "warm", 2), (0.33, "secondary", 1), (1.0, "secondary", 3)):
            top_x = vp_x + frac * w * 0.075
            bot_x = vp_x + frac * w * 0.40
            _add_glow_line_f32(canvas, (top_x, water_y + h * 0.02), (bot_x, h), pal[col_key], thickness=max(1, int(lw * w / 1280)), intensity=0.95)

        # Traffic motion light streaks
        for i in range(16):
            side = -1 if i % 2 == 0 else 1
            t0 = rng.uniform(0.08, 0.72)
            t1 = min(0.98, t0 + rng.uniform(0.10, 0.24))
            lane = rng.uniform(0.18, 0.82) * side
            x0 = vp_x + lane * (w * 0.075 + t0 * (w * 0.325))
            y0 = water_y + h * 0.02 + (t0 ** 1.35) * (h - water_y - h * 0.02)
            x1 = vp_x + lane * (w * 0.075 + t1 * (w * 0.325))
            y1 = water_y + h * 0.02 + (t1 ** 1.35) * (h - water_y - h * 0.02)
            col = pal["primary"] if side < 0 else (255, 92, 138)
            _add_glow_line_f32(canvas, (x0, y0), (x1, y1), col, thickness=max(2, int((t1 * 4) * w / 1280)), intensity=1.45)

        return canvas

    # ------------------------------------------------------------------
    # 2. PREMIUM SMARTPHONE PRODUCT ADVERTISEMENT
    # ------------------------------------------------------------------

    def _render_smartphone_ad(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["obsidian gold"])
        canvas = build_sky_canvas(w, h, (6, 8, 14), (16, 20, 32), (38, 42, 62), horizon_ratio=0.76, seed=spec["seed"] % 991)
        canvas = add_radial_glow(canvas, w * 0.50, h * 0.44, w * 0.36, h * 0.40, pal["primary"], intensity=0.38)
        canvas = add_radial_glow(canvas, w * 0.66, h * 0.30, w * 0.26, h * 0.28, pal["secondary"], intensity=0.26)
        canvas = add_volumetric_shafts(canvas, w * 0.28, h * 0.10, pal["primary"], strength=0.14, ray_count=4)

        # Studio reflective plinth floor
        floor_y = int(h * 0.78)
        _draw_poly_f32(canvas, np.array([[0, floor_y], [w, floor_y], [w, h], [0, h]]), (10, 12, 18), alpha=0.98)
        _add_glow_line_f32(canvas, (w * 0.12, floor_y), (w * 0.88, floor_y), pal["primary"], thickness=max(1, h // 540), intensity=0.55)

        # Soft grounded contact shadow
        cx, cy = w * 0.50, h * 0.46
        canvas = add_radial_glow(canvas, cx, floor_y + h * 0.01, w * 0.20, h * 0.04, (0, 0, 0), intensity=0.0)
        shadow = np.zeros((h, w), dtype=np.float32)
        cv2.ellipse(shadow, (int(cx), int(floor_y + 4)), (int(w * 0.19), int(h * 0.032)), 0, 0, 360, 1.0, -1, lineType=cv2.LINE_AA)
        shadow = cv2.GaussianBlur(shadow, (0, 0), sigmaX=max(8.0, w / 80.0))
        canvas *= (1.0 - shadow[..., None] * 0.72)

        # Dual overlapping studio shot: rear titanium module + front OLED display
        def draw_rounded_phone(pcx, pcy, pw, ph, back_view=False):
            # Titanium frame
            rad = int(pw * 0.14)
            layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            x0, y0 = int(pcx - pw * 0.5), int(pcy - ph * 0.5)
            x1, y1 = int(pcx + pw * 0.5), int(pcy + ph * 0.5)
            d.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], radius=rad + 3, fill=(*pal["primary"], 90))
            d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(28, 32, 42, 255), outline=(188, 198, 214, 255), width=max(2, w // 420))
            if back_view:
                # Frosted matte titanium rear plate
                d.rounded_rectangle([x0 + 8, y0 + 8, x1 - 8, y1 - 8], radius=max(6, rad - 5), fill=(36, 38, 48, 255))
                # Camera plateau
                cw_p, ch_p = int(pw * 0.52), int(pw * 0.54)
                px0, py0 = x0 + int(pw * 0.08), y0 + int(pw * 0.07)
                d.rounded_rectangle([px0, py0, px0 + cw_p, py0 + ch_p], radius=int(pw * 0.09), fill=(22, 24, 32, 255), outline=(136, 144, 162, 255), width=2)
                # Triple sapphire camera lenses
                lr = int(cw_p * 0.21)
                lens_centers = [
                    (px0 + int(cw_p * 0.30), py0 + int(ch_p * 0.28)),
                    (px0 + int(cw_p * 0.30), py0 + int(ch_p * 0.72)),
                    (px0 + int(cw_p * 0.72), py0 + int(ch_p * 0.50)),
                ]
                for lx, ly in lens_centers:
                    d.ellipse([lx - lr, ly - lr, lx + lr, ly + lr], fill=(10, 12, 18, 255), outline=(168, 180, 200, 255), width=3)
                    d.ellipse([lx - int(lr * 0.65), ly - int(lr * 0.65), lx + int(lr * 0.65), ly + int(lr * 0.65)], fill=(18, 32, 58, 255))
                    d.ellipse([lx - int(lr * 0.32), ly - int(lr * 0.38), lx - int(lr * 0.05), ly - int(lr * 0.12)], fill=(180, 224, 255, 190))
            else:
                # Front OLED edge-to-edge display with smooth radial gradient wallpaper
                pad = max(6, int(pw * 0.04))
                sx0, sy0, sx1, sy1 = x0 + pad, y0 + pad, x1 - pad, y1 - pad
                sw, sh = max(1, sx1 - sx0), max(1, sy1 - sy0)
                wp = Image.new("RGBA", (sw, sh), (8, 12, 26, 255))
                yy_s = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
                xx_s = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
                g1 = np.exp(-((xx_s - 0.30) ** 2 / 0.16 + (yy_s - 0.38) ** 2 / 0.14))
                g2 = np.exp(-((xx_s - 0.72) ** 2 / 0.18 + (yy_s - 0.68) ** 2 / 0.16))
                wp_rgb = np.zeros((sh, sw, 3), dtype=np.float32)
                wp_rgb[:] = np.array([10, 14, 28], dtype=np.float32)
                wp_rgb += g1[..., None] * np.array(pal["secondary"], dtype=np.float32) * 0.85
                wp_rgb += g2[..., None] * np.array(pal["primary"], dtype=np.float32) * 0.92
                wp_img = Image.fromarray(np.clip(wp_rgb, 0, 255).astype(np.uint8), mode="RGB")
                mask_wp = Image.new("L", (sw, sh), 0)
                ImageDraw.Draw(mask_wp).rounded_rectangle([0, 0, sw - 1, sh - 1], radius=max(6, rad - 4), fill=255)
                layer.paste(wp_img, (sx0, sy0), mask_wp)
                # Dynamic island cutout
                iw = int(pw * 0.28)
                ih = max(10, int(ph * 0.032))
                d.rounded_rectangle([int(pcx - iw * 0.5), y0 + pad + 10, int(pcx + iw * 0.5), y0 + pad + 10 + ih], radius=ih // 2, fill=(4, 5, 8, 255))

            arr = np.asarray(layer, dtype=np.float32) / 255.0
            a = arr[..., 3:4]
            canvas[:] = canvas * (1.0 - a) + arr[..., :3] * a

        ph = h * 0.62
        pw = ph * 0.47
        draw_rounded_phone(cx - pw * 0.44, cy + h * 0.02, pw * 0.92, ph * 0.92, back_view=True)
        draw_rounded_phone(cx + pw * 0.30, cy - h * 0.01, pw, ph, back_view=False)

        # Studio floor reflection
        canvas = apply_rippled_reflection(canvas, floor_y, ripple_strength=0.4, tint_rgb=(8, 10, 16), fresnel_base=0.48, blur_sigma=2.4, seed=spec["seed"] % 97)
        return canvas

    # ------------------------------------------------------------------
    # 3. PROFESSIONAL ARCHITECTURAL VISUALIZATION (MODERNIST VILLA)
    # ------------------------------------------------------------------

    def _render_archviz_villa(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["twilight warm cool"])
        horizon = int(h * 0.62)
        pool_y = int(h * 0.72)

        canvas = build_sky_canvas(w, h, (16, 26, 58), (64, 78, 128), (218, 152, 118), horizon_ratio=horizon / h, nebula_color=(244, 186, 134), seed=spec["seed"] % 977)
        canvas = add_radial_glow(canvas, w * 0.76, horizon - h * 0.04, w * 0.32, h * 0.18, (255, 198, 128), intensity=0.58)

        # Distant hills
        pts = [[0, horizon + 12]]
        for i in range(12):
            pts.append([int(i * w / 11), int(horizon - h * 0.04 - math.sin(i * 0.7) * h * 0.05)])
        pts.append([w, horizon + 12])
        _draw_poly_f32(canvas, np.array(pts), (32, 42, 68), alpha=0.88)
        canvas = apply_atmospheric_fog(canvas, horizon, (148, 126, 132), strength=0.32, band_height_ratio=0.14)

        # Landscaped courtyard base
        _draw_poly_f32(canvas, np.array([[0, horizon], [w, horizon], [w, pool_y], [0, pool_y]]), (24, 34, 36), alpha=0.98)

        # Modernist cantilevered two-story villa
        vx0, vx1 = w * 0.18, w * 0.80
        vy_base = pool_y - h * 0.02
        # Lower stone plinth
        _draw_poly_f32(canvas, np.array([[vx0, vy_base - h * 0.20], [vx1, vy_base - h * 0.20], [vx1, vy_base], [vx0, vy_base]]), (48, 52, 62))
        # Warm glowing double-height living room glass curtain wall
        gx0, gx1 = vx0 + w * 0.06, vx1 - w * 0.12
        gy0, gy1 = vy_base - h * 0.18, vy_base - h * 0.01
        _draw_poly_f32(canvas, np.array([[gx0, gy0], [gx1, gy0], [gx1, gy1], [gx0, gy1]]), (255, 198, 118), alpha=0.92)
        canvas = add_radial_glow(canvas, (gx0 + gx1) * 0.5, (gy0 + gy1) * 0.5, (gx1 - gx0) * 0.65, h * 0.18, (255, 186, 98), intensity=0.45)
        # Interior mullions
        for mx in np.linspace(gx0, gx1, 7):
            _draw_line_f32(canvas, (mx, gy0), (mx, gy1), (28, 30, 38), thickness=max(2, w // 420))

        # Cantilevered concrete slab & warm cedar soffit
        slab_y = vy_base - h * 0.21
        _draw_poly_f32(canvas, np.array([[vx0 - w * 0.04, slab_y - h * 0.035], [vx1 + w * 0.06, slab_y - h * 0.035], [vx1 + w * 0.06, slab_y], [vx0 - w * 0.04, slab_y]]), (212, 218, 228))
        _draw_poly_f32(canvas, np.array([[vx0 - w * 0.03, slab_y], [vx1 + w * 0.05, slab_y], [vx1 + w * 0.05, slab_y + h * 0.014], [vx0 - w * 0.03, slab_y + h * 0.014]]), (142, 86, 48))

        # Upper glass bedroom volume
        ux0, ux1 = vx0 + w * 0.10, vx1 - w * 0.02
        uy0, uy1 = slab_y - h * 0.21, slab_y - h * 0.035
        _draw_poly_f32(canvas, np.array([[ux0, uy0], [ux1, uy0], [ux1, uy1], [ux0, uy1]]), (38, 46, 62))
        _draw_poly_f32(canvas, np.array([[ux0 + w * 0.04, uy0 + h * 0.03], [ux1 - w * 0.06, uy0 + h * 0.03], [ux1 - w * 0.06, uy1 - h * 0.01], [ux0 + w * 0.04, uy1 - h * 0.01]]), (255, 206, 134), alpha=0.82)
        for mx in np.linspace(ux0 + w * 0.04, ux1 - w * 0.06, 5):
            _draw_line_f32(canvas, (mx, uy0 + h * 0.03), (mx, uy1 - h * 0.01), (34, 38, 48), thickness=max(2, w // 420))
        # Upper roof overhang
        _draw_poly_f32(canvas, np.array([[ux0 - w * 0.04, uy0 - h * 0.025], [ux1 + w * 0.05, uy0 - h * 0.025], [ux1 + w * 0.05, uy0], [ux0 - w * 0.04, uy0]]), (226, 232, 240))

        # Landscaping trees framing both sides
        rng = random.Random(spec["seed"])
        for side_x in (w * 0.09, w * 0.14, w * 0.85, w * 0.91):
            base_y = pool_y - h * 0.01
            th = rng.uniform(h * 0.16, h * 0.28)
            _draw_line_f32(canvas, (side_x, base_y), (side_x, base_y - th * 0.55), (38, 28, 22), thickness=max(3, w // 260))
            for _ in range(7):
                ox = rng.uniform(-w * 0.03, w * 0.03)
                oy = rng.uniform(-th * 0.22, th * 0.16)
                rr = int(rng.uniform(w * 0.018, w * 0.034))
                col = (24 + rng.randint(0, 18), 64 + rng.randint(0, 32), 42 + rng.randint(0, 18))
                cv2.circle(canvas, (int(side_x + ox), int(base_y - th * 0.65 + oy)), rr, _to_f32(col).tolist(), -1, lineType=cv2.LINE_AA)

        # Infinity pool reflection
        canvas = apply_rippled_reflection(canvas, pool_y, ripple_strength=1.6, tint_rgb=(18, 42, 62), fresnel_base=0.22, blur_sigma=1.6, seed=spec["seed"] % 311)
        return canvas

    # ------------------------------------------------------------------
    # 4. DETAILED 3D FUTURISTIC VEHICLE
    # ------------------------------------------------------------------

    def _render_futuristic_vehicle(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["purple blue night"])
        floor_y = int(h * 0.72)

        canvas = build_sky_canvas(w, h, (8, 12, 26), (18, 28, 56), (44, 62, 108), horizon_ratio=0.72, seed=spec["seed"] % 907)
        canvas = add_radial_glow(canvas, w * 0.50, h * 0.36, w * 0.44, h * 0.28, pal["primary"], intensity=0.38)
        canvas = add_volumetric_shafts(canvas, w * 0.50, h * 0.08, pal["primary"], strength=0.18, ray_count=5)

        # Wet dark studio floor
        _draw_poly_f32(canvas, np.array([[0, floor_y], [w, floor_y], [w, h], [0, h]]), (10, 13, 22))
        _add_glow_line_f32(canvas, (0, floor_y), (w, floor_y), pal["primary"], thickness=max(1, h // 540), intensity=0.35)

        cx, cy = w * 0.50, floor_y - h * 0.08
        bw, bh = w * 0.64, h * 0.26

        # Grounded contact shadow under chassis
        shadow = np.zeros((h, w), dtype=np.float32)
        cv2.ellipse(shadow, (int(cx), floor_y + 2), (int(bw * 0.52), int(h * 0.036)), 0, 0, 360, 1.0, -1, lineType=cv2.LINE_AA)
        shadow = cv2.GaussianBlur(shadow, (0, 0), sigmaX=max(10.0, w / 65.0))
        canvas *= (1.0 - shadow[..., None] * 0.80)

        # Sculptural aerodynamic coupe silhouette
        body = np.array([
            [cx - bw * 0.48, cy + bh * 0.22],
            [cx - bw * 0.46, cy - bh * 0.14],
            [cx - bw * 0.30, cy - bh * 0.34],
            [cx - bw * 0.10, cy - bh * 0.72],
            [cx + bw * 0.12, cy - bh * 0.74],
            [cx + bw * 0.30, cy - bh * 0.36],
            [cx + bw * 0.47, cy - bh * 0.12],
            [cx + bw * 0.49, cy + bh * 0.22],
        ], dtype=np.float32)
        _draw_poly_f32(canvas, body, (26, 36, 58))

        # Tinted glass cockpit canopy
        canopy = np.array([
            [cx - bw * 0.23, cy - bh * 0.34],
            [cx - bw * 0.08, cy - bh * 0.66],
            [cx + bw * 0.11, cy - bh * 0.67],
            [cx + bw * 0.26, cy - bh * 0.34],
        ], dtype=np.float32)
        _draw_poly_f32(canvas, canopy, (12, 22, 42))
        _add_glow_line_f32(canvas, (cx - bw * 0.06, cy - bh * 0.62), (cx + bw * 0.10, cy - bh * 0.63), (200, 232, 255), thickness=2, intensity=1.1)

        # Metallic shoulder highlight & laser light blades
        _add_glow_line_f32(canvas, (cx - bw * 0.42, cy - bh * 0.12), (cx + bw * 0.43, cy - bh * 0.10), pal["primary"], thickness=max(2, h // 320), intensity=1.1)
        _add_glow_line_f32(canvas, (cx - bw * 0.46, cy + bh * 0.22), (cx + bw * 0.47, cy + bh * 0.22), pal["secondary"], thickness=max(2, h // 360), intensity=1.2)
        # Headlight (right) & taillight ribbon (left)
        _add_glow_line_f32(canvas, (cx + bw * 0.34, cy - bh * 0.05), (cx + bw * 0.47, cy - bh * 0.09), (220, 248, 255), thickness=max(4, h // 150), intensity=1.6)
        _add_glow_line_f32(canvas, (cx - bw * 0.46, cy - bh * 0.05), (cx - bw * 0.35, cy - bh * 0.07), (255, 58, 92), thickness=max(4, h // 150), intensity=1.6)

        # Detailed multi-spoke turbine wheels
        wr = int(bh * 0.40)
        for wx in (int(cx - bw * 0.28), int(cx + bw * 0.28)):
            wy = int(floor_y - wr * 0.10)
            cv2.circle(canvas, (wx, wy), wr, _to_f32((8, 10, 16)).tolist(), -1, lineType=cv2.LINE_AA)
            cv2.circle(canvas, (wx, wy), int(wr * 0.72), _to_f32((44, 54, 74)).tolist(), max(2, wr // 12), lineType=cv2.LINE_AA)
            for spoke in range(8):
                ang = spoke * math.pi / 4.0
                p2 = (wx + math.cos(ang) * wr * 0.68, wy + math.sin(ang) * wr * 0.68)
                _draw_line_f32(canvas, (wx, wy), p2, pal["primary"], thickness=max(1, wr // 16), alpha=0.85)
            cv2.circle(canvas, (wx, wy), int(wr * 0.22), (_to_f32(pal["primary"]) * 1.25).tolist(), -1, lineType=cv2.LINE_AA)

        canvas = add_radial_glow(canvas, cx + bw * 0.48, cy - bh * 0.05, w * 0.14, h * 0.08, pal["primary"], intensity=0.55)
        canvas = apply_rippled_reflection(canvas, floor_y, ripple_strength=0.65, tint_rgb=(8, 11, 20), fresnel_base=0.38, blur_sigma=2.0, seed=spec["seed"] % 199)
        return canvas

    # ------------------------------------------------------------------
    # 5. CINEMATIC MOUNTAIN LANDSCAPE
    # ------------------------------------------------------------------

    def _render_mountain_landscape(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["sunset amber"])
        lake_y = int(h * 0.64)

        canvas = build_sky_canvas(
            w, h,
            pal["sky_top"], pal["sky_mid"], pal["sky_horizon"],
            horizon_ratio=lake_y / h,
            stars=False,
            nebula_color=pal["nebula"],
            seed=spec["seed"] % 919,
        )
        sun_x, sun_y = w * 0.62, h * 0.38
        canvas = add_radial_glow(canvas, sun_x, sun_y, w * 0.18, h * 0.24, pal["warm"], intensity=0.78)
        canvas = add_radial_glow(canvas, sun_x, sun_y, w * 0.045, w * 0.045, (255, 248, 224), intensity=1.15)
        canvas = add_volumetric_shafts(canvas, sun_x, sun_y, pal["warm"], strength=0.14, ray_count=5)

        # 5 procedural smooth ridged mountain ranges with aerial perspective haze
        x_coords = np.arange(w, dtype=np.float32)
        for layer in range(5):
            depth = layer / 4.0  # 0 = far, 1 = near
            m_rng = np.random.default_rng(spec["seed"] + layer * 53)
            profile = np.zeros(w, dtype=np.float32)
            amp = 0.55
            norm = 0.0
            for octave, knots in enumerate((6, 11, 21, 39)):
                knot_x = np.linspace(0.0, float(w - 1), knots)
                knot_y = m_rng.uniform(0.0, 1.0, size=knots).astype(np.float32)
                wave = np.interp(x_coords, knot_x, knot_y)
                # Ridged profile for natural sharp peaks & sweeping valleys
                ridged = 1.0 - np.abs(wave - 0.5) * 2.0
                profile += (ridged ** (1.35 if octave < 2 else 1.1)) * amp
                norm += amp
                amp *= 0.45
            profile = profile / max(norm, 1e-6)
            heights = h * (0.04 + profile * (0.31 - depth * 0.055))
            ys = lake_y - heights + depth * h * 0.035

            pts = np.vstack([
                np.column_stack([x_coords, ys]),
                np.array([[w - 1, lake_y + 2], [0, lake_y + 2]], dtype=np.float32),
            ])
            far_c = _to_f32(pal["fog"])
            near_c = _to_f32((18 + int(layer * 6), 24 + int(layer * 7), 42 + int(layer * 8)))
            col = far_c * (1.0 - depth * 0.78) + near_c * (depth * 0.78)
            cv2.fillPoly(canvas, [pts.astype(np.int32)], col.tolist(), lineType=cv2.LINE_AA)

            # Directional sunlit ridge rim (alpenglow)
            rim_col = (_to_f32(pal["warm"]) * (0.48 + 0.34 * (1.0 - depth))).tolist()
            ridge_pts = np.column_stack([x_coords, ys]).astype(np.int32)
            cv2.polylines(canvas, [ridge_pts], False, rim_col, max(1, int(2.2 - depth * 0.9)), lineType=cv2.LINE_AA)

            if layer < 4:
                canvas = apply_atmospheric_fog(canvas, lake_y, pal["fog"], strength=0.16 * (1.0 - depth * 0.48), band_height_ratio=0.11)

        # Real rippled glacial lake reflection
        canvas = apply_rippled_reflection(canvas, lake_y, ripple_strength=2.2, tint_rgb=(20, 32, 48), fresnel_base=0.22, blur_sigma=1.5, seed=spec["seed"] % 421)
        return canvas

    # ------------------------------------------------------------------
    # 6. PROFESSIONAL TECHNOLOGY BRAND POSTER
    # ------------------------------------------------------------------

    def _render_tech_poster(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["purple blue night"])
        canvas = build_sky_canvas(w, h, pal["sky_top"], pal["sky_mid"], pal["sky_horizon"], horizon_ratio=0.72, stars=True, nebula_color=pal["nebula"], seed=spec["seed"] % 883)
        cx, cy = w * 0.64, h * 0.50
        canvas = add_radial_glow(canvas, cx, cy, w * 0.32, h * 0.42, pal["primary"], intensity=0.58)
        canvas = add_radial_glow(canvas, cx - w * 0.12, cy + h * 0.12, w * 0.28, h * 0.34, pal["secondary"], intensity=0.42)
        canvas = add_volumetric_shafts(canvas, cx, cy, pal["primary"], strength=0.16, ray_count=7)

        # Precision holographic orbital rings
        for r_scale, col_key in ((0.30, "primary"), (0.24, "secondary"), (0.17, "primary")):
            cv2.ellipse(
                canvas,
                (int(cx), int(cy)),
                (int(min(w, h) * r_scale * 1.12), int(min(w, h) * r_scale * 0.48)),
                -18,
                0,
                360,
                (_to_f32(pal[col_key]) * 0.85).tolist(),
                max(1, h // 480),
                lineType=cv2.LINE_AA,
            )

        # Glassmorphic prism core
        rad = min(w, h) * 0.16
        prism = np.array([
            [cx, cy - rad],
            [cx + rad * 0.92, cy - rad * 0.12],
            [cx + rad * 0.52, cy + rad * 0.95],
            [cx - rad * 0.52, cy + rad * 0.95],
            [cx - rad * 0.92, cy - rad * 0.12],
        ], dtype=np.float32)
        _draw_poly_f32(canvas, prism, pal["primary"], alpha=0.22)
        cv2.polylines(canvas, [prism.astype(np.int32)], True, (_to_f32(pal["primary"]) * 1.35).tolist(), max(2, h // 420), lineType=cv2.LINE_AA)

        # Crisp editorial title on left (clean minimal layout)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        title_font = _font(max(36, int(min(w, h) * 0.088)), bold=True)
        sub_font = _font(max(16, int(min(w, h) * 0.028)), bold=False)
        lx = int(w * 0.08)
        d.text((lx, int(h * 0.34)), "AI VISION", font=title_font, fill=(246, 250, 255, 255))
        d.rectangle([lx, int(h * 0.48), lx + int(w * 0.12), int(h * 0.486)], fill=(*pal["primary"], 255))
        d.text((lx, int(h * 0.52)), "NEXT-GENERATION INTELLIGENCE", font=sub_font, fill=(198, 224, 248, 235))
        arr = np.asarray(layer, dtype=np.float32) / 255.0
        a = arr[..., 3:4]
        canvas[:] = canvas * (1.0 - a) + arr[..., :3] * a
        return canvas

    # ------------------------------------------------------------------
    # 7. ABSTRACT DIGITAL ART
    # ------------------------------------------------------------------

    def _render_abstract(self, spec: dict) -> np.ndarray:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["purple blue night"])
        canvas = build_sky_canvas(w, h, pal["sky_top"], pal["sky_mid"], pal["sky_horizon"], horizon_ratio=0.68, nebula_color=pal["nebula"], seed=spec["seed"] % 863)
        rng = random.Random(spec["seed"])
        xs = np.linspace(0, w, 120)
        for i in range(10):
            phase = rng.uniform(0, math.pi * 2)
            amp = rng.uniform(h * 0.06, h * 0.22)
            base_y = h * rng.uniform(0.24, 0.78)
            ys = base_y + np.sin(xs / w * math.pi * rng.uniform(1.5, 3.4) + phase) * amp
            pts = np.stack([xs, ys], axis=1).astype(np.int32)
            col = pal["primary"] if i % 2 == 0 else pal["secondary"]
            cv2.polylines(canvas, [pts], False, (_to_f32(col) * rng.uniform(0.65, 1.25)).tolist(), max(2, h // 260), lineType=cv2.LINE_AA)
        canvas = add_radial_glow(canvas, w * 0.5, h * 0.5, w * 0.34, h * 0.34, pal["primary"], intensity=0.45)
        return canvas

    # ------------------------------------------------------------------
    # 8. VECTOR SVG RENDERER
    # ------------------------------------------------------------------

    def _render_svg(self, spec: dict) -> str:
        w, h = spec["width"], spec["height"]
        pal = _PALETTES.get(spec["palette"], _PALETTES["purple blue night"])

        def hx(c):
            return "#{:02x}{:02x}{:02x}".format(*c)

        rng = random.Random(spec["seed"])
        shapes = []
        x = 0.0
        horizon = h * 0.64
        while x < w:
            bw = rng.uniform(w * 0.045, w * 0.095)
            bh = rng.uniform(h * 0.18, h * 0.48)
            pts, _ = self._building_polygon(x + bw * 0.5, horizon, bw, bh, rng.choice(["lotus_spire", "diagrid_sail", "stepped_terrace", "tapered_twist"]))
            pt_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
            accent = hx(pal["primary"] if rng.random() > 0.45 else pal["secondary"])
            shapes.append(f'<polygon points="{pt_str}" fill="#121833" stroke="{accent}" stroke-opacity="0.7" stroke-width="1.4"/>')
            x += bw * rng.uniform(0.82, 1.12)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{hx(pal["sky_top"])}"/>'
            f'<stop offset="55%" stop-color="{hx(pal["sky_mid"])}"/>'
            f'<stop offset="100%" stop-color="{hx(pal["sky_horizon"])}"/></linearGradient></defs>'
            f'<rect width="100%" height="100%" fill="url(#sky)"/>'
            + "".join(shapes)
            + f'<rect y="{horizon:.1f}" width="{w}" height="{h - horizon:.1f}" fill="#0a0e20" opacity="0.92"/>'
            + "</svg>"
        )
