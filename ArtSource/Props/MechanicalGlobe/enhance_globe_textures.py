"""Upgrade MechanicalGlobe cartography and RPM dial textures in place while keeping
exact 1:1 equirectangular coastlines and exact 0..5 gauge needle calibration angles.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_DIR = REPO_ROOT / "ArtSource" / "Props" / "MechanicalGlobe" / "Textures"
UNITY_DIR = (
    REPO_ROOT
    / "SpinTheGlobe"
    / "Assets"
    / "DetectiveDesk"
    / "Art"
    / "Props"
    / "MechanicalGlobe"
    / "Textures"
)


def make_fbm_noise(w: int, h: int, seed: int = 42, octaves: int = 5) -> np.ndarray:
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
    return acc / total


def find_serif_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\georgiab.ttf", r"C:\Windows\Fonts\timesbd.ttf", r"C:\Windows\Fonts\GARA.TTF"]
        if bold
        else [r"C:\Windows\Fonts\georgia.ttf", r"C:\Windows\Fonts\times.ttf", r"C:\Windows\Fonts\GARA.TTF"]
    )
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            return ImageFont.truetype(str(fp), size=size)
    return ImageFont.load_default()


def enhance_world_cartography() -> None:
    src_path = UNITY_DIR / "WorldCartography_BaseColor.png"
    img = Image.open(src_path).convert("RGB")
    w, h = img.size
    arr = np.asarray(img, dtype=np.float32) / 255.0

    # Original map: ocean is dark teal-navy (lum ~0.16), land is flat tan (lum ~0.50+)
    lum = 0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]
    is_land = np.clip((lum - 0.28) / 0.14, 0.0, 1.0)
    # Detect existing thin grid lines in ocean (slightly brighter than base ocean)
    ocean_only = 1.0 - is_land
    is_grid = np.clip((lum - 0.205) / 0.05, 0.0, 1.0) * ocean_only

    # Smooth halos for vintage bathymetry & raised-coast rim shading
    land_pil = Image.fromarray((is_land * 255).astype(np.uint8), mode="L")
    halo_wide = np.asarray(land_pil.filter(ImageFilter.GaussianBlur(14)), dtype=np.float32) / 255.0
    halo_tight = np.asarray(land_pil.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
    coast_outer = np.clip(halo_wide - is_land, 0.0, 1.0)
    coast_edge = np.clip(halo_tight * (1.0 - halo_tight) * 4.0, 0.0, 1.0)
    inland_rim = np.clip(is_land - halo_tight, 0.0, 1.0)

    n_macro = make_fbm_noise(w, h, seed=101, octaves=4)
    n_mid = make_fbm_noise(w, h, seed=202, octaves=5)
    rng = np.random.default_rng(303)
    grain = (rng.random((h, w), dtype=np.float32) - 0.5) * 0.032

    # Deep midnight-navy satin ocean (matches ConceptArt_CleanStand.jpg)
    ocean_deep = np.array([0.075, 0.130, 0.195], dtype=np.float32)
    ocean_mid = np.array([0.115, 0.185, 0.245], dtype=np.float32)
    ocean_col = ocean_deep * (1.0 - n_macro[..., None]) + ocean_mid * n_macro[..., None]
    ocean_col *= (0.90 + 0.18 * n_mid[..., None])
    # Soft lighter slate-blue bathymetry shelf hugging coastlines
    shelf_col = np.array([0.185, 0.265, 0.305], dtype=np.float32)
    ocean_col = ocean_col * (1.0 - coast_outer[..., None] * 0.52) + shelf_col * (coast_outer[..., None] * 0.52)

    # Rich antique parchment / olive-brass landmasses
    land_parch = np.array([0.72, 0.63, 0.44], dtype=np.float32)
    land_olive = np.array([0.52, 0.49, 0.34], dtype=np.float32)
    land_brass = np.array([0.66, 0.53, 0.34], dtype=np.float32)
    ab = np.clip(n_macro * 1.25 - 0.12, 0.0, 1.0)[..., None]
    bc = np.clip(n_mid * 1.3 - 0.42, 0.0, 1.0)[..., None] * 0.45
    land_col = land_parch * (1.0 - ab) + land_olive * ab
    land_col = land_col * (1.0 - bc) + land_brass * bc
    # Subtle warm dark sepia edge inside coastline for tactile engraving depth
    sepia_rim = np.array([0.28, 0.21, 0.12], dtype=np.float32)
    land_col = land_col * (1.0 - inland_rim[..., None] * 0.55) + sepia_rim * (inland_rim[..., None] * 0.55)

    out = ocean_col * (1.0 - is_land[..., None]) + land_col * is_land[..., None]

    # Fine engraved warm-brass graticule lines over ocean
    brass_grid = np.array([0.56, 0.46, 0.29], dtype=np.float32)
    out = out * (1.0 - is_grid[..., None] * 0.48) + brass_grid * (is_grid[..., None] * 0.48)

    # Crisp thin antique-gold hairline right along every coastline
    gold_coast = np.array([0.78, 0.62, 0.35], dtype=np.float32)
    out = out * (1.0 - coast_edge[..., None] * 0.38) + gold_coast * (coast_edge[..., None] * 0.38)

    # Subtle micro-grain
    out += grain[..., None]

    result = Image.fromarray(np.clip(out * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    result.save(src_path, format="PNG", optimize=True)
    if SRC_DIR.exists():
        result.save(SRC_DIR / "WorldCartography_BaseColor.png", format="PNG", optimize=True)
    print(f"Enhanced WorldCartography_BaseColor.png ({w}x{h})")


def enhance_gauge_face() -> None:
    # Keep exact 0..5 scale layout & angles of original GaugeFace_BaseColor.png
    # Render at 2x (1024x1024) for razor-sharp anti-aliasing, downsample to original 512x512 (or 1024x1024)
    src_path = UNITY_DIR / "GaugeFace_BaseColor.png"
    orig_size = Image.open(src_path).size
    s = 1024
    cx, cy = s / 2.0, s / 2.0

    # Warm aged ivory parchment dial background with subtle radial vignette
    n_bg = make_fbm_noise(s, s, seed=505, octaves=4)
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    rr = np.sqrt(((xx - cx) / (s * 0.5)) ** 2 + ((yy - cy) / (s * 0.5)) ** 2)
    base_center = np.array([0.92, 0.87, 0.74], dtype=np.float32)
    base_edge = np.array([0.76, 0.67, 0.49], dtype=np.float32)
    vig = np.clip((rr - 0.38) / 0.65, 0.0, 1.0) ** 1.4
    bg = base_center * (1.0 - vig[..., None]) + base_edge * vig[..., None]
    bg *= (0.96 + 0.06 * n_bg[..., None])
    rng = np.random.default_rng(606)
    bg += (rng.random((s, s), dtype=np.float32) - 0.5)[..., None] * 0.018

    canvas = Image.fromarray(np.clip(bg * 255.0, 0, 255).astype(np.uint8), mode="RGB").convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    ink_dark = (34, 26, 18, 245)
    ink_mid = (62, 48, 32, 200)
    red_accent = (146, 38, 28, 225)

    # Outer concentric engraved instrument rings
    for r_frac, width, col in [
        (0.455, 4, ink_dark),
        (0.440, 2, ink_mid),
        (0.365, 2, ink_mid),
    ]:
        r = s * r_frac
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=width)

    # Exact angle sweep matching original dial: 0 at 135° (bottom-left) clockwise to 5 at 405° (bottom-right) -> 270° span
    start_deg = 135.0
    sweep_deg = 270.0
    total_ticks = 50
    for i in range(total_ticks + 1):
        t = i / total_ticks
        ang = math.radians(start_deg + t * sweep_deg)
        is_major = (i % 10 == 0)
        is_half = (i % 5 == 0 and not is_major)
        r_out = s * 0.438
        r_in = s * (0.376 if is_major else (0.394 if is_half else 0.410))
        x0 = cx + math.cos(ang) * r_in
        y0 = cy + math.sin(ang) * r_in
        x1 = cx + math.cos(ang) * r_out
        y1 = cy + math.sin(ang) * r_out
        col = red_accent if i >= 40 else ink_dark
        width = 6 if is_major else (4 if is_half else 2)
        draw.line((x0, y0, x1, y1), fill=col, width=width)

    # Crisp antique serif numerals 0..5 at exact major angles
    font_num = find_serif_font(int(s * 0.072), bold=True)
    for n in range(6):
        t = n / 5.0
        ang = math.radians(start_deg + t * sweep_deg)
        r_txt = s * 0.312
        tx = cx + math.cos(ang) * r_txt
        ty = cy + math.sin(ang) * r_txt
        label = str(n)
        bbox = draw.textbbox((0, 0), label, font=font_num)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        col = red_accent if n == 5 else ink_dark
        draw.text((tx - tw / 2 - bbox[0], ty - th / 2 - bbox[1]), label, font=font_num, fill=col)

    # Elegant "RPM" engraving at lower center
    font_rpm = find_serif_font(int(s * 0.068), bold=True)
    rpm_text = "RPM"
    tracking = 10
    widths = [draw.textbbox((0, 0), ch, font=font_rpm)[2] for ch in rpm_text]
    total_w = sum(widths) + tracking * (len(rpm_text) - 1)
    rx = cx - total_w / 2
    ry = cy + s * 0.195
    for ch, cw in zip(rpm_text, widths):
        draw.text((rx, ry), ch, font=font_rpm, fill=ink_dark)
        rx += cw + tracking

    # Subtle decorative horizontal hairline under RPM
    draw.line((cx - s * 0.08, cy + s * 0.285, cx + s * 0.08, cy + s * 0.285), fill=ink_mid, width=2)

    final_img = canvas.convert("RGB").resize(orig_size, Image.Resampling.LANCZOS)
    final_img.save(src_path, format="PNG", optimize=True)
    if SRC_DIR.exists():
        final_img.save(SRC_DIR / "GaugeFace_BaseColor.png", format="PNG", optimize=True)
    print(f"Enhanced GaugeFace_BaseColor.png ({orig_size[0]}x{orig_size[1]})")


if __name__ == "__main__":
    enhance_world_cartography()
    enhance_gauge_face()
