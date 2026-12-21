#!/usr/bin/env python3
"""066-E 메이플/STS2/실버팰리스 UX 회귀 테스트 (오프라인, 소스만 검사).

065-E(빠른 진입·직업/카드 검색·도감 정렬)와 비중복:
- 메이플: 보스 56종 검색 + 선택만 보기 + 개수/빈 상태, 스타포스 구간 프리셋 4개.
- STS2: 카드 코스트 필터(0/1/2/3+/X), 빌더 코어 진행바 + 코어 모두 담기.
- 실버: 보스 12종 검색, 가이드 9편 검색, 활력 빠른 입력 프리셋.
- 인라인 핸들러 전역 노출(IIFE 허브), e66 CSS 글자 하한 11.5px, div 균형.
"""
import json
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


def hub(slug):
    return (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")


for slug in ["maplestory", "sts2", "silver-palace"]:
    s = hub(slug)
    check(f"{slug} 066e markers", s.count('data-066e=') >= 2)
    css = re.search(r"066-E.*?</style>", s, re.S).group(0)
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    check(f"{slug} e66 font floor", sizes and min(sizes) >= 11.5)
    check(f"{slug} div balance",
          len(re.findall(r"<div[\s>]", s)) == len(re.findall(r"</div>", s)))

# 메이플
m = hub("maplestory")
for token in ['data-066e="boss-search"', 'id="boss-search"',
              'oninput="onBossSearch(this.value)"', 'id="boss-picked-toggle"',
              'onclick="toggleBossPickedOnly()"', 'id="boss-count"',
              "window.onBossSearch = onBossSearch",
              "window.toggleBossPickedOnly = toggleBossPickedOnly",
              "window.resetBossFilter = resetBossFilter",
              "window.setSfPreset = setSfPreset",
              'data-066e="sf-presets"', "setSfPreset(15,17)", "setSfPreset(17,22)",
              "setSfPreset(22,25)", "bossPickedOnly"]:
    check(f"maple {token[:36]}", token in m)
check("maple sf presets 4", m.count('class="e66-preset"') == 4)
data = json.loads(re.search(r'id="maple-data"[^>]*>(.*?)</script>', m, re.S).group(1))
bosses = data["bosses"]
check("maple bosses 56", len(bosses) == 56)
hay = lambda b: (b["n"] + b["d"] + str(b["lv"]) +
                 ("월간" if b.get("cyc") == "month" else "주간")).replace(" ", "")
check("maple boss search 카링 hits", any("카링" in hay(b) for b in bosses))
check("maple boss search 월간 hits", sum("월간" in hay(b) for b in bosses) >= 1)
check("maple boss search 익스트림 hits", any("익스트림" in hay(b) for b in bosses))

# STS2
s2 = hub("sts2")
for token in ['data-066e="cost-filter"', 'id="cost-filters"',
              "function renderCostFilters()", "function costMatches(c)",
              "state.cardCost = 'all'", "renderCostFilters();",
              'data-066e="core-progress"', "function pickCoreAll()",
              "window.pickCoreAll = pickCoreAll", "코어 모두 담기",
              'role="progressbar"']:
    check(f"sts2 {token[:36]}", token in s2)
st = json.loads(re.search(r'id="st-data"[^>]*>(.*?)</script>', s2, re.S).group(1))
costs = [c["c"] for ch in st["chars"] for c in ch["cards"]]
for c in ["0", "1", "2", "X"]:
    check(f"sts2 cost {c} exists", c in costs)
check("sts2 cost 3+ exists", any(c.isdigit() and int(c) >= 3 for c in costs))
check("sts2 arche core nonempty",
      all(a["core"] for ch in st["chars"] for a in ch["arche"]))

# 실버
sp = hub("silver-palace")
for token in ['data-066e="boss-search"', 'id="sp-boss-search"',
              'oninput="onSpBossSearch(this.value)"', 'id="sp-boss-count"',
              'id="sp-boss-empty"', "function resetSpBossSearch()",
              'data-066e="guide-search"', 'id="sp-guide-search"',
              'oninput="onSpGuideSearch(this.value)"', 'id="sp-guide-count"',
              "function resetSpGuideSearch()",
              'data-066e="stamina-presets"', "setStaminaPreset(240)",
              "function setStaminaPreset(v)"]:
    check(f"silver {token[:36]}", token in sp)
check("silver boss rows 12", sp.count('class="boss-row"') == 12)
check("silver guide cards 9", sp.count('class="gcard"') == 9)
check("silver stamina presets 5", sp.count('class="e66-preset"') == 5)
# 검색 대상 텍스트에 실제 적중어 존재
boss_part = sp[sp.index('id="boss-vita"'):sp.index('id="boss-savage"')]
check("silver boss search 연소 hits", "연소" in boss_part)
guide_part = sp[sp.index('id="sp-guide-grid"'):]
check("silver guide search 리세마라 hits", "리세마라" in guide_part[:20000])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
