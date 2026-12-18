"""Generate deterministic 1024x1024 seamless PBR texture maps for CaseFiles and SolvedStamp."""
from pathlib import Path
import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent
CASE_TEX = REPO / "SpinTheGlobe/Assets/DetectiveDesk/Art/Props/CaseFiles/Textures"
STAMP_TEX = REPO / "SpinTheGlobe/Assets/DetectiveDesk/Art/Props/SolvedStamp/Textures"


def tileable_noise(h, w, grid, rng):
    """Smooth tileable bilinear value noise at frequency `grid`."""
    base = rng.random((grid, grid), dtype=np.float32)
    y = np.linspace(0, grid, h, endpoint=False, dtype=np.float32)
    x = np.linspace(0, grid, w, endpoint=False, dtype=np.float32)
    yi = np.floor(y).astype(np.int32)
    xi = np.floor(x).astype(np.int32)
    yf = y - yi
    xf = x - xi
    # Smoothstep
    yf = yf * yf * (3.0 - 2.0 * yf)
    xf = xf * xf * (3.0 - 2.0 * xf)
    y1 = (yi + 1) % grid
    x1 = (xi + 1) % grid
    v00 = base[np.ix_(yi, xi)]
    v10 = base[np.ix_(yi, x1)]
    v01 = base[np.ix_(y1, xi)]
    v11 = base[np.ix_(y1, x1)]
    top = v00 * (1.0 - xf[None, :]) + v10 * xf[None, :]
    bot = v01 * (1.0 - xf[None, :]) + v11 * xf[None, :]
    return top * (1.0 - yf[:, None]) + bot * yf[:, None]


def fbm(h, w, octaves, seed):
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for grid in octaves:
        acc += tileable_noise(h, w, grid, rng) * amp
        total += amp
        amp *= 0.5
    return acc / total


def height_to_normal(height, strength=3.0):
    """Convert periodic 2D heightmap [0,1] into RGB tangent-space normal map."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * strength
    nx = -dx
    ny = dy  # OpenGL-style Y-up normal map for Unity
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.uint8)


def generate_case_folder():
    CASE_TEX.mkdir(parents=True, exist_ok=True)
    S = 1024
    rng = np.random.default_rng(1947)

    # Broad age mottling + medium pulp variation + fine fiber grain
    broad = fbm(S, S, [4, 8, 16], seed=101)
    med = fbm(S, S, [24, 48, 96], seed=102)
    fine = fbm(S, S, [128, 256], seed=103)

    # Subtle directional cellulose fibers
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
    fiber_h = tileable_noise(S, S, 64, rng)
    fiber_v = tileable_noise(S, S, 32, rng)
    fiber_streaks = 0.55 * np.roll(fiber_h, 0, axis=1) + 0.45 * np.roll(fiber_v, 0, axis=0)

    # Fine dark/light paper speckles
    speck = rng.random((S, S), dtype=np.float32)
    speck_dark = (speck < 0.008).astype(np.float32) * 0.16
    speck_light = (speck > 0.992).astype(np.float32) * 0.08

    # Subtle horizontal fold crease lines (near top/mid/bottom of folder)
    creases = np.zeros((S, S), dtype=np.float32)
    for cy, width, depth in [(0.16, 0.010, 0.24), (0.52, 0.008, 0.16), (0.84, 0.010, 0.18)]:
        d = np.abs(((yy - cy + 0.5) % 1.0) - 0.5)
        wavy = 0.0022 * (broad - 0.5)
        band = np.exp(-((d + wavy) / width) ** 2)
        creases += band * depth
    # Diagonal corner crease
    diag = np.abs(((xx * 0.7 + yy * 0.7 - 0.25 + 0.5) % 1.0) - 0.5)
    creases += np.exp(-(diag / 0.007) ** 2) * 0.12

    # Gentle edge aging / coffee stain ring
    dist_center = np.sqrt((xx - 0.68) ** 2 + (yy - 0.34) ** 2)
    ring = np.exp(-((dist_center - 0.13) / 0.016) ** 2) * 0.085

    # Combine into aged taupe-manila cardstock albedo (matches moody noir concept art)
    val = 0.86 + (broad - 0.5) * 0.18 + (med - 0.5) * 0.09 + (fine - 0.5) * 0.05
    val -= creases * 0.42
    val -= ring * 0.65
    val -= speck_dark
    val += speck_light
    val = np.clip(val, 0.40, 1.02)

    # Desaturated vintage taupe-manila RGB (less peach/orange under warm banker's lamp)
    base_rgb = np.array([0.66, 0.57, 0.43], dtype=np.float32)
    aged_rgb = np.array([0.48, 0.39, 0.28], dtype=np.float32)
    stain_w = np.clip((0.5 - broad) * 0.75 + ring * 2.2 + creases * 1.4, 0.0, 1.0)[..., None]
    col = base_rgb[None, None, :] * (1.0 - stain_w * 0.48) + aged_rgb[None, None, :] * (stain_w * 0.48)
    col *= val[..., None]
    img_base = Image.fromarray(np.clip(col * 255.0, 0, 255).astype(np.uint8), mode="RGB")
    img_base.save(CASE_TEX / "CaseFolder_BaseColor.png")

    # Heightmap for normal: toned-down grain so crisp fold creases actually read under grazing light
    height = 0.22 * med + 0.18 * fine + 0.15 * fiber_streaks - creases * 3.2
    img_norm = Image.fromarray(height_to_normal(height, strength=4.2), mode="RGB")
    img_norm.save(CASE_TEX / "CaseFolder_Normal.png")
    print(f"Saved CaseFolder maps to {CASE_TEX}")


def generate_solved_brass():
    STAMP_TEX.mkdir(parents=True, exist_ok=True)
    S = 1024
    rng = np.random.default_rng(1951)

    patina = fbm(S, S, [6, 12, 24, 48], seed=201)
    micro = fbm(S, S, [64, 128, 256], seed=202)

    # Directional fine brushed metal streaks along X
    streak_rows = rng.random((S, 16), dtype=np.float32)
    x = np.linspace(0, 16, S, endpoint=False, dtype=np.float32)
    xi = np.floor(x).astype(np.int32)
    xf = x - xi
    xf = xf * xf * (3.0 - 2.0 * xf)
    x1 = (xi + 1) % 16
    brushed = streak_rows[:, xi] * (1.0 - xf[None, :]) + streak_rows[:, x1] * xf[None, :]
    # Subtle row-to-row jitter
    row_jit = tileable_noise(S, S, 128, rng)
    brushed = 0.65 * brushed + 0.35 * row_jit

    # Warm antique brass with darker tarnished patina pockets
    bright_brass = np.array([0.84, 0.66, 0.34], dtype=np.float32)
    tarnish = np.array([0.42, 0.31, 0.16], dtype=np.float32)
    tarnish_mask = np.clip((patina - 0.42) * 1.8, 0.0, 1.0)[..., None]
    col = bright_brass[None, None, :] * (1.0 - tarnish_mask * 0.55) + tarnish[None, None, :] * (tarnish_mask * 0.55)
    col *= (0.92 + (brushed - 0.5) * 0.14)[..., None]
    Image.fromarray(np.clip(col * 255.0, 0, 255).astype(np.uint8), mode="RGB").save(STAMP_TEX / "SolvedBrass_BaseColor.png")

    # Normal map: subtle brushed grooves + micro pitting
    height = 0.55 * brushed + 0.30 * micro + 0.15 * patina
    Image.fromarray(height_to_normal(height, strength=2.2), mode="RGB").save(STAMP_TEX / "SolvedBrass_Normal.png")

    # Metallic (R=high metallic, lower in deep patina) + Smoothness (A=varied 0.52..0.82)
    metallic = np.clip(0.95 - tarnish_mask[..., 0] * 0.25, 0.65, 1.0)
    smoothness = np.clip(0.76 - tarnish_mask[..., 0] * 0.24 + (brushed - 0.5) * 0.10, 0.42, 0.86)
    rgba = np.stack([metallic, metallic, metallic, smoothness], axis=-1)
    Image.fromarray(np.clip(rgba * 255.0, 0, 255).astype(np.uint8), mode="RGBA").save(STAMP_TEX / "SolvedBrass_MetallicSmoothness.png")
    print(f"Saved SolvedBrass maps to {STAMP_TEX}")


if __name__ == "__main__":
    generate_case_folder()
    generate_solved_brass()
