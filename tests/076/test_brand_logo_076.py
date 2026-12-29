#!/usr/bin/env python3
"""076 A안 「프리즘 넥서스」 로고 세트 — 헤더·파비콘·앱 아이콘 적용 검증 (dist/ 기준, 빌드 후 실행).

- 헤더(.nx-brand)는 테마별 가로 로고 두 장(nexa-logo-light/dark.png)을 모두 담고, 글자 N 마크·옛 심볼을 쓰지 않음
- 공통 <link rel="icon"> 32/64 PNG 와 apple-touch-icon, manifest.webmanifest 아이콘 크기·실제 PNG 크기 일치
- 헤더 로고는 투명 PNG, 파비콘은 둥근 모서리 PNG, apple-touch 180×180, PWA 아이콘 192/512/maskable
- CSS: data-theme 로 라이트/다크 로고 이미지를 전환, 좁은 폰(≤480px)에서 심볼만 잘라 표시
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def read(rel):
    return (DIST / rel).read_text(encoding="utf-8")


def png_size(path: Path):
    data = path.read_bytes()[:24]
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


def png_color_type(path: Path):
    return path.read_bytes()[25]


# --- 1) 파일 세트 ------------------------------------------------------------
brand = DIST / "assets" / "img" / "brand"
for name in ("nexa-logo-light.png", "nexa-logo-dark.png", "nexa-mark.png",
             "favicon-32.png", "favicon-64.png"):
    check(f"brand/{name} exists", (brand / name).is_file())
for name in ("nexa-logo-light.webp", "nexa-logo-dark.webp", "nexa-mark.webp"):
    check(f"brand/{name} exists", (brand / name).is_file() and (brand / name).stat().st_size > 500)

logo_w, logo_h = png_size(brand / "nexa-logo-light.png")
check("logo light 96px height (레티나 3x)", logo_h == 96 and logo_w > 250)
check("logo light/dark same size", png_size(brand / "nexa-logo-light.png") == png_size(brand / "nexa-logo-dark.png"))
check("logo light/dark transparent RGBA", png_color_type(brand / "nexa-logo-light.png") == 6
      and png_color_type(brand / "nexa-logo-dark.png") == 6)
check("logo files lightweight (<60KB png)", all((brand / n).stat().st_size < 60_000
      for n in ("nexa-logo-light.png", "nexa-logo-dark.png")))
check("nexa-mark transparent RGBA 256", png_size(brand / "nexa-mark.png") == (256, 256)
      and png_color_type(brand / "nexa-mark.png") == 6)
check("favicon 32/64 dims + RGBA", png_size(brand / "favicon-32.png") == (32, 32)
      and png_size(brand / "favicon-64.png") == (64, 64)
      and png_color_type(brand / "favicon-32.png") == 6)
check("apple-touch-icon 180x180", png_size(DIST / "assets/img/apple-touch-icon.png") == (180, 180))
check("PWA icons 192/512/maskable", png_size(DIST / "assets/img/icon-192.png") == (192, 192)
      and png_size(DIST / "assets/img/icon-512.png") == (512, 512)
      and png_size(DIST / "assets/img/icon-maskable-512.png") == (512, 512))

# --- 2) HTML 공통 헤드·헤더 --------------------------------------------------
light = "/assets/img/brand/nexa-logo-light.png"
dark = "/assets/img/brand/nexa-logo-dark.png"
for rel in ("ko/index.html", "en/index.html", "zh-hant/index.html", "ko/about/index.html",
            "lol/index.html", "codes/index.html", "calendar/index.html", "my/index.html",
            "feed/index.html", "silver-palace/index.html"):
    raw = read(rel)
    head = raw.split("</head>", 1)[0]
    check(f"{rel} header light+dark logo", 'class="nx-brand"' in raw and light in raw and dark in raw)
    check(f"{rel} no letter mark / old symbol in header",
          '<span class="nx-brand-mark"' not in raw and "nexa-mark.svg" not in raw)
    icons = re.findall(r'<link rel="icon"[^>]*>', raw)
    check(f"{rel} favicon 32+64 png links",
          any('favicon-32.png' in t and 'sizes="32x32"' in t and 'image/png' in t for t in icons)
          and any('favicon-64.png' in t and 'sizes="64x64"' in t for t in icons))
    check(f"{rel} no svg favicon link in head", 'favicon.svg' not in head)
    check(f"{rel} apple-touch-icon link", 'rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png"' in raw)
    check(f"{rel} brand logo imgs have alt+size",
          re.search(r'class="nx-brand-logo nx-brand-logo--light"[^>]*alt="TIERQ"[^>]*height="28"', raw) is not None)

# 모든 HTML 페이지: class="nx-brand" 가 있으면 로고 두 장이 있어야 한다
missing = []
for path in DIST.rglob("*.html"):
    raw = path.read_text(encoding="utf-8", errors="ignore")
    if 'class="nx-brand"' in raw and not (light in raw and dark in raw):
        missing.append(path.relative_to(DIST).as_posix())
check("all brand pages use A안 logos", not missing)

# 홈 다크 고정 테마(074-E) 유지 확인
for lang in ("ko", "en", "zh-hant"):
    raw = read(f"{lang}/index.html")
    check(f"{lang} home keeps dark fixed 56px header",
          'class="nx-top nh-top"' in raw and 'data-theme-fixed="dark"' in raw
          and ('<link rel="stylesheet" href="/assets/css/nexa-home-dark.css' in raw))

# --- 3) manifest ------------------------------------------------------------
manifest = json.loads(read("manifest.webmanifest"))
icons = {(i.get("sizes"), i.get("purpose")): i for i in manifest.get("icons", [])}
check("manifest 192/512/maskable", all(k in icons for k in (("192x192", "any"), ("512x512", "any"), ("512x512", "maskable"))))
check("manifest favicon 32/64 png", icons.get(("32x32", "any"), {}).get("src") == "/assets/img/brand/favicon-32.png"
      and icons.get(("64x64", "any"), {}).get("src") == "/assets/img/brand/favicon-64.png"
      and icons.get(("32x32", "any"), {}).get("type") == "image/png")
check("manifest no svg icon entry", all(i.get("type") != "image/svg+xml" for i in manifest.get("icons", [])))
check("manifest apple-touch 180", icons.get(("180x180", "any"), {}).get("src") == "/assets/img/apple-touch-icon.png")
for (sizes, _purpose), icon in icons.items():
    w, h = (int(n) for n in sizes.split("x"))
    check(f"manifest {sizes} file matches", png_size(DIST / icon["src"].lstrip("/")) == (w, h))

# JSON-LD 조직 로고는 정사각 apple-touch-icon 유지
check("json-ld logo keeps apple-touch-icon",
      '"logo":{"@type":"ImageObject","url":"https://goldmir-95.github.io/assets/img/apple-touch-icon.png"}' in read("ko/index.html"))

# --- 4) CSS -----------------------------------------------------------------
chrome = read("assets/css/nexa-chrome.css")
home = read("assets/css/nexa-home-dark.css")
for needle in ('.nx-brand-logo { display: none; height: 28px;',
               'html[data-theme="light"] .nx-brand-logo--dark { display: none; }',
               'html[data-theme="light"] .nx-brand-logo--light { display: block; }',
               'html[data-theme="dark"] .nx-brand-logo--dark { display: block; }',
               '.nx-brand-logo + .nx-brand-site { display: none; }',
               '@media (max-width: 480px)',
               'object-position: left center'):
    check(f"chrome css {needle[:48]}", needle in chrome)
check("home css keeps #0B0D12 + 56px header", "#0B0D12" in home and "height: 56px;" in home)
check("home css .nh-top logo 28px", ".nh-top .nx-brand-logo { height: 28px; }" in home)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
