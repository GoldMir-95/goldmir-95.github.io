#!/usr/bin/env python3
"""Regenerate the TIERQ brand assets (208-B) with PIL.

Design (measured from the shipped assets):
  * Rounded tile, radius = 24% of tile size, diagonal gradient
    cyan #22D3EE (top-left) -> blue #3B82F6 (centre) -> violet #8B5CF6
    (bottom-right), with a white angular "T" polygon on top.
  * Wordmark "TIERQ" in a heavy condensed Noto Sans; TIER is white on
    dark / #0B1220 on light, Q is #38BDF8 on dark / #2563EB on light.
  * Everything is drawn at 4x supersample and downscaled with LANCZOS.

Outputs (paths relative to the repository root):
  site/static/img/brand/nexa-logo-dark.png   293x96  (+ .webp)
  site/static/img/brand/nexa-logo-light.png  293x96  (+ .webp)
  site/static/img/brand/nexa-mark.png        256x256 (+ .webp)
  site/static/img/brand/favicon-64.png       64x64   (tile full-bleed)
  site/static/img/brand/favicon-32.png       32x32   (tile full-bleed)
  site/static/img/apple-touch-icon.png       180x180 (tile full-bleed, opaque)
  site/static/img/icon-192.png / icon-512.png / icon-maskable-512.png
      (PWA icons; build.py unpacks scripts/share_assets_data.py over
       dist, so the bundle owner must re-bundle these after running)
  site/static/img/og-default.png             1200x630 (dark, tile+wordmark)
  site/static/img/favicon.svg / nexa-mark.svg (same tile+T, text SVG)

Usage:  python3 tests/208b/make_tierq_logo.py
Requires: Pillow, and a Noto Sans Black/Bold font (see find_font()).
"""

from __future__ import annotations

import glob
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SS = 4  # supersample factor

REPO_ROOT = Path(__file__).resolve().parents[2]
BRAND_DIR = REPO_ROOT / "site" / "static" / "img" / "brand"
IMG_DIR = REPO_ROOT / "site" / "static" / "img"

# --- palette -------------------------------------------------------------
GRADIENT_STOPS = [(0.0, (0x22, 0xD3, 0xEE)),   # cyan, top-left
                  (0.5, (0x3B, 0x82, 0xF6)),   # blue, centre
                  (1.0, (0x8B, 0x5C, 0xF6))]   # violet, bottom-right
WHITE = (255, 255, 255, 255)
WORDMARK = {
    "dark": ((255, 255, 255, 255), (0x38, 0xBD, 0xF8, 255)),   # TIER, Q
    "light": ((0x0B, 0x12, 0x20, 255), (0x25, 0x63, 0xEB, 255)),
}

# Angular "T" polygon as fractions of the tile box (x, y), measured from
# nexa-mark.png: flat top bar with a slanted right edge, stem whose
# bottom edge slants up to the right.
T_POLYGON = [(0.222, 0.262), (0.778, 0.262), (0.702, 0.415),
             (0.581, 0.415), (0.581, 0.685), (0.419, 0.758),
             (0.419, 0.415), (0.222, 0.415)]
TILE_RADIUS_RATIO = 0.24


def find_font(size: int) -> ImageFont.FreeTypeFont:
    """Find a heavy Noto Sans (Black preferred, then Bold).

    The shipped wordmark is condensed, so condensed Black faces are
    tried first; any Noto Sans Black/Bold still works because the
    wordmark layer is auto-fitted to its target ink box afterwards.
    """
    names = [
        "NotoSansDisplay-CondensedBlack.ttf",
        "NotoSans-CondensedBlack.ttf",
        "NotoSans-ExtraCondensedBlack.ttf",
        "NotoSansDisplay-ExtraCondensedBlack.ttf",
        "NotoSans-Black.ttf",
        "NotoSansDisplay-Black.ttf",
        "NotoSans-ExtraCondensedBold.ttf",
        "NotoSans-CondensedBold.ttf",
        "NotoSans-Bold.ttf",
        "NotoSansDisplay-Bold.ttf",
        "DejaVuSans-Bold.ttf",  # last-resort fallback, not Noto
    ]
    search_dirs = ["/usr/share/fonts", "/usr/local/share/fonts",
                   os.path.expanduser("~/.fonts"),
                   os.path.expanduser("~/Library/Fonts"),
                   "/Library/Fonts", "C:/Windows/Fonts"]
    for name in names:
        for base in search_dirs:
            hits = glob.glob(os.path.join(base, "**", name), recursive=True)
            if hits:
                return ImageFont.truetype(sorted(hits)[0], size)
    raise SystemExit("No Noto Sans Black/Bold font found; install fonts-noto.")


def _gradient_color(t: float) -> tuple[int, int, int]:
    for (t0, c0), (t1, c1) in zip(GRADIENT_STOPS, GRADIENT_STOPS[1:]):
        if t <= t1:
            f = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return tuple(round(a + (b - a) * f) for a, b in zip(c0, c1))
    return GRADIENT_STOPS[-1][1]


def draw_tile(canvas: Image.Image, box: tuple[float, float, float]) -> None:
    """Draw the gradient tile + white T. box = (x, y, size) in final px."""
    x, y, size = (round(v * SS) for v in box)
    # Diagonal gradient: build it small, then upscale (it is smooth).
    small = 128
    grad = Image.new("RGB", (small, small))
    grad.putdata([_gradient_color((px + py) / (2 * (small - 1)))
                  for py in range(small) for px in range(small)])
    grad = grad.resize((size, size), Image.BILINEAR).convert("RGBA")

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=size * TILE_RADIUS_RATIO, fill=255)
    canvas.paste(grad, (x, y), mask)

    points = [(x + fx * size, y + fy * size) for fx, fy in T_POLYGON]
    ImageDraw.Draw(canvas).polygon(points, fill=WHITE)


def draw_wordmark(canvas: Image.Image, variant: str) -> None:
    """Draw TIERQ so its ink box lands at (102, 22) sized 176x63 final px."""
    tier_color, q_color = WORDMARK[variant]
    font = find_font(70 * SS)          # cap height ~= 50 final px
    tracking = 1.75 * SS               # extra letter-spacing, final px x SS

    layer = Image.new("RGBA", (320 * SS, 110 * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cap = draw.textbbox((0, 0), "T", font=font)  # cap-height span
    cursor = 0.0
    for letter in "TIERQ":
        color = q_color if letter == "Q" else tier_color
        advance = draw.textlength(letter, font=font)
        if letter == "I":
            # The shipped I is a plain bar; Noto Sans Black's I has
            # slab serifs, so draw the bar directly (12 final px wide).
            bar = 12 * SS
            x = cursor + (advance - bar) / 2
            draw.rectangle([x, cap[1], x + bar - 1, cap[3] - 1], fill=color)
        else:
            draw.text((cursor, 0), letter, font=font, fill=color)
        cursor += advance + tracking

    ink = layer.crop(layer.getchannel("A").getbbox())
    ink = ink.resize((176 * SS, 63 * SS), Image.LANCZOS)
    canvas.alpha_composite(ink, (102 * SS, 22 * SS))


def render(size: tuple[int, int], tile_box, variant: str | None) -> Image.Image:
    canvas = Image.new("RGBA", (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    draw_tile(canvas, tile_box)
    if variant is not None:
        draw_wordmark(canvas, variant)
    return canvas.resize(size, Image.LANCZOS)



def _wordmark_layer(variant: str, ink_w: int, ink_h: int) -> Image.Image:
    """TIERQ ink cropped and fitted to ink_w x ink_h (final px, at SS)."""
    tier_color, q_color = WORDMARK[variant]
    font = find_font(70 * SS)
    tracking = 1.75 * SS
    layer = Image.new("RGBA", (320 * SS, 110 * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cap = draw.textbbox((0, 0), "T", font=font)
    cursor = 0.0
    for letter in "TIERQ":
        color = q_color if letter == "Q" else tier_color
        advance = draw.textlength(letter, font=font)
        if letter == "I":
            bar = 12 * SS
            x = cursor + (advance - bar) / 2
            draw.rectangle([x, cap[1], x + bar - 1, cap[3] - 1], fill=color)
        else:
            draw.text((cursor, 0), letter, font=font, fill=color)
        cursor += advance + tracking
    ink = layer.crop(layer.getchannel("A").getbbox())
    return ink.resize((ink_w * SS, ink_h * SS), Image.LANCZOS)


def _korean_font(size: int):
    for path in ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                 "/usr/share/fonts/truetype/noto/NotoSansKR-Regular.otf",
                 "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return find_font(size)


def render_og() -> Image.Image:
    """1200x630 share card: dark ground, tile + TIERQ, existing taglines."""
    w, h = 1200, 630
    canvas = Image.new("RGBA", (w * SS, h * SS), (8, 9, 15, 255))
    draw = ImageDraw.Draw(canvas, "RGBA")
    for y in range(h * SS):
        t = y / (h * SS)
        draw.line([(0, y), (w * SS, y)],
                  fill=(int(8 + 12 * (1 - t)), int(9 + 4 * (1 - t)),
                        int(15 + 22 * (1 - t)), 255))
    for x in range(0, w, 64):
        draw.line([(x * SS, 0), (x * SS, h * SS)], fill=(255, 255, 255, 9), width=SS)
    for y in range(0, h, 64):
        draw.line([(0, y * SS), (w * SS, y * SS)], fill=(255, 255, 255, 9), width=SS)
    draw_tile(canvas, (72, 120, 168))
    canvas.alpha_composite(_wordmark_layer("dark", 528, 189), (276 * SS, 110 * SS))
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.text((280 * SS, 330 * SS), "게임 정보 허브 · Game info hub",
              font=_korean_font(40 * SS), fill=(200, 207, 224, 255))
    draw.line([(280 * SS, 404 * SS), (700 * SS, 404 * SS)],
              fill=(0x38, 0xBD, 0xF8, 255), width=4 * SS)
    draw.text((74 * SS, 470 * SS), "티어표 · 계산기 · 도감 · 지도",
              font=_korean_font(32 * SS), fill=(176, 185, 206, 255))
    draw.text((74 * SS, 530 * SS),
              "unofficial fan site — game names and trademarks belong to their respective owners",
              font=_korean_font(19 * SS), fill=(111, 120, 145, 255))
    return canvas.resize((w, h), Image.LANCZOS).convert("RGB")


SVG_TEMPLATE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="TIERQ">
  <title>TIERQ</title>
  <defs>
    <linearGradient id="tq-tile" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#22D3EE"/>
      <stop offset="0.5" stop-color="#3B82F6"/>
      <stop offset="1" stop-color="#8B5CF6"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="15.36" fill="url(#tq-tile)"/>
  <polygon points="{points}" fill="#FFFFFF"/>
</svg>
"""


def write_svgs() -> None:
    points = " ".join(f"{fx * 64:.2f},{fy * 64:.2f}" for fx, fy in T_POLYGON)
    for name in ("favicon.svg", "nexa-mark.svg"):
        (IMG_DIR / name).write_text(SVG_TEMPLATE.format(points=points),
                                    encoding="utf-8")
        print(f"{name} 64x64 svg")


def main() -> int:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    jobs = [
        # filename, canvas size, tile (x, y, size), wordmark variant, webp?
        ("nexa-logo-dark", (293, 96), (4, 6, 84), "dark", True),
        ("nexa-logo-light", (293, 96), (4, 6, 84), "light", True),
        ("nexa-mark", (256, 256), (4, 4, 248), None, True),
        ("favicon-64", (64, 64), (0, 0, 64), None, False),
        ("favicon-32", (32, 32), (0, 0, 32), None, False),
    ]
    for name, size, tile_box, variant, with_webp in jobs:
        img = render(size, tile_box, variant)
        img.save(BRAND_DIR / f"{name}.png")
        print(f"{name}.png {size[0]}x{size[1]}")
        if with_webp:
            img.save(BRAND_DIR / f"{name}.webp", lossless=True)
            print(f"{name}.webp {size[0]}x{size[1]}")
    # 209-B delta: home-screen / share / SVG faces of the same tile.
    for name, size, pad in (("apple-touch-icon", 180, 0),
                            ("icon-192", 192, 0), ("icon-512", 512, 0),
                            ("icon-maskable-512", 512, 64)):
        img = render((size, size), (pad, pad, size - 2 * pad), None)
        if name == "apple-touch-icon" or pad:
            bg = Image.new("RGBA", (size, size), (8, 9, 15, 255))
            bg.alpha_composite(img)
            img = bg.convert("RGB") if name == "apple-touch-icon" else bg
        img.save(IMG_DIR / f"{name}.png")
        print(f"{name}.png {size}x{size}")
    render_og().save(IMG_DIR / "og-default.png", optimize=True)
    print("og-default.png 1200x630")
    write_svgs()
    return 0


if __name__ == "__main__":
    sys.exit(main())
