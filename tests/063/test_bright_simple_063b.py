#!/usr/bin/env python3
"""063-B 밝은 심플 후속 회귀 테스트 (오프라인, 소스 파일만 검사).

- 허브 밖 페이지(style.css): 검은 입력칸·검은 지도·흰 글자 결과·다크 금색
  글자·검은 즐겨찾기 원마다 밝은 테마 오버라이드가 있다.
- 공통 크롬(nexa-chrome.css): 호버 면·메가메뉴·드로어 밝은 오버라이드.
- STS2 스토어/타이틀판, ARC 아이콘 타일/맵 판 밝은 오버라이드.
- 포켓몬·STS2·명조 라이트 --gold 토큰이 배경 대비 AA(4.5:1) 이상.
- 063-B 레이어에 글자 하한(11.5px) 미만 font-size가 없다.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def lum(hexc):
    h = hexc.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


style = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
chrome = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")

STYLE_LIGHT = [
    ".card", '.field input[type="number"]', ".field select", ".output.primary .v",
    ".chart-track", ".map-stage", ".map-blob", ".map-pin", ".faq-item",
    ".know-item", ".marker-item", ".chip", "table.data th",
    ".quick-search--overlay .quick-search-panel",
    '.quick-result-badge[data-cat="stats"]', ".badge.sample", ".prereg-num",
    ".hub-badge", ".hub-quick-list a:hover .t b", ".personal-link:hover",
    ".pop-card .game-fav::before", ".personal-kind",
    ".game-card-cover-tags .nx-tag",
]
for sel in STYLE_LIGHT:
    check(f"style light {sel}", f'html[data-theme="light"] {sel}' in style)

# 글 줄이기·밀도 (테마 무관 레이어)
for sel in [".section-head p", ".hero-sub", ".guide-card-summary",
            ".char-note", ".footer-disclaimer"]:
    check(f"style clamp {sel}", f"{sel}" in style and "-webkit-line-clamp: 2" in style)

CHROME_LIGHT = [".nx-games a:hover", ".nx-mega-panel", ".nx-seg", ".nx-games {"]
for sel in CHROME_LIGHT:
    check(f"chrome light {sel}", f'html[data-theme="light"] {sel}' in chrome)
check("chrome strip compact", ".nx-strip-inner { padding: 20px 0 16px; }" in chrome)
check("chrome check clamp", ".nx-check span {" in chrome)

HUB_LIGHT = {
    "sts2": [".st-store-link", ".st-titleplate", ".st-titleplate-mark"],
    "arc-raiders": [".weapon-icon", ".part-icon", ".shield-icon",
                    ".weapon-mark", ".map-plate", ".map-plate-note", ".arc-seal"],
}
for hub, selectors in HUB_LIGHT.items():
    s = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
    for sel in selectors:
        check(f"{hub} light {sel}", f'html[data-theme="light"] {sel}' in s)

# 라이트 --gold 토큰 AA (배경 기준)
GOLD_BG = {"pokemon": "#f5f6fc", "sts2": "#f7f4ee", "wuwa": "#f4f6f8"}
for hub, bg in GOLD_BG.items():
    s = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
    light_blocks = re.findall(r'html\[data-theme="light"\]\s*\{([^}]*)\}', s)
    gold = None
    for block in light_blocks:
        m = re.search(r"--gold:\s*(#[0-9a-fA-F]{6})", block)
        if m:
            gold = m.group(1)
    check(f"{hub} light --gold AA on bg",
          gold is not None and contrast(gold, bg) >= 4.5)

# 063-B 레이어 글자 하한: 레이어 구간 안 font-size가 11.5px 미만이면 실패
for name, css in [("style", style), ("chrome", chrome)]:
    layer = css.split("063-B", 1)[-1]
    small = [v for v in re.findall(r"font-size:\s*([\d.]+)px", layer)
             if float(v) < 11.5]
    check(f"{name} 063-B font floor 11.5px", not small)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
