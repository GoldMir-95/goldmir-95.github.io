#!/usr/bin/env python3
"""[DEPRECATED · 209-A] 옛 NEXA A안 「프리즘 넥서스」 브랜드 로고 세트 — 헤더 로고·파비콘·앱 아이콘 생성.

    ⚠ 이 스크립트는 옛 NEXA 로고 세트를 다시 씁니다. TIERQ 전환(208-B) 뒤 실행하면
      site/static/img/brand/** · apple-touch-icon.png · PWA 아이콘 번들이 NEXA 자산으로 롤백됩니다.
      → TIERQ 자산 재생성은 `python3 tests/208b/make_tierq_logo.py` 를 쓰세요.
      → 옛 NEXA 자산을 정말 다시 만들어야 할 때만 `--allow-legacy-nexa` 를 붙여 실행합니다.

    python3 scripts/make_brand_assets.py \
        --dark  path/to/nexa-logo-a-dark-horizontal.png \
        --light path/to/nexa-logo-a-light-horizontal.png \
        --icon  path/to/nexa-logo-a-icon.png

원본(1344×756 가로형 2종, 1024×1024 정사각 아이콘)에서 여백을 타이트하게 잘라
투명 배경으로 바꾸고, 사이트가 쓰는 크기로 리사이즈해 저장합니다.

출력
  site/static/img/brand/nexa-logo-dark.png · .webp    다크 배경용 가로 로고(투명)
  site/static/img/brand/nexa-logo-light.png · .webp   라이트 배경용 가로 로고(투명)
  site/static/img/brand/nexa-mark.png · .webp         프리즘 N 심볼(투명)
  site/static/img/brand/favicon-32.png · favicon-64.png
  site/static/img/apple-touch-icon.png                180×180 (iOS 홈 화면)
  scripts/share_assets_data.py 의 PWA 아이콘 3종 번들(192·512·maskable 512) 갱신

빌드에는 필요 없습니다. 로고 원본이 바뀔 때만 다시 실행하세요.
"""
from __future__ import annotations

import argparse
import base64
import io
import re
from pathlib import Path

from legacy_nexa_guard import legacy_nexa_guard

try:
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    raise SystemExit("Pillow가 필요합니다:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "site" / "static" / "img"
BRAND = IMG / "brand"
BUNDLE = ROOT / "scripts" / "share_assets_data.py"

# 가로 로고 2종의 공통 규격 — 두 이미지가 같은 가로세로 비율이라 테마 전환 시 자리가 흔들리지 않습니다.
LOGO_H = 96                  # 표시 높이 28px 의 3x(레티나·고배율) — 요구 범위 64~96px
LOGO_ASPECT = 3.05           # 타이트 크롭 결과(약 890×292)의 공통 비율
# 파비콘 — 아이콘 원본의 심볼 영역(약 616×620)을 기준으로 여유 있게 자른 정사각형.
FAVICON_CROP = 704
FAVICON_RADIUS = 0.22        # 모서리 둥글기(가로 대비)
MARK_SIZE = 256
ICON_BG = (14, 17, 23)       # maskable 바탕 — 아이콘 원본 배경색 계열


def _np(img):
    import numpy as np
    return np.asarray(img.convert("RGB")).astype("float32")


def tight_bbox(img: Image.Image, bg: tuple[int, int, int], thresh: int = 16) -> tuple[int, int, int, int]:
    """배경과 다른 픽셀의 바깥 사각형(여백·글로우 경계 포함)."""
    import numpy as np
    a = _np(img)
    diff = np.abs(a - np.array(bg, dtype="float32")).max(axis=2)
    ys, xs = np.where(diff > thresh)
    if len(xs) == 0:
        return (0, 0, img.width, img.height)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def bg_color(img: Image.Image) -> tuple[int, int, int]:
    """네 모서리 패치의 중앙값 = 배경색."""
    import numpy as np
    a = _np(img)
    w, h = img.size
    n = 24
    patches = [a[:n, :n], a[:n, -n:], a[-n:, :n], a[-n:, -n:]]
    med = np.median(np.concatenate([p.reshape(-1, 3) for p in patches]), axis=0)
    return tuple(int(round(v)) for v in med)


def lift_to_rgba(img: Image.Image, bg: tuple[int, int, int]) -> Image.Image:
    """어두운 배경 위 밝은 로고 → 투명 배경 RGBA (밝기 = 알파, 색 복원)."""
    import numpy as np
    a = _np(img)
    b = np.array(bg, dtype="float32")
    denom = 255.0 - b
    alpha = np.clip(np.max((a - b) / denom, axis=2), 0.0, 1.0)
    alpha[alpha < 0.03] = 0.0
    safe = np.where(alpha > 0, alpha, 1.0)[..., None]
    rgb = np.clip(b + (a - b) / safe, 0.0, 255.0)
    out = np.dstack([rgb, alpha * 255.0]).astype("uint8")
    return Image.fromarray(out, "RGBA")


def ink_to_rgba(img: Image.Image, bg: tuple[int, int, int]) -> Image.Image:
    """흰 배경 위 어두운 로고 → 투명 배경 RGBA (잉크 농도 = 알파, 색 복원)."""
    import numpy as np
    a = _np(img)
    b = np.array(bg, dtype="float32")
    alpha = np.clip(np.max((b - a) / np.maximum(b, 1.0), axis=2), 0.0, 1.0)
    alpha[alpha < 0.03] = 0.0
    safe = np.where(alpha > 0, alpha, 1.0)[..., None]
    rgb = np.clip(b + (a - b) / safe, 0.0, 255.0)
    out = np.dstack([rgb, alpha * 255.0]).astype("uint8")
    return Image.fromarray(out, "RGBA")


def make_horizontal(src: Path, out_png: Path, out_webp: Path, *, light: bool) -> None:
    img = Image.open(src).convert("RGB")
    bg = bg_color(img)
    x0, y0, x1, y1 = tight_bbox(img, bg)
    pad = 6
    x0, y0 = max(0, x0 - pad), max(0, y0 - pad)
    x1, y1 = min(img.width, x1 + pad), min(img.height, y1 + pad)
    # 공통 비율(LOGO_ASPECT)에 맞춰 가운데 정렬로 여백을 채웁니다.
    cw, ch = x1 - x0, y1 - y0
    target_w = max(cw, int(round(ch * LOGO_ASPECT)))
    target_h = max(ch, int(round(target_w / LOGO_ASPECT)))
    canvas = Image.new("RGB", (target_w, target_h), bg)
    canvas.paste(img.crop((x0, y0, x1, y1)), ((target_w - cw) // 2, (target_h - ch) // 2))
    out_w = int(round(LOGO_H * LOGO_ASPECT))
    resized = canvas.resize((out_w, LOGO_H), Image.LANCZOS)
    rgba = ink_to_rgba(resized, bg) if light else lift_to_rgba(resized, bg)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    rgba.save(out_png, "PNG", optimize=True)
    rgba.save(out_webp, "WEBP", quality=92, method=6)


def rounded_mask(size: int, radius_ratio: float) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    r = int(round(size * radius_ratio))
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=r, fill=255)
    return mask


def make_icons(icon_src: Path) -> list[Path]:
    written: list[Path] = []
    icon = Image.open(icon_src).convert("RGB")
    bg = bg_color(icon)
    cx, cy = icon.width // 2, icon.height // 2
    # --- 정사각형 풀블리드(설치 아이콘·애플 터치) ---
    for size, name in ((192, "icon-192.png"), (512, "icon-512.png")):
        written.append(_bundle_icon(icon.resize((size, size), Image.LANCZOS), name))
    apple = IMG / "apple-touch-icon.png"
    icon.resize((180, 180), Image.LANCZOS).save(apple, "PNG", optimize=True)
    written.append(apple)

    # --- maskable 512: 중앙 80% 안전 영역 안에 심볼이 들어오도록 여유 있게 ---
    half = FAVICON_CROP // 2
    sq = icon.crop((cx - half, cy - half, cx + half, cy + half))
    mark_rgba = lift_to_rgba(sq.resize((512, 512), Image.LANCZOS), bg)
    maskable = Image.new("RGB", (512, 512), ICON_BG)
    scaled = 512 * 0.86
    mk = mark_rgba.resize((int(scaled), int(scaled)), Image.LANCZOS)
    maskable.paste(mk, ((512 - mk.width) // 2, (512 - mk.height) // 2), mk)
    written.append(_bundle_icon(maskable, "icon-maskable-512.png"))

    # --- 파비콘: 둥근 모서리 + 여백을 줄인 심볼 크롭 ---
    BRAND.mkdir(parents=True, exist_ok=True)
    for size in (32, 64):
        fav = sq.resize((size, size), Image.LANCZOS).convert("RGBA")
        fav.putalpha(rounded_mask(size, FAVICON_RADIUS))
        out = BRAND / f"favicon-{size}.png"
        fav.save(out, "PNG", optimize=True)
        written.append(out)

    # --- nexa-mark: 투명 배경 프리즘 N 심볼 ---
    mark = lift_to_rgba(sq.resize((MARK_SIZE * 2, MARK_SIZE * 2), Image.LANCZOS), bg)
    bbox = mark.getchannel("A").getbbox()
    if bbox:
        mark = mark.crop(bbox)
    side = max(mark.width, mark.height)
    square = Image.new("RGBA", (side + 20, side + 20), (0, 0, 0, 0))
    square.paste(mark, ((square.width - mark.width) // 2, (square.height - mark.height) // 2), mark)
    square = square.resize((MARK_SIZE, MARK_SIZE), Image.LANCZOS)
    for ext in ("png", "webp"):
        out = BRAND / f"nexa-mark.{ext}"
        if ext == "png":
            square.save(out, "PNG", optimize=True)
        else:
            square.save(out, "WEBP", quality=92, method=6)
        written.append(out)
    return written


def _bundle_icon(img: Image.Image, name: str) -> Path:
    """PWA 아이콘을 base64 번들(scripts/share_assets_data.py)에 반영하고 작은 미리보기를 남깁니다.

    그라데이션 원본은 트루컬러 PNG 로는 수백 KB 라, 256색 팔레트(PNG)로 양자화해
    번들·배포 용량을 줄입니다(보고용 미리보기는 reports/brand-preview/).
    """
    buf = io.BytesIO()
    img.convert("RGB").quantize(colors=256, method=Image.MEDIANCUT,
                               dither=Image.FLOYDSTEINBERG).save(buf, "PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    key = f"img/{name}"
    text = BUNDLE.read_text(encoding="utf-8")
    pattern = re.compile(r'("' + re.escape(key) + r'": \(\n)(.*?)(\n    \),)', re.S)
    wrapped = "\n".join('        "' + b64[i:i + 76] + '"' for i in range(0, len(b64), 76))
    if not pattern.search(text):
        raise SystemExit(f"share_assets_data.py 에 {key} 항목이 없습니다")
    text = pattern.sub(lambda m: m.group(1) + wrapped + m.group(3), text, count=1)
    BUNDLE.write_text(text, encoding="utf-8")
    # 빌드가 풀어 쓰는 파일과 같은 내용을 저장소 밖 reports/ 에도 남겨 확인하기 쉽게 합니다.
    prev = ROOT / "reports" / "brand-preview"
    prev.mkdir(parents=True, exist_ok=True)
    out = prev / name
    out.write_bytes(buf.getvalue())
    return out


def main() -> int:
    legacy_nexa_guard("make_brand_assets.py")
    ap = argparse.ArgumentParser(description="[DEPRECATED] 옛 NEXA 브랜드 로고 세트 — TIERQ 는 tests/208b/make_tierq_logo.py")
    ap.add_argument("--allow-legacy-nexa", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--dark", required=True, help="다크 배경 가로 로고 원본 PNG")
    ap.add_argument("--light", required=True, help="라이트 배경 가로 로고 원본 PNG")
    ap.add_argument("--icon", required=True, help="정사각 아이콘 원본 PNG")
    args = ap.parse_args()

    BRAND.mkdir(parents=True, exist_ok=True)
    made: list[Path] = []
    make_horizontal(Path(args.dark), BRAND / "nexa-logo-dark.png", BRAND / "nexa-logo-dark.webp", light=False)
    made += [BRAND / "nexa-logo-dark.png", BRAND / "nexa-logo-dark.webp"]
    make_horizontal(Path(args.light), BRAND / "nexa-logo-light.png", BRAND / "nexa-logo-light.webp", light=True)
    made += [BRAND / "nexa-logo-light.png", BRAND / "nexa-logo-light.webp"]
    made += make_icons(Path(args.icon))
    for path in made:
        size = path.stat().st_size if path.exists() else 0
        print(f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}  {size // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
