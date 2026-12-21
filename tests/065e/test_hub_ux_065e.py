#!/usr/bin/env python3
"""065-E 메이플/STS2/실버팰리스 UX 회귀 테스트 (오프라인, 소스만 검사).

- 세 허브 히어로 빠른 진입 카드 3개(data-065e="quick"), 가이드 진입 포함.
- 메이플: 직업 검색(직업·스킬·어빌리티) + 초기화, HEXA 칩 순위 숫자.
- STS2: 카드 검색 + 유형 필터 + 개수, 키워드 벽 접힘(details), 칩 체력 라벨.
- 실버: 도감 정렬·필터 초기화, 라인업 이름 라벨 20개, 가이드 점프줄.
- 인라인 핸들러가 전역에 노출됨(IIFE 허브), e65 CSS 글자 하한 11.5px, div 균형.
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
    check(f"{slug} quick entry", s.count('data-065e="quick"') == 1
          and s.count('class="e65-q"') == 3)
    check(f"{slug} quick before kpis",
          s.index('data-065e="quick"') < s.index('class="nx-kpis"'))
    check(f"{slug} guide entry in quick",
          "초보 가이드" in s[s.index('data-065e="quick"'):s.index('class="nx-kpis"')])
    css = re.search(r"065-E.*?</style>", s, re.S).group(0)
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css)]
    check(f"{slug} e65 font floor", sizes and min(sizes) >= 11.5)
    check(f"{slug} div balance",
          len(re.findall(r"<div[\s>]", s)) == len(re.findall(r"</div>", s)))

# 메이플
m = hub("maplestory")
for token in ['id="job-search"', 'oninput="onJobSearch(this.value)"',
              "window.onJobSearch = onJobSearch",
              "window.resetJobSearch = resetJobSearch",
              "function jobHay(j)", "j.abil.join(' ')",
              "'<i><b>' + (i + 1) + '</b>'"]:
    check(f"maple {token[:32]}", token in m)
data = json.loads(re.search(r'id="maple-data"[^>]*>(.*?)</script>', m, re.S).group(1))
hay = lambda j: (j["n"] + j["stat"] + " ".join(j["vcore"] + j["hexa"] + j["abil"])).replace(" ", "")
check("maple search 보공 hits", any("보공" in hay(j) for j in data["jobs"]))
check("maple search 비숍 one", sum("비숍" in hay(j) for j in data["jobs"]) == 1)

# STS2
t = hub("sts2")
for token in ['id="card-search"', 'oninput="onCardSearch(this.value)"',
              "window.onCardSearch = onCardSearch",
              "window.resetCardFilter = resetCardFilter",
              'id="type-filters"', "function renderTypeFilters()",
              "renderTypeFilters();\n  renderCards();",
              'id="card-count"', "state.cardType !== 'all' && d.k !== state.cardType",
              '<details class="e65-kw" data-065e="kw">',
              "키워드 9개 펼쳐 보기", 'st-chip-hp">체력 \' + esc(c.hp)']:
    check(f"sts2 {token[:32]}", token in t)
check("sts2 kw tips kept", t.count('class="st-tip"') >= 9)
st = json.loads(re.search(r'id="st-data"[^>]*>(.*?)</script>', t, re.S).group(1))
kinds = {c["k"] for ch in st["chars"] for c in ch["cards"]}
check("sts2 card kinds", {"Attack", "Skill", "Power"} <= kinds)

# 실버
v = hub("silver-palace")
for token in ['id="db-sort"', 'onchange="setDbSort(this.value)"',
              "function setDbSort", "function clearDbFilters()",
              'id="db-filter-reset"', "dbFilterActive()",
              'data-065e="guide-jump"', 'id="sp-guide-grid"',
              "가이드 9편 바로 보기"]:
    check(f"silver {token[:32]}", token in v)
check("silver lineup labels 20", v.count('class="e65-lname"') == 20)
check("silver empty reset btn", v.count('onclick="clearDbFilters()"') >= 2)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
