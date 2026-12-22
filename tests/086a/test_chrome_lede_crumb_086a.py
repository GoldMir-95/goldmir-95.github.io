#!/usr/bin/env python3
"""086-A nexa-chrome.css lede·crumb 정렬 — 정적 검증 (빌드 후 실행).

- .nx-lede: 모바일 1줄 강제 말줄임 제거 → 최대 3줄 자연 노출(084-B P0-3/C1)
- .nx-crumb: 12px 하한 · align-items:center 수직 정렬 · 모바일 390px 한 줄 고정/말줄임
- GTA 6(g6-crumb) 자체 규칙(gta6-hub.css) 보존 — 공용 변경이 덮지 않도록 제외
- dist/assets/css/nexa-chrome.css 가 원본과 동일하게 빌드됐는지 확인
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = (ROOT / "site" / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
DIST_CSS = (ROOT / "dist" / "assets" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
GTA_CSS = (ROOT / "site" / "static" / "css" / "gta6-hub.css").read_text(encoding="utf-8")

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


# --- 1. .nx-lede 3줄 완화 ----------------------------------------------------
def rule_block(css: str, selector: str) -> str:
    """selector 로 시작하는 첫 선언 블록 본문."""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return m.group(1) if m else ""


lede_rules = [m.group(0) for m in re.finditer(r"[^{}]*\.nx-lede[^{}]*\{[^}]*\}", SRC)]
lede_clamps = re.findall(r"\.nx-lede\s*\{[^}]*?-webkit-line-clamp:\s*(\d+)", SRC)
check("nx-lede clamp는 3줄 (1줄 강제 없음)", bool(lede_clamps) and set(lede_clamps) == {"3"})
check("nx-lede 1줄 클램프 규칙 없음",
      not re.search(r"\.nx-lede\s*\{[^}]*-webkit-line-clamp:\s*1\s*;", SRC))
check("모바일 640px 블록에서도 nx-lede 3줄 유지",
      re.search(r"@media\s*\(max-width:\s*640px\)\s*\{[\s\S]*?\.nx-lede\s*\{\s*-webkit-line-clamp:\s*3;\s*\}", SRC) is not None)
check("nx-lede 는 -webkit-box + 세로 방향 유지",
      "-webkit-box-orient: vertical" in SRC and "display: -webkit-box" in SRC)

# --- 2. .nx-crumb 12px 하한·수직 정렬 -----------------------------------------
crumb = rule_block(SRC, ".nx-crumb")
check("nx-crumb align-items: center", "align-items: center" in crumb)
fs = re.search(r"font-size:\s*([\d.]+)px", crumb)
check("nx-crumb font-size 12px 하한", bool(fs) and float(fs.group(1)) >= 12.0)
check("nx-crumb a 터치 높이 유지 (045-B 44px 규칙 보존)",
      ".nx-crumb a, .nx-mega-foot a { min-height: 44px; }" in SRC)
check("nx-crumb a inline-flex 중앙 정렬 유지",
      ".nx-crumb a, .nx-mega-foot a { display: inline-flex; align-items: center;" in SRC)
check("nx-crumb 구분자(aria-hidden) flex: none",
      '.nx-crumb span[aria-hidden="true"] { flex: none; }' in SRC)

# --- 3. 모바일 390px 한 줄 고정·말줄임 ----------------------------------------
m640 = re.search(r"@media\s*\(max-width:\s*640px\)\s*\{(.*?)\n\}", SRC, re.S)
block = m640.group(1) if m640 else ""
check("모바일 nx-crumb:not(.g6-crumb) nowrap", ".nx-crumb:not(.g6-crumb) { flex-wrap: nowrap;" in SRC)
check("모바일 현재 페이지 말줄임 (overflow hidden + ellipsis + nowrap)",
      ".nx-crumb:not(.g6-crumb) > span[aria-current]" in SRC
      and "text-overflow: ellipsis; white-space: nowrap;" in SRC)
check("g6-crumb 는 모바일 공용 규칙에서 제외", ".nx-crumb:not(.g6-crumb)" in SRC and ".nx-crumb .g6" not in SRC)
check("모바일 900px nx-strip-inner minmax(0,1fr) — 긴 빵부스러기가 컬럼을 넓히지 않음",
      "@media (max-width: 900px) {\n  /* 086-A" in SRC and ".nx-strip-inner { grid-template-columns: minmax(0, 1fr); gap: 14px; }" in SRC)

# --- 4. GTA 6 자체 규칙 보존 ---------------------------------------------------
check("gta6-hub.css .g6-crumb 자체 nowrap·center 규칙 유지",
      "flex-wrap: nowrap;" in GTA_CSS and "align-items: center;" in GTA_CSS
      and 'body[data-game="gta-6"][data-page="home"] .g6-crumb a {' in GTA_CSS
      and "min-height: 0;" in GTA_CSS)

# --- 5. dist 반영 -------------------------------------------------------------
check("dist/assets/css/nexa-chrome.css == 원본", DIST_CSS == SRC)
check("dist 에 086-A 규칙 반영",
      "086-A 빵부스러기" in DIST_CSS and ".nx-crumb:not(.g6-crumb)" in DIST_CSS)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
