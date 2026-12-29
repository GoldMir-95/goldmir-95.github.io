#!/usr/bin/env python3
"""[DEPRECATED · 209-A] 073-F: 게임별 공유 카드(OG) 생성 — 옛 NEXA 마크·표기로 다시 그립니다.

    ⚠ 이 스크립트는 옛 NEXA 마크(scripts/nexa_mark.py)와 'NEXA' 표기로 공유 카드를 다시 씁니다.
      TIERQ 전환(208-B) 뒤 실행하면 site/static/img/og/<slug>.jpg 가 NEXA 자산으로 롤백됩니다.
      → TIERQ 자산 재생성은 `python3 tests/208b/make_tierq_logo.py` 를 쓰세요.
      → 옛 NEXA 자산을 정말 다시 만들어야 할 때만 `--allow-legacy-nexa` 를 붙여 실행합니다.

    python3 scripts/make_share_assets.py

사이트 빌드에는 필요하지 않습니다. 완성본이 저장소에 들어 있으니,
표지·이름·강조색이 바뀔 때만 다시 실행하세요.

출력
  · site/static/img/og/<slug>.jpg   — 타이틀별 1200×630 공유 카드
    (기존 표지 webp + 흰 이름 바. 전 페이지가 공용 og-default 한 장을
    쓰면 카카오·디스코드·검색 미리보기에서 게임 구분이 안 됩니다.)

076: manifest 설치 아이콘(icon-192·icon-512·icon-maskable-512)은 A안
「프리즘 넥서스」 원본에서 scripts/make_brand_assets.py 가 만듭니다.
이 스크립트로 다시 덮어쓰지 마세요.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Pillow가 필요합니다:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build as builder  # noqa: E402  (EXTRA_APPS 강조색·영문명을 한 곳에서)
import nexa_mark  # noqa: E402
from legacy_nexa_guard import legacy_nexa_guard  # noqa: E402

IMG = ROOT / "site" / "static" / "img"
OG_DIR = IMG / "og"
W, H, BAR = 1200, 630, 118

FONT_BOLD = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgunbd.ttf",
]
FONT_REG = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgun.ttf",
]


def font(candidates: list[str], size: int):
    for path in candidates:
        if Path(path).exists():
            # ttc 인덱스 1 = KR. 한글·영문이 같은 폰트로 찍힙니다.
            return ImageFont.truetype(path, size, index=1 if path.endswith(".ttc") else 0)
    return ImageFont.load_default()


def hex_rgb(value: str) -> tuple[int, int, int]:
    text = str(value or "#ff2e63").lstrip("#")
    if len(text) != 6:
        return (255, 46, 99)
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def titles() -> list[tuple[str, str, str, str]]:
    """(slug, 영문명, 한국어명, 강조색) — 독립 허브 + registry 게임 전부."""
    apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
    rows = []
    for slug, meta in builder.EXTRA_APPS.items():
        name = (apps.get(slug) or {}).get("name") or {}
        rows.append((slug, meta.get("title_en") or name.get("en") or slug,
                     name.get("ko") or "", meta.get("accent") or "#ff2e63"))
    registry = json.loads((ROOT / "data" / "registry.json").read_text(encoding="utf-8"))
    for game in registry.get("games") or []:
        slug = game.get("slug") or ""
        meta_path = ROOT / "data" / "games" / slug / "game_meta.json"
        names = {}
        if meta_path.exists():
            names = json.loads(meta_path.read_text(encoding="utf-8")).get("titles") or {}
        accent = (game.get("theme") or {}).get("accent") or "#ff2e63"
        rows.append((slug, names.get("en") or slug, names.get("ko") or "", accent))
    return rows


def make_card(slug: str, title_en: str, title_ko: str, accent: str) -> Path:
    cover_path = IMG / "games" / f"{slug}.webp"
    cover = Image.open(cover_path).convert("RGB")
    art_h = H - BAR
    scale = max(W / cover.width, art_h / cover.height)
    resized = cover.resize((round(cover.width * scale) + 1,
                            round(cover.height * scale) + 1), Image.LANCZOS)
    x = (resized.width - W) // 2
    y = (resized.height - art_h) // 2
    img = Image.new("RGB", (W, H), (255, 255, 255))
    img.paste(resized.crop((x, y, x + W, y + art_h)), (0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, art_h, W, art_h + 6], fill=hex_rgb(accent))
    # 이름 바 — 밝고 단순하게: 마크 + 영문명(크게) + 한국어명·NEXA(작게).
    nexa_mark.draw_mark(img, (44, art_h + 22, 76))
    draw.text((144, art_h + 20), title_en, font=font(FONT_BOLD, 43),
              fill=(23, 32, 46), anchor="la")
    sub = "NEXA" if not title_ko or title_ko.lower() == title_en.lower() \
        else f"{title_ko} · NEXA"
    draw.text((146, art_h + 76), sub, font=font(FONT_REG, 25),
              fill=(100, 112, 130), anchor="la")
    OG_DIR.mkdir(parents=True, exist_ok=True)
    out = OG_DIR / f"{slug}.jpg"
    img.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    return out


def make_icon(size: int, mark_ratio: float, name: str) -> Path:
    """어두운 판 배경 + 중앙 마크. maskable 은 안전 영역(중앙 80% 원) 안에 둡니다."""
    img = Image.new("RGB", (size, size), (13, 16, 23))
    mark = round(size * mark_ratio)
    offset = (size - mark) // 2
    nexa_mark.draw_mark(img, (offset, offset, mark))
    out = IMG / name
    img.save(out, "PNG", optimize=True)
    return out


def main() -> int:
    legacy_nexa_guard("make_share_assets.py")
    written = []
    for slug, title_en, title_ko, accent in titles():
        written.append(make_card(slug, title_en, title_ko, accent))
    # 076: PWA 아이콘 3종은 scripts/make_brand_assets.py 에서 생성합니다.
    for path in written:
        print(f"{path.relative_to(ROOT)}  {path.stat().st_size // 1024}KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
