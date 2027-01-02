"""Structured prompt interpreter and art-direction style registry (V3)."""

import re
from typing import Dict, List

SIZE_MAP = {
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

STYLE_CONFIGS: Dict[str, dict] = {
    "cinematic_photorealistic": {
        "label": "Cinematic Photorealistic",
        "bloom_strength": 0.42,
        "contrast": 1.12,
        "saturation": 1.06,
        "fog_strength": 0.42,
        "grain": 0.012,
        "vignette": 0.28,
        "honest_note": "Procedural engine uses stylized cinematic compositing; true photorealism requires a GPU diffusion model.",
    },
    "futuristic_scifi": {
        "label": "Futuristic Sci-Fi",
        "bloom_strength": 0.62,
        "contrast": 1.14,
        "saturation": 1.16,
        "fog_strength": 0.48,
        "grain": 0.010,
        "vignette": 0.30,
    },
    "3d_illustration": {
        "label": "Professional 3D Illustration",
        "bloom_strength": 0.36,
        "contrast": 1.08,
        "saturation": 1.12,
        "fog_strength": 0.30,
        "grain": 0.006,
        "vignette": 0.22,
    },
    "architectural_viz": {
        "label": "Architectural Visualization",
        "bloom_strength": 0.30,
        "contrast": 1.10,
        "saturation": 1.02,
        "fog_strength": 0.34,
        "grain": 0.008,
        "vignette": 0.20,
    },
    "luxury_product": {
        "label": "Luxury Product Photography",
        "bloom_strength": 0.28,
        "contrast": 1.15,
        "saturation": 0.98,
        "fog_strength": 0.16,
        "grain": 0.008,
        "vignette": 0.36,
    },
    "anime_stylized": {
        "label": "Anime & Stylized Illustration",
        "bloom_strength": 0.50,
        "contrast": 1.12,
        "saturation": 1.24,
        "fog_strength": 0.36,
        "grain": 0.004,
        "vignette": 0.16,
    },
    "cyberpunk": {
        "label": "Cyberpunk",
        "bloom_strength": 0.72,
        "contrast": 1.18,
        "saturation": 1.28,
        "fog_strength": 0.52,
        "grain": 0.016,
        "vignette": 0.34,
    },
    "minimalist_vector": {
        "label": "Minimalist Vector Artwork",
        "bloom_strength": 0.08,
        "contrast": 1.04,
        "saturation": 1.06,
        "fog_strength": 0.12,
        "grain": 0.0,
        "vignette": 0.08,
    },
    "editorial_ad": {
        "label": "Editorial & Advertising Design",
        "bloom_strength": 0.34,
        "contrast": 1.14,
        "saturation": 1.08,
        "fog_strength": 0.22,
        "grain": 0.009,
        "vignette": 0.24,
    },
    "abstract_digital": {
        "label": "Abstract Digital Art",
        "bloom_strength": 0.58,
        "contrast": 1.14,
        "saturation": 1.20,
        "fog_strength": 0.32,
        "grain": 0.010,
        "vignette": 0.26,
    },
}

_STYLE_KEYWORDS = (
    ("cyberpunk", ("cyberpunk", "synthwave", "retrowave")),
    ("luxury_product", ("product", "commercial", "luxury", "smartphone", "studio shot")),
    ("architectural_viz", ("architectural", "archviz", "villa", "exterior", "interior", "residence")),
    ("anime_stylized", ("anime", "manga", "stylized", "cel shaded", "cartoon")),
    ("minimalist_vector", ("minimal", "minimalist", "vector", "flat")),
    ("editorial_ad", ("poster", "brand", "advertisement", "ad", "editorial", "magazine", "banner")),
    ("3d_illustration", ("3d", "isometric", "blender", "octane", "unreal")),
    ("futuristic_scifi", ("futuristic", "sci-fi", "scifi", "2080", "2090", "2100", "smart city", "space")),
    ("abstract_digital", ("abstract", "geometric", "fractal", "generative")),
    ("cinematic_photorealistic", ("photorealistic", "realistic", "cinematic", "ultra detailed")),
)

_SUBJECT_KEYWORDS = (
    ("city", ("city", "skyline", "smart city", "metropolis", "urban", "downtown")),
    ("vehicle", ("car", "vehicle", "hypercar", "sports car", "coupe", "motorcycle", "ev", "hovercraft")),
    ("phone", ("phone", "smartphone", "mobile", "iphone", "device")),
    ("architecture", ("architecture", "villa", "building", "house", "museum", "pavilion", "tower")),
    ("mountain", ("mountain", "mountains", "alpine", "peak", "landscape", "valley", "himalaya")),
    ("poster", ("poster", "brand", "advertisement", "banner", "keynote")),
    ("abstract", ("abstract", "pattern", "nebula", "wave", "geometric")),
)

_GEOGRAPHY_KEYWORDS = {
    "india": ("india", "indian", "bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "bharat"),
    "japan": ("japan", "tokyo", "kyoto", "osaka"),
    "europe": ("paris", "london", "alps", "swiss", "nordic", "europe"),
    "desert": ("dubai", "desert", "dune", "arabian"),
}

_MATERIAL_KEYWORDS = (
    "glass", "steel", "titanium", "aluminum", "metal", "concrete", "stone",
    "wood", "cedar", "marble", "carbon", "chrome", "water", "foliage", "vegetation",
)


def _contains(text: str, words) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", text, re.I) for w in words)


def _detect_palette(lower: str, style: str, environment: str) -> str:
    if _contains(lower, ("purple", "violet", "indigo")) and _contains(lower, ("blue", "cyan", "navy")):
        return "purple blue night"
    if _contains(lower, ("gold", "amber", "champagne")) and _contains(lower, ("black", "dark", "obsidian", "luxury")):
        return "obsidian gold"
    if _contains(lower, ("red", "orange", "sunset", "sunrise", "alpenglow", "warm")):
        return "sunset amber"
    if _contains(lower, ("green", "emerald", "forest", "nature", "alpine")):
        return "emerald twilight"
    if _contains(lower, ("pink", "magenta", "purple", "violet")):
        return "pink purple violet"
    if environment == "golden_hour":
        return "sunset amber"
    if style == "cyberpunk":
        return "pink purple violet"
    if style == "luxury_product":
        return "obsidian gold"
    if style == "architectural_viz":
        return "twilight warm cool"
    return "purple blue night"


def _detect_style(lower: str, explicit_style: str = None) -> str:
    if explicit_style:
        key = str(explicit_style).strip().lower().replace(" ", "_").replace("-", "_")
        if key in STYLE_CONFIGS:
            return key
    for style_key, words in _STYLE_KEYWORDS:
        if _contains(lower, words):
            return style_key
    return "futuristic_scifi"


def _detect_environment(lower: str, subject_type: str) -> str:
    if _contains(lower, ("sunset", "sunrise", "dawn", "dusk", "twilight", "alpenglow")):
        return "golden_hour"
    if _contains(lower, ("night", "midnight", "dark", "neon", "2080", "2090")):
        return "night"
    if _contains(lower, ("studio", "commercial", "product", "advertisement")) or subject_type == "phone":
        return "studio"
    if subject_type == "architecture":
        return "golden_hour"
    if subject_type == "city":
        return "night"
    return "day"


def interpret_creative_prompt(
    prompt: str,
    kind: str = "image",
    style: str = None,
    aspect_ratio: str = None,
    resolution: str = None,
) -> Dict:
    text = str(prompt or "").strip()
    if not text:
        raise ValueError("Creative prompt cannot be empty.")
    if len(text) > 5000:
        raise ValueError("Creative prompt must be 5,000 characters or fewer.")
    lower = text.lower()

    subject_type = "general"
    for candidate, words in _SUBJECT_KEYWORDS:
        if _contains(lower, words):
            subject_type = candidate
            break

    resolved_style = _detect_style(lower, explicit_style=style)
    style_config = dict(STYLE_CONFIGS[resolved_style])
    environment = _detect_environment(lower, subject_type)
    palette = _detect_palette(lower, resolved_style, environment)

    geography = None
    for geo, words in _GEOGRAPHY_KEYWORDS.items():
        if _contains(lower, words):
            geography = geo
            break

    if aspect_ratio and str(aspect_ratio).strip() in {"16:9", "9:16", "1:1", "4:3"}:
        resolved_ar = str(aspect_ratio).strip()
    elif "9:16" in lower or _contains(lower, ("short", "reel", "vertical", "story")):
        resolved_ar = "9:16"
    elif "1:1" in lower or _contains(lower, ("square", "avatar")):
        resolved_ar = "1:1"
    elif "4:3" in lower:
        resolved_ar = "4:3"
    else:
        resolved_ar = "16:9"

    if resolution and str(resolution).strip().lower() in {"720", "1080", "4k"}:
        resolved_res = str(resolution).strip().lower()
    elif "4k" in lower or "1440" in lower:
        resolved_res = "4k"
    elif "1080" in lower or "full hd" in lower or "fhd" in lower or "1920" in lower:
        resolved_res = "1080"
    else:
        resolved_res = "1080" if subject_type == "city" and resolved_ar == "16:9" else "720"

    width, height = SIZE_MAP.get((resolved_ar, resolved_res), (1280, 720))

    effects: List[str] = []
    for word in (
        "rain", "fog", "mist", "reflection", "reflections", "particles",
        "stars", "glow", "bloom", "motion", "metro", "garden", "gardens",
        "skybridge", "bridges", "volumetric",
    ):
        if re.search(rf"\b{re.escape(word)}\b", lower):
            effects.append(word)
    if environment in {"night", "golden_hour"} and "fog" not in effects:
        effects.append("fog")
    if subject_type in {"city", "architecture", "vehicle", "phone"} and "reflections" not in effects:
        effects.append("reflections")

    materials = [m for m in _MATERIAL_KEYWORDS if re.search(rf"\b{re.escape(m)}\b", lower)]
    if not materials:
        defaults = {
            "city": ["glass", "steel", "concrete", "vegetation"],
            "vehicle": ["carbon", "glass", "chrome", "metal"],
            "phone": ["titanium", "glass", "aluminum"],
            "architecture": ["concrete", "glass", "cedar", "water"],
            "mountain": ["stone", "snow", "water", "foliage"],
            "poster": ["glass", "metal"],
        }
        materials = defaults.get(subject_type, ["glass", "metal"])

    if _contains(lower, ("elevated", "aerial", "drone", "bird", "overview", "high angle")):
        camera_angle = "elevated_aerial"
        camera_label = "elevated cinematic aerial perspective"
        focal_mm = 24
    elif _contains(lower, ("low angle", "hero", "worm")):
        camera_angle = "low_hero"
        camera_label = "low-angle dramatic hero shot"
        focal_mm = 28
    elif subject_type in {"phone", "poster"}:
        camera_angle = "studio_three_quarter"
        camera_label = "studio three-quarter product perspective"
        focal_mm = 85
    else:
        camera_angle = "wide_cinematic"
        camera_label = "wide cinematic establishing perspective"
        focal_mm = 35

    lighting_mode = {
        "night": "night_city" if subject_type == "city" else "cyberpunk_neon",
        "golden_hour": "sunset_golden",
        "studio": "studio_three_point",
        "day": "daylight_atmospheric",
    }[environment]

    lighting_spec = {
        "mode": lighting_mode,
        "direction": "upper-left key light with opposing cool/teal rim light",
        "intensity": "high" if environment in {"night", "studio"} else "medium-high",
        "color": palette,
        "bloom_strength": style_config["bloom_strength"],
        "fog": True if style_config["fog_strength"] > 0.25 else ("fog" in effects),
        "fog_strength": style_config["fog_strength"],
        "reflections": "reflections" in effects or "reflection" in effects,
        "rim_light": True,
        "volumetric": "volumetric" in effects or environment in {"night", "golden_hour", "studio"},
    }

    composition_map = {
        "city": {
            "foreground": "smart boulevard with wet reflections, LED lane guidance, lush gardens, and vehicle light trails",
            "middle_ground": "hero skyscrapers with varied Indian neo-futuristic silhouettes, vertical gardens, skybridges, and curving elevated metro",
            "background": "multi-layer hazy skyline silhouettes beneath glowing purple-blue night sky",
            "depth_layers": 5,
        },
        "phone": {
            "foreground": "obsidian reflective plinth with soft contact shadow and edge caustic reflection",
            "middle_ground": "perspective-angled titanium smartphone with multi-lens sapphire camera array and glowing OLED screen",
            "background": "three-point studio cyclorama gradient with volumetric rim light",
            "depth_layers": 3,
        },
        "architecture": {
            "foreground": "infinity pool with rippled planar reflection and twilight landscaping",
            "middle_ground": "cantilevered glass-and-concrete modernist villa with warm lit interiors and cedar soffits",
            "background": "soft dusk ridge silhouette beneath twilight sky",
            "depth_layers": 4,
        },
        "vehicle": {
            "foreground": "wet reflective dark studio floor with mirrored headlight/taillight glow",
            "middle_ground": "sculptural aerodynamic futuristic coupe with metallic paint reflections and turbine wheels",
            "background": "volumetric light cone against moody atmospheric gradient",
            "depth_layers": 4,
        },
        "mountain": {
            "foreground": "glacial alpine lake with rippled mountain reflection and pine silhouettes",
            "middle_ground": "ridged rocky mountain faces with directional alpenglow highlights and snow",
            "background": "haze-layered distant peaks beneath dramatic sky",
            "depth_layers": 5,
        },
    }
    composition = composition_map.get(subject_type, {
        "foreground": "layered visual anchor elements",
        "middle_ground": "primary focal centerpiece",
        "background": "atmospheric environment backdrop",
        "depth_layers": 3,
    })

    mood = "epic dramatic" if _contains(lower, ("breathtaking", "epic", "dramatic", "cinematic")) else (
        "refined luxury" if resolved_style in {"luxury_product", "architectural_viz"} else
        "electric cyberpunk" if resolved_style == "cyberpunk" else "atmospheric"
    )

    return {
        "kind": "video" if kind == "video" else "image",
        "subject": text,
        "subject_type": subject_type,
        "geography": geography,
        "environment": environment,
        "style": resolved_style,
        "style_label": style_config["label"],
        "style_config": style_config,
        "lighting": palette,
        "lighting_spec": lighting_spec,
        "palette": palette,
        "effects": effects,
        "camera": camera_label,
        "camera_spec": {"angle": camera_angle, "focal_length_mm": focal_mm},
        "materials": materials,
        "composition": composition,
        "mood": mood,
        "aspect_ratio": resolved_ar,
        "resolution": resolved_res,
        "width": width,
        "height": height,
        "validated": True,
    }
