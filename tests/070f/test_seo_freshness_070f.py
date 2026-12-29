#!/usr/bin/env python3
"""070-F SEO/신선도 공통 보완 회귀 테스트 (dist/ 기준, 빌드 후 실행).

- 가이드 75쪽: og:type=article + article:published/modified_time == JSON-LD 날짜
- 전 HTML(소유확인 제외): manifest·RSS·og:image:alt·twitter:card·theme-color
- manifest.webmanifest: 유효 JSON, start_url·아이콘 실재, 밝은 테마
- 허브 sitemap lastmod == hub JSON-LD dateModified (게임 메타 포함 재료)
- 피클 영역(site/extra/calendar·feed·my 원본) 미수정: 공통 메타는 빌드 주입만
"""
from __future__ import annotations
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

htmls = [p for p in DIST.rglob("*.html") if not p.name.startswith("google")]
check("html exists", len(htmls) >= 130)
for marker in ('rel="manifest"', "application/rss+xml", 'property="og:image:alt"',
               'name="twitter:card"', 'name="theme-color"'):
    missing = [str(p.relative_to(DIST)) for p in htmls if marker not in p.read_text(encoding="utf-8")]
    check(f"all html {marker}", not missing)
    if missing: print("  missing:", missing[:5])

guides = sorted(DIST.glob("*/guides/*/index.html"))
# 070-F 당시 75쪽(25×3) → 가이드 데이터가 늘어난 만큼 기대값을 고정 숫자 대신 원본에서 계산한다.
_cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
_guide_sources = sorted((ROOT / "data" / "guides").glob("*.json"))
_expected_guides = len(_guide_sources) * len(_cfg.get("languages", []))
check(f"guides {_expected_guides} ({len(_guide_sources)}×{len(_cfg.get('languages', []))}언어)", len(guides) == _expected_guides)
bad = []
for p in guides:
    raw = p.read_text(encoding="utf-8")
    if 'property="og:type" content="article"' not in raw: bad.append((p.name, "og:type")); continue
    for meta, key in (("article:published_time", "datePublished"),
                      ("article:modified_time", "dateModified")):
        m = re.search(rf'<meta property="{meta}" content="([^"]+)"', raw)
        j = re.search(rf'"{key}":\s*"([^"]+)"', raw)
        if not m or not j or m.group(1)[:10] != j.group(1)[:10]:
            bad.append((str(p.relative_to(DIST)), meta))
check("guide article meta == JSON-LD", not bad)
if bad: print("  bad:", bad[:5])

man = json.loads((DIST / "manifest.webmanifest").read_text(encoding="utf-8"))
check("manifest name/short", bool(man.get("name")) and man.get("short_name") == "TIERQ")
# 088-A 디자인 토큰: 070-F 의 밝은 기본(#f7f8fa) → 다크 토큰(#0b0d12)으로 바뀌었다.
check("manifest theme token #0b0d12 (088-A)", man.get("theme_color") == "#0b0d12" == man.get("background_color"))
check("manifest start_url file", (DIST / man["start_url"].lstrip("/") / "index.html").exists())
check("manifest icons exist", bool(man.get("icons")) and all(
    (DIST / i["src"].lstrip("/")).exists() and i.get("sizes") and i.get("type")
    for i in man["icons"]))
# 073-F: maskable 은 안전 영역(중앙 62%)을 지킨 전용 아이콘으로 검증해 선언함.
check("manifest maskable verified icon", any(
    i.get("purpose") == "maskable" and i.get("sizes") == "512x512"
    for i in man["icons"]))

# 허브 lastmod == dateModified (3개 언어)
sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
for lang in ("ko", "en", "zh-hant"):
    raw = (DIST / lang / "index.html").read_text(encoding="utf-8")
    dm = re.search(r'"dateModified":\s*"([^"]+)"', raw)
    loc = re.search(rf"<loc>https://[^<]+/{lang}/</loc>\s*<lastmod>([^<]+)</lastmod>", sitemap)
    check(f"hub {lang} lastmod==dateModified", bool(dm and loc) and dm.group(1)[:10] == loc.group(1)[:10])

# 피클 원본 미수정 마커: 공통 메타 주입은 build.py 에만 있고 extra 원본엔 없음
build = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
check("070-F markers in build", build.count("070-F") >= 4)
for slug in ("calendar", "feed", "my"):
    src = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
    check(f"extra/{slug} source untouched by 070-F", "070-F" not in src)
    out = (DIST / slug / "index.html").read_text(encoding="utf-8")
    check(f"dist/{slug} got common meta", 'rel="manifest"' in out and 'property="og:image:alt"' in out)

print(f"\n{len(fails)} failures" if fails else "\nall pass")
sys.exit(1 if fails else 0)
