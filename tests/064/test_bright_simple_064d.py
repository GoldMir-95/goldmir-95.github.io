#!/usr/bin/env python3
"""064-D 밝은 심플 UI 후속 회귀 테스트 (오프라인, 소스 파일만 검사).

- 허브 5곳 라이트 --gold가 가장 어두운 밝은 면 위에서도 AA(4.5:1) 이상.
- 금색 배지·버튼은 밝은 테마에서 흰 글자(금색 위 대비 AA 이상).
- 허브 인라인의 흰 반투명 면·게이지 트랙마다 공통 크롬 밝은 오버라이드.
- 메이플 이니셜 타일·포켓몬 아트 칸·커버 대체 타일 밝은 오버라이드.
- 064-D 레이어에 글자 하한(11.5px) 미만 font-size가 없다.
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


chrome = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
style = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
image = (ROOT / "site/static/css/nexa-image-system.css").read_text(encoding="utf-8")

# 라이트 --gold: 허브별 가장 어두운 밝은 면(bg-2·panel-3·surface-3) 기준 AA
GOLD_WORST = {
    "arc-raiders": "#ececea",
    "lol": "#eee9df",
    "maplestory": "#f3ebe0",
    "starrail": "#efeadd",
    "tft": "#efeaf9",
}
for hub, worst in GOLD_WORST.items():
    m = re.search(
        rf'html\[data-theme="light"\]\[data-nxs-game="{hub}"\] '
        rf"{{ --gold: (#[0-9a-f]{{6}}); }}", chrome)
    check(f"{hub} gold override exists", bool(m))
    if m:
        gold = m.group(1)
        check(f"{hub} gold AA on worst surface ({contrast(gold, worst):.2f})",
              contrast(gold, worst) >= 4.5)
        # 금색 배지 흰 글자도 AA여야 한다
        check(f"{hub} white on gold AA ({contrast('#ffffff', gold):.2f})",
              contrast("#ffffff", gold) >= 4.5)

# 금색 배지·버튼 흰 글자 전환
for sel in [".tier.splus", ".grade.prism", ".btn-gold", ".slot-rank.is-best",
            ".tier.t-splus", ".badge--extreme", ".rar.l", ".tt.s",
            ".btn-accent", '.tab[aria-selected="true"]', ".spell b",
            ".cp-item-ct", ".dk-ct", ".boss-row.is-on .bx",
            '.chk[aria-pressed="true"] .mk']:
    check(f"chrome gold badge {sel}",
          f'html[data-theme="light"] {sel}' in chrome)

# 흰 반투명 면·트랙 밝은 오버라이드 (허브 인라인 잔존분)
for sel in [".rar.c", ".tt.c", ".gtag", ".fresh", ".cal-chip", ".dday",
            ".fd-g", ".gi-note code", ".gi-mini", ".mod.zero", ".my-undo",
            ".my-prio", ".gcard-tag", ".pill", ".sr-mini", ".wu-mini",
            ".games a:hover", ".tab:hover", ".my-item:hover", ".rrow:hover",
            ".gi-table tbody tr:hover", "table.tr tbody tr:hover",
            ".search-clear", ".nx-meter-bar", ".stat-bar", ".gi-meter-bar",
            ".sr-meter-bar", ".wu-meter-bar", ".progress",
            ".squad-attr-bar", ".thumb-mono", ".arena li", ".calc-sel .art",
            ".detail .art", ".gi-mono", ".sr-mono", ".wu-mono"]:
    check(f"chrome light {sel}", f'html[data-theme="light"] {sel}' in chrome)

# 허브 밖 페이지 잔존 면
for sel in [".site-nav a.nav-link:hover", ".release-row:hover", ".lang-switch",
            ".badge", ".search-trigger", ".nx-lang-badge", ".btn:hover",
            ".hero::after", ".game-card--soon"]:
    check(f"style light {sel}", f'html[data-theme="light"] {sel}' in style)

# 커버 대체 타일
for sel in [".cover-fallback", ".cover-fallback::before",
            ".cover-fallback-mark", ".cover-fallback-name"]:
    check(f"image light {sel}", f'html[data-theme="light"] {sel}' in image)

# 064-D 레이어 글자 하한
for name, css in [("chrome", chrome), ("style", style), ("image", image)]:
    layer = css.split("064-D", 1)[1] if "064-D" in css else ""
    sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{name} 064-D font floor", all(s >= 11.5 for s in sizes))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
