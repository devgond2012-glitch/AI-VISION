"""Quantitative image quality evaluation and honest capability reporting."""

import cv2
import numpy as np


def evaluate_image_quality(bgr_image: np.ndarray, expected_width: int = None, expected_height: int = None, style: str = "") -> dict:
    """Measure luminance, contrast, dynamic range, detail sharpness, clipping, and color balance."""
    if bgr_image is None or bgr_image.size == 0:
        return {"valid": False, "issues": ["Image buffer is empty."]}

    h, w = bgr_image.shape[:2]
    gray = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2GRAY)
    mean_lum = float(gray.mean())
    std_lum = float(gray.std())
    p5, p95 = np.percentile(gray, [5, 95])
    dynamic_range = float(p95 - p5)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    clipped_white = float(np.mean(gray >= 253))
    clipped_black = float(np.mean(gray <= 2))

    hsv = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2HSV)
    mean_sat = float(hsv[..., 1].mean())

    issues = []
    if expected_width and w != expected_width:
        issues.append(f"Expected width {expected_width}, got {w}.")
    if expected_height and h != expected_height:
        issues.append(f"Expected height {expected_height}, got {h}.")
    if mean_lum < 12:
        issues.append("Image is severely underexposed.")
    if mean_lum > 235:
        issues.append("Image is overexposed.")
    if std_lum < 18:
        issues.append("Low global contrast.")
    if dynamic_range < 55:
        issues.append("Narrow tonal dynamic range.")
    if sharpness < 18:
        issues.append("Low structural edge detail.")
    if clipped_white > 0.18:
        issues.append("Excessive clipped highlights.")

    # Heuristic quality score (0..100) for internal diagnostics
    score = 100.0
    if std_lum < 28:
        score -= (28 - std_lum) * 1.4
    if dynamic_range < 90:
        score -= (90 - dynamic_range) * 0.45
    if sharpness < 60:
        score -= (60 - sharpness) * 0.4
    if clipped_white > 0.08:
        score -= (clipped_white - 0.08) * 120
    if clipped_black > 0.35:
        score -= (clipped_black - 0.35) * 60
    score = round(float(np.clip(score, 0.0, 100.0)), 1)

    honest_claim = (
        "stylized_procedural_cinematic"
        if style != "minimalist_vector"
        else "vector_artwork"
    )

    return {
        "valid": len(issues) == 0,
        "quality_score": score,
        "width": w,
        "height": h,
        "luminance": round(mean_lum, 2),
        "contrast": round(std_lum, 2),
        "dynamic_range": round(dynamic_range, 2),
        "sharpness": round(sharpness, 2),
        "saturation": round(mean_sat, 2),
        "clipped_white_pct": round(clipped_white * 100.0, 2),
        "clipped_black_pct": round(clipped_black * 100.0, 2),
        "render_classification": honest_claim,
        "is_photorealistic_model": False,
        "issues": issues,
    }


def apply_controlled_correction(bgr_image: np.ndarray, report: dict) -> np.ndarray:
    """Apply gentle, artifact-safe tonal correction if the validator detects issues."""
    out = bgr_image.copy()
    issues = " ".join(report.get("issues", [])).lower()
    if "underexposed" in issues:
        out = cv2.convertScaleAbs(out, alpha=1.18, beta=14)
    elif "overexposed" in issues:
        out = cv2.convertScaleAbs(out, alpha=0.88, beta=-8)
    if "contrast" in issues or "dynamic range" in issues:
        lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.45, tileGridSize=(8, 8))
        l = clahe.apply(l)
        out = cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)
    if "detail" in issues:
        blur = cv2.GaussianBlur(out, (0, 0), sigmaX=1.1)
        out = cv2.addWeighted(out, 1.22, blur, -0.22, 0)
    return out


def check_local_ai_capability() -> dict:
    """Honest hardware check for optional local diffusion models."""
    cuda_available = False
    device_name = "CPU"
    vram_gb = 0.0
    torch_version = None
    try:
        import torch

        torch_version = getattr(torch, "__version__", None)
        cuda_available = bool(torch.cuda.is_available())
        if cuda_available:
            device_name = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            vram_gb = round(props.total_memory / (1024 ** 3), 2)
    except Exception:
        pass

    diffusers_installed = False
    try:
        import importlib.util

        diffusers_installed = importlib.util.find_spec("diffusers") is not None
    except Exception:
        pass

    local_diffusion_ready = cuda_available and vram_gb >= 6.0 and diffusers_installed
    return {
        "procedural_engine": "ready",
        "svg_engine": "ready",
        "local_diffusion_ready": local_diffusion_ready,
        "torch_version": torch_version,
        "cuda_available": cuda_available,
        "device": device_name,
        "vram_gb": vram_gb,
        "diffusers_installed": diffusers_installed,
        "recommended_method": "local_diffusion" if local_diffusion_ready else "procedural",
        "note": (
            "Local GPU diffusion is ready."
            if local_diffusion_ready
            else "Running CPU-only without local diffusion weights; Vision uses the V3 cinematic procedural engine (Pillow/NumPy/OpenCV)."
        ),
    }
