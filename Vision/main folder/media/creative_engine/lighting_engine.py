"""Linear-space cinematic lighting, atmosphere, reflections, and post-processing."""

import cv2
import numpy as np


def fbm_noise_2d(height: int, width: int, seed: int = 42, octaves: int = 5, base_res: int = 8) -> np.ndarray:
    """Fast tile-free fractal Brownian motion (FBM) noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((height, width), dtype=np.float32)
    amp = 0.5
    norm = 0.0
    for i in range(octaves):
        gh = max(2, base_res * (2 ** i))
        gw = max(2, int(base_res * (width / max(1, height)) * (2 ** i)))
        grid = rng.random((gh, gw), dtype=np.float32)
        layer = cv2.resize(grid, (width, height), interpolation=cv2.INTER_CUBIC)
        acc += layer * amp
        norm += amp
        amp *= 0.5
    acc /= max(norm, 1e-6)
    return np.clip(acc, 0.0, 1.0)


def build_sky_canvas(
    width: int,
    height: int,
    top_rgb,
    mid_rgb,
    horizon_rgb,
    *,
    horizon_ratio: float = 0.62,
    stars: bool = False,
    nebula_color=None,
    seed: int = 7,
) -> np.ndarray:
    """Create a rich float32 RGB sky in [0, 1] with clouds/nebula and optional starfield."""
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    h_pos = float(np.clip(horizon_ratio, 0.2, 0.95))

    top = np.array(top_rgb, dtype=np.float32) / 255.0
    mid = np.array(mid_rgb, dtype=np.float32) / 255.0
    hor = np.array(horizon_rgb, dtype=np.float32) / 255.0

    t1 = np.clip(y / max(0.05, h_pos * 0.62), 0.0, 1.0)[..., None]
    t2 = np.clip((y - h_pos * 0.62) / max(0.05, h_pos * 0.38), 0.0, 1.0)[..., None]
    sky = top * (1.0 - t1) + mid * t1
    sky = sky * (1.0 - t2) + hor * t2
    sky = np.repeat(sky, width, axis=1)

    # Procedural cloud / atmospheric band structure
    clouds = fbm_noise_2d(height, width, seed=seed, octaves=5, base_res=5)
    cloud_mask = np.clip((clouds - 0.42) * 2.1, 0.0, 1.0)
    sky_fade = np.clip(1.0 - np.abs(y - h_pos * 0.55) / (h_pos * 0.72), 0.0, 1.0)
    cloud_alpha = (cloud_mask * sky_fade * 0.26)[..., None]
    c_col = np.array(nebula_color if nebula_color is not None else horizon_rgb, dtype=np.float32) / 255.0
    sky = sky * (1.0 - cloud_alpha) + c_col * cloud_alpha

    if stars:
        rng = np.random.default_rng(seed + 101)
        star_limit = int(height * h_pos * 0.72)
        count = max(90, (width * max(1, star_limit)) // 3800)
        xs = rng.integers(0, width, size=count)
        ys = rng.integers(0, max(1, star_limit), size=count)
        bright = rng.uniform(0.35, 1.0, size=count)
        for sx, sy, br in zip(xs, ys, bright):
            fade = max(0.0, 1.0 - sy / max(1, star_limit))
            val = br * fade
            sky[sy, sx] = np.clip(sky[sy, sx] + np.array([val * 0.9, val * 0.94, val]), 0.0, 1.0)

    return sky


def add_radial_glow(
    canvas: np.ndarray,
    cx: float,
    cy: float,
    radius_x: float,
    radius_y: float,
    color_rgb,
    intensity: float = 0.6,
) -> np.ndarray:
    """Additive elliptical radial light source / scatter glow in float32 RGB."""
    h, w = canvas.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    d2 = ((xx - cx) / max(1.0, radius_x)) ** 2 + ((yy - cy) / max(1.0, radius_y)) ** 2
    falloff = np.exp(-d2 * 2.1).astype(np.float32)
    col = (np.array(color_rgb, dtype=np.float32) / 255.0) * float(intensity)
    return canvas + falloff[..., None] * col


def apply_atmospheric_fog(
    canvas: np.ndarray,
    y_horizon: int,
    color_rgb,
    strength: float = 0.35,
    band_height_ratio: float = 0.24,
) -> np.ndarray:
    """Apply altitude-aware exponential atmospheric haze around the horizon."""
    h = canvas.shape[0]
    y = np.arange(h, dtype=np.float32)[:, None]
    sigma = max(12.0, h * band_height_ratio)
    band = np.exp(-0.5 * ((y - y_horizon) / sigma) ** 2)
    alpha = np.clip(band * float(strength), 0.0, 0.92)[..., None]
    fog_col = np.array(color_rgb, dtype=np.float32) / 255.0
    return canvas * (1.0 - alpha) + fog_col * alpha


def add_volumetric_shafts(
    canvas: np.ndarray,
    origin_x: float,
    origin_y: float,
    color_rgb,
    strength: float = 0.16,
    ray_count: int = 5,
) -> np.ndarray:
    """Soft directional volumetric light beams / crepuscular rays."""
    h, w = canvas.shape[:2]
    mask = np.zeros((h, w), dtype=np.float32)
    yy, xx = np.indices((h, w), dtype=np.float32)
    dx = xx - origin_x
    dy = yy - origin_y
    dist = np.sqrt(dx * dx + dy * dy) / max(1.0, float(np.hypot(w, h)))
    angle = np.arctan2(dy, dx)
    wave = np.sin(angle * ray_count + 0.4) * 0.5 + 0.5
    wave2 = np.sin(angle * (ray_count * 1.7) - 0.9) * 0.5 + 0.5
    rays = (wave ** 3) * 0.65 + (wave2 ** 4) * 0.35
    radial = np.clip(1.0 - dist * 1.35, 0.0, 1.0) ** 1.6
    mask = rays * radial * float(strength)
    mask = cv2.GaussianBlur(mask, (0, 0), sigmaX=max(4.0, w / 160.0))
    col = np.array(color_rgb, dtype=np.float32) / 255.0
    return canvas + mask[..., None] * col


def apply_rippled_reflection(
    canvas: np.ndarray,
    surface_y: int,
    *,
    ripple_strength: float = 2.6,
    tint_rgb=(18, 28, 52),
    fresnel_base: float = 0.42,
    blur_sigma: float = 2.2,
    seed: int = 23,
) -> np.ndarray:
    """Replace the lower region with a physically inspired rippled mirror reflection."""
    h, w = canvas.shape[:2]
    sy = int(np.clip(surface_y, int(h * 0.25), h - 8))
    ref_h = h - sy
    src_h = min(sy, ref_h)
    reflected = np.zeros((ref_h, w, 3), dtype=np.float32)
    strip = canvas[sy - src_h:sy, :, :][::-1]
    reflected[:src_h] = strip
    if ref_h > src_h:
        reflected[src_h:] = strip[-1:]

    # Horizontal perspective wave ripple distortion
    y_norm = np.linspace(0.0, 1.0, ref_h, dtype=np.float32)[:, None]
    x_grid, y_grid = np.meshgrid(
        np.arange(w, dtype=np.float32),
        np.arange(ref_h, dtype=np.float32),
    )
    freq = 0.16 + 0.08 * (1.0 - y_norm)
    wave = (
        np.sin(y_grid * freq * 3.1 + x_grid * 0.025 + seed)
        + 0.5 * np.cos(y_grid * freq * 6.3 - x_grid * 0.04)
    )
    map_x = np.clip(x_grid + wave * ripple_strength * (0.25 + 1.15 * y_norm), 0, w - 1)
    map_y = np.clip(y_grid + wave * 0.35 * y_norm, 0, ref_h - 1)
    distorted = cv2.remap(reflected, map_x, map_y, cv2.INTER_LINEAR)

    # Vertical specular streak blur + mild horizontal ripple soften
    distorted = cv2.GaussianBlur(distorted, (0, 0), sigmaX=blur_sigma * 0.7, sigmaY=blur_sigma * 1.9)

    tint = np.array(tint_rgb, dtype=np.float32) / 255.0
    fresnel = np.clip(fresnel_base + (1.0 - fresnel_base) * (y_norm ** 0.85) * 0.55, 0.0, 0.88)[..., None]
    result = canvas.copy()
    result[sy:] = distorted * (1.0 - fresnel) + tint * fresnel
    return result


def apply_bloom(canvas: np.ndarray, threshold: float = 0.62, strength: float = 0.45) -> np.ndarray:
    """Multi-scale Gaussian HDR bloom pass on float32 RGB canvas."""
    if strength <= 0.001:
        return canvas
    lum = 0.2126 * canvas[..., 0] + 0.7152 * canvas[..., 1] + 0.0722 * canvas[..., 2]
    mask = np.clip((lum - threshold) / max(0.05, 1.0 - threshold), 0.0, 1.0)
    bright = canvas * mask[..., None]

    h, w = canvas.shape[:2]
    scale = max(1.0, w / 1280.0)
    b1 = cv2.GaussianBlur(bright, (0, 0), sigmaX=5.0 * scale)
    b2 = cv2.GaussianBlur(bright, (0, 0), sigmaX=16.0 * scale)
    b3 = cv2.GaussianBlur(bright, (0, 0), sigmaX=38.0 * scale)
    glow = b1 * 0.45 + b2 * 0.35 + b3 * 0.20
    return canvas + glow * float(strength)


def aces_tonemap(canvas: np.ndarray, exposure: float = 1.08) -> np.ndarray:
    """ACES filmic curve for smooth highlight roll-off without clipped bands."""
    x = np.maximum(0.0, canvas * float(exposure))
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    mapped = (x * (a * x + b)) / (x * (c * x + d) + e)
    return np.clip(mapped, 0.0, 1.0)


def cinematic_grade(
    canvas: np.ndarray,
    *,
    bloom_strength: float = 0.42,
    contrast: float = 1.10,
    saturation: float = 1.08,
    vignette: float = 0.25,
    grain: float = 0.008,
    seed: int = 11,
) -> np.ndarray:
    """Apply bloom, ACES tone mapping, saturation, subtle vignette, and micro-grain; returns uint8 BGR."""
    out = apply_bloom(canvas, threshold=0.58, strength=bloom_strength)
    out = aces_tonemap(out, exposure=1.06)

    # Contrast around mid-grey
    out = np.clip((out - 0.5) * float(contrast) + 0.5, 0.0, 1.0)

    # Saturation control
    lum = (0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2])[..., None]
    out = np.clip(lum + (out - lum) * float(saturation), 0.0, 1.0)

    # Soft vignette
    if vignette > 0:
        h, w = out.shape[:2]
        yy, xx = np.ogrid[:h, :w]
        dx = (xx - w * 0.5) / max(1.0, w * 0.55)
        dy = (yy - h * 0.5) / max(1.0, h * 0.55)
        vig = 1.0 - np.clip((dx * dx + dy * dy) * float(vignette) * 0.55, 0.0, float(vignette))
        out *= vig[..., None]

    # Delicate film micro-grain (breaks up gradient banding)
    if grain > 0:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0, float(grain), size=out.shape[:2]).astype(np.float32)
        out = np.clip(out + noise[..., None], 0.0, 1.0)

    rgb_u8 = (out * 255.0).astype(np.uint8)
    return cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2BGR)
