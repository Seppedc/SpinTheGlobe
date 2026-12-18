"""Enhance WorldMap_Parchment.png into a rich aged antique atlas while preserving
exact 1:1 coastline positions so Unity country pin coordinates never shift.
"""
from __future__ import annotations

import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


REPO_ROOT = Path(__file__).resolve().parents[3]
MAP_PATH = (
    REPO_ROOT
    / "SpinTheGlobe"
    / "Assets"
    / "DetectiveDesk"
    / "Art"
    / "Environment"
    / "WorldMap"
    / "Textures"
    / "WorldMap_Parchment.png"
)


def make_fbm_noise(w: int, h: int, seed: int = 42, octaves: int = 5) -> np.ndarray:
    """Fast tile-free multi-scale smooth noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for i in range(octaves):
        scale = 2 ** (octaves - i + 1)
        gw = max(4, w // scale)
        gh = max(4, h // scale)
        grid = rng.random((gh, gw), dtype=np.float32)
        layer = Image.fromarray((grid * 255).astype(np.uint8), mode="L").resize(
            (w, h), Image.Resampling.BICUBIC
        )
        acc += (np.asarray(layer, dtype=np.float32) / 255.0) * amp
        total += amp
        amp *= 0.5
    acc /= total
    return acc


def draw_compass_rose(draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int, color_dark, color_light):
    # Outer rings
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=color_dark, width=2)
    r_inner = int(radius * 0.86)
    draw.ellipse((cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner), outline=color_dark, width=1)
    r_mid = int(radius * 0.55)
    draw.ellipse((cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid), outline=color_dark, width=1)

    # Tick marks
    for deg in range(0, 360, 15):
        ang = math.radians(deg)
        t_in = radius * (0.86 if deg % 45 == 0 else 0.91)
        x0 = cx + math.cos(ang) * t_in
        y0 = cy + math.sin(ang) * t_in
        x1 = cx + math.cos(ang) * radius
        y1 = cy + math.sin(ang) * radius
        draw.line((x0, y0, x1, y1), fill=color_dark, width=2 if deg % 45 == 0 else 1)

    # 4 minor points (NE, SE, SW, NW)
    for deg in (45, 135, 225, 315):
        ang = math.radians(deg)
        ang_l = ang - math.radians(18)
        ang_r = ang + math.radians(18)
        p_tip = (cx + math.cos(ang) * radius * 0.72, cy + math.sin(ang) * radius * 0.72)
        p_l = (cx + math.cos(ang_l) * radius * 0.14, cy + math.sin(ang_l) * radius * 0.14)
        p_r = (cx + math.cos(ang_r) * radius * 0.14, cy + math.sin(ang_r) * radius * 0.14)
        draw.polygon([p_tip, p_l, (cx, cy)], fill=color_dark)
        draw.polygon([p_tip, (cx, cy), p_r], fill=color_light, outline=color_dark)

    # 4 cardinal points (N, E, S, W)
    for deg in (0, 90, 180, 270):
        ang = math.radians(deg)
        ang_l = ang - math.radians(22)
        ang_r = ang + math.radians(22)
        p_tip = (cx + math.cos(ang) * radius * 1.05, cy + math.sin(ang) * radius * 1.05)
        p_l = (cx + math.cos(ang_l) * radius * 0.18, cy + math.sin(ang_l) * radius * 0.18)
        p_r = (cx + math.cos(ang_r) * radius * 0.18, cy + math.sin(ang_r) * radius * 0.18)
        draw.polygon([p_tip, p_l, (cx, cy)], fill=color_dark)
        draw.polygon([p_tip, (cx, cy), p_r], fill=color_light, outline=color_dark)

    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=color_dark)


def find_serif_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\georgia.ttf",
        r"C:\Windows\Fonts\times.ttf",
        r"C:\Windows\Fonts\palatino.ttf",
        r"C:\Windows\Fonts\GARA.TTF",
    ]
    for path in candidates:
        p = Path(path)
        if p.exists():
            return ImageFont.truetype(str(p), size=size)
    return ImageFont.load_default()


def enhance_map(path: Path) -> None:
    src = Image.open(path).convert("RGB")
    w, h = src.size
    arr = np.asarray(src, dtype=np.float32) / 255.0

    # In the existing flat map:
    # Parchment ocean ~ (0.87, 0.81, 0.67) — higher R, higher luminance
    # Olive land      ~ (0.58, 0.56, 0.43) — darker
    # Lines/text      ~ dark brownish
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    is_land = np.clip((0.71 - lum) / 0.14, 0.0, 1.0)
    # Exclude very dark ink lines/borders/text so we keep them crisp
    is_ink = np.clip((0.46 - lum) / 0.14, 0.0, 1.0)
    land_mask = is_land * (1.0 - is_ink)

    # Smooth subtle coastline halo (coastal bathymetry tint)
    land_pil = Image.fromarray((np.clip(is_land, 0, 1) * 255).astype(np.uint8), mode="L")
    halo_wide = np.asarray(land_pil.filter(ImageFilter.GaussianBlur(10)), dtype=np.float32) / 255.0
    halo_tight = np.asarray(land_pil.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    coast_band = np.clip(halo_wide - land_mask * 0.85, 0.0, 1.0)
    inland_rim = np.clip(land_mask - halo_tight * 0.85, 0.0, 1.0)

    # Multi-scale antique paper & watercolor noise
    noise_macro = make_fbm_noise(w, h, seed=11, octaves=4)
    noise_mid = make_fbm_noise(w, h, seed=29, octaves=5)
    rng = np.random.default_rng(77)
    grain = (rng.random((h, w), dtype=np.float32) - 0.5) * 0.055

    # Rich antique parchment ocean palette (warm aged vellum -> tea-stained sepia)
    ocean_a = np.array([0.79, 0.69, 0.51], dtype=np.float32)
    ocean_b = np.array([0.66, 0.54, 0.37], dtype=np.float32)
    ocean_col = ocean_a * (1.0 - noise_macro[..., None]) + ocean_b * noise_macro[..., None]
    ocean_col *= (0.93 + 0.12 * noise_mid[..., None])
    # Subtle warm teal-umber bathymetry hugging coastlines
    coast_tint = np.array([0.52, 0.45, 0.33], dtype=np.float32)
    ocean_col = ocean_col * (1.0 - coast_band[..., None] * 0.42) + coast_tint * (coast_band[..., None] * 0.42)

    # Rich antique hand-tinted landmass palette (warm ochre/olive/sienna watercolor)
    land_a = np.array([0.58, 0.47, 0.31], dtype=np.float32)  # warm antique ochre-tan
    land_b = np.array([0.46, 0.41, 0.28], dtype=np.float32)  # muted aged olive-umber
    land_c = np.array([0.56, 0.38, 0.26], dtype=np.float32)  # subtle warm sienna
    blend_ab = np.clip(noise_macro * 1.15 - 0.08, 0.0, 1.0)[..., None]
    blend_c = np.clip(noise_mid * 1.2 - 0.45, 0.0, 1.0)[..., None] * 0.48
    land_col = land_a * (1.0 - blend_ab) + land_b * blend_ab
    land_col = land_col * (1.0 - blend_c) + land_c * blend_c
    # Slight darkened sepia rim just inside coastlines
    rim_col = np.array([0.27, 0.20, 0.13], dtype=np.float32)
    land_col = land_col * (1.0 - inland_rim[..., None] * 0.45) + rim_col * (inland_rim[..., None] * 0.45)

    # Composite ocean + land
    out = ocean_col * (1.0 - land_mask[..., None]) + land_col * land_mask[..., None]

    # Blend back original crisp dark ink (borders, graticule lines, coastline strokes, header/footer text)
    ink_color = np.array([0.19, 0.14, 0.09], dtype=np.float32)
    out = out * (1.0 - is_ink[..., None] * 0.85) + ink_color * (is_ink[..., None] * 0.85)

    # Subtle vertical map fold lines (like a real antique rolled/folded atlas)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for fx in (0.25, 0.50, 0.75):
        dist = np.abs(xx / w - fx)
        crease = np.exp(-(dist ** 2) / (2 * 0.0022 ** 2))
        out *= (1.0 - crease[..., None] * 0.075)
    # Subtle horizontal fold
    dist_y = np.abs(yy / h - 0.5)
    crease_y = np.exp(-(dist_y ** 2) / (2 * 0.003 ** 2))
    out *= (1.0 - crease_y[..., None] * 0.06)

    # Add fine paper grain
    out += grain[..., None]

    # Warm umber edge vignette matching the framed wall map in ConceptArt_CleanStand.jpg
    nx = (xx / (w - 1)) * 2.0 - 1.0
    ny = (yy / (h - 1)) * 2.0 - 1.0
    rad = np.sqrt((nx * 0.96) ** 2 + (ny * 1.02) ** 2)
    vig = np.clip((rad - 0.58) / 0.72, 0.0, 1.0) ** 1.55
    vig_color = np.array([0.14, 0.10, 0.06], dtype=np.float32)
    out = out * (1.0 - vig[..., None] * 0.58) + vig_color * (vig[..., None] * 0.58)

    out_img = Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), mode="RGB")

    # Add subtle vintage compass rose & clean ocean labels
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    ink_rgba = (46, 33, 21, 185)
    light_rgba = (196, 170, 126, 130)

    # Compass rose tucked neatly in empty lower-left Pacific Ocean (no continent overlap)
    draw_compass_rose(draw, int(w * 0.145), int(h * 0.790), 54, ink_rgba, light_rgba)

    # Subtle ocean labels positioned in open ocean away from country pins
    font_ocean = find_serif_font(22)
    font_ocean_sm = find_serif_font(18)

    def draw_spaced_text(text: str, cx: int, cy: int, font, fill, tracking: int = 4):
        widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
        total_w = sum(widths) + tracking * max(0, len(text) - 1)
        x = cx - total_w // 2
        for ch, cw in zip(text, widths):
            draw.text((x, cy), ch, font=font, fill=fill)
            x += cw + tracking

    label_fill = (52, 38, 24, 155)
    draw_spaced_text("ATLANTIC", int(w * 0.365), int(h * 0.375), font_ocean, label_fill, tracking=5)
    draw_spaced_text("OCEAN", int(w * 0.365), int(h * 0.410), font_ocean_sm, label_fill, tracking=6)

    draw_spaced_text("INDIAN", int(w * 0.675), int(h * 0.625), font_ocean, label_fill, tracking=5)
    draw_spaced_text("OCEAN", int(w * 0.675), int(h * 0.660), font_ocean_sm, label_fill, tracking=6)

    draw_spaced_text("PACIFIC", int(w * 0.860), int(h * 0.455), font_ocean, label_fill, tracking=5)
    draw_spaced_text("OCEAN", int(w * 0.860), int(h * 0.490), font_ocean_sm, label_fill, tracking=6)

    draw_spaced_text("PACIFIC", int(w * 0.145), int(h * 0.560), font_ocean, label_fill, tracking=5)
    draw_spaced_text("OCEAN", int(w * 0.145), int(h * 0.595), font_ocean_sm, label_fill, tracking=6)

    final_img = Image.alpha_composite(out_img.convert("RGBA"), overlay).convert("RGB")
    final_img.save(path, format="PNG", optimize=True)
    print(f"Enhanced {path} ({final_img.size[0]}x{final_img.size[1]})")


if __name__ == "__main__":
    enhance_map(MAP_PATH)
