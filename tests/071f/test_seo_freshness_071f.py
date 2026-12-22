#!/usr/bin/env python3
"""071-F SEO/신선도/자동화 UI·UX 회귀 테스트 (dist/ 기준, 빌드 후 실행).

- 전 HTML: og/twitter image alt == og:title (전부 "NEXA"였던 것 해소)
- 전 HTML: meta description 160자 이하 (163~192자 10쪽 해소)
- 가이드 75쪽: article:section/tag + 화면 <time datetime> == article:*_time
- OG 이미지: 선언 크기 == 실제 이미지(PNG/JPEG) 크기, 파일 실재 (073-F 카드 JPEG)
- auto_refresh: 보고서 한눈에 보기 요약·종류별 묶음·JSON summary,
  fingerprint 재료(message/key)는 무변화
"""
from __future__ import annotations
import html as html_lib
import importlib.util
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


htmls = [p for p in DIST.rglob("*.html") if not p.name.startswith("google")]
check("html exists", len(htmls) >= 130)

bad_alt, bad_desc, bad_og = [], [], []
for p in htmls:
    raw = p.read_text(encoding="utf-8")
    rel = str(p.relative_to(DIST))
    og_title = re.search(r'<meta property="og:title" content="([^"]*)"', raw)
    expect = html_lib.unescape(og_title.group(1)).strip() if og_title else ""
    for label, pat in (("og", r'<meta property="og:image:alt" content="([^"]*)"'),
                       ("tw", r'<meta name="twitter:image:alt" content="([^"]*)"')):
        m = re.search(pat, raw)
        if not m or html_lib.unescape(m.group(1)).strip() != expect:
            bad_alt.append((rel, label))
    desc = re.search(r'<meta name="description" content="([^"]+)"', raw)
    if desc and len(html_lib.unescape(desc.group(1))) > 160:
        bad_desc.append((rel, len(html_lib.unescape(desc.group(1)))))
    og = re.search(r'<meta property="og:image" content="https://[^/]+(/[^"]+)"', raw)
    if og:
        img = DIST / og.group(1).lstrip("/")
        data = img.read_bytes() if img.exists() else b""
        dims = None
        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
            dims = struct.unpack(">II", data[16:24])
        elif data[:2] == b"\xff\xd8":  # 073-F 타이틀 카드 JPEG SOF0/SOF2
            pos = 2
            while pos + 9 < len(data) and data[pos] == 0xFF:
                if data[pos + 1] in (0xC0, 0xC2):
                    height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
                    dims = (width, height)
                    break
                pos += 2 + struct.unpack(">H", data[pos + 2:pos + 4])[0]
        w = re.search(r'<meta property="og:image:width" content="(\d+)"', raw)
        h = re.search(r'<meta property="og:image:height" content="(\d+)"', raw)
        if not dims or (w and int(w.group(1)) != dims[0]) or (h and int(h.group(1)) != dims[1]):
            bad_og.append(rel)
check("image alt == og:title (all html)", not bad_alt)
if bad_alt:
    print("  bad:", bad_alt[:5])
check("description <= 160 (all html)", not bad_desc)
if bad_desc:
    print("  bad:", bad_desc[:5])
check("og:image file + declared size == image", not bad_og)
if bad_og:
    print("  bad:", bad_og[:5])
# alt 가 페이지마다 실제로 달라졌는지 (전부 같은 값이면 실패)
alts = {re.search(r'<meta property="og:image:alt" content="([^"]*)"',
                  p.read_text(encoding="utf-8")).group(1) for p in htmls}
check("image alt varies per page (>100 distinct)", len(alts) > 100)

guides = sorted(DIST.glob("*/guides/*/index.html"))
check("guides 75", len(guides) == 75)
bad_guide = []
for p in guides:
    raw = p.read_text(encoding="utf-8")
    if 'property="article:section"' not in raw:
        bad_guide.append((str(p.relative_to(DIST)), "section"))
    if 'property="article:tag"' not in raw:
        bad_guide.append((str(p.relative_to(DIST)), "tag"))
    for meta in ("article:published_time", "article:modified_time"):
        m = re.search(rf'<meta property="{meta}" content="([^"]+)"', raw)
        if not m or f'<time class="mono" datetime="{m.group(1)[:10]}">' not in raw:
            bad_guide.append((str(p.relative_to(DIST)), meta))
check("guide section/tag + visible <time> == article time", not bad_guide)
if bad_guide:
    print("  bad:", bad_guide[:5])

# auto_refresh 요약 (표시만, fingerprint 재료 무변화)
spec = importlib.util.spec_from_file_location(
    "auto_refresh", ROOT / "scripts" / "auto_refresh.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
warns = [
    {"level": "urgent", "category": "expiry", "key": "expiry:a:X:2026-12-22",
     "message": "X 만료 임박"},
    {"level": "warn", "category": "verified", "key": "verified:2026-12-18",
     "message": "점검일 경과"},
    {"level": "warn", "category": "expiry", "key": "expiry:b:Y:2026-12-25",
     "message": "Y 만료 임박"},
]
counts = mod.summary_counts([{"code": "Z"}], warns, [])
check("summary counts", counts == {
    "moved": 1, "actionable": 0, "warnings": 3, "urgent": 1,
    "by_category": {"expiry": 2, "verified": 1}})
lines = "\n".join(mod.summary_lines([{"code": "Z"}], warns, []))
check("summary lines status/counts",
      "확인 필요" in lines and "긴급 1건" in lines
      and "쿠폰 만료 임박 2건" in lines)
check("summary lines clean state",
      "이상 없음" in "\n".join(mod.summary_lines([], [], [])))
check("fingerprint unchanged by summary",
      mod.fingerprint(warns) == mod.fingerprint(list(reversed(warns))))
check("category labels cover known categories",
      {"expiry", "guide-expired", "hub-meta-expired", "verified",
       "calendar", "label", "patch"} <= set(mod.CATEGORY_LABELS))

# 원본 미수정: 공통 메타는 빌드 주입만 (extra 원본에 071-F 없음)
for slug in ("calendar", "feed", "my", "lol", "codes"):
    src = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
    check(f"extra/{slug} source untouched by 071-F", "071-F" not in src)

print(f"\n{len(fails)} failures" if fails else "\nall pass")
sys.exit(1 if fails else 0)
