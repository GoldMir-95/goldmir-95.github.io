#!/usr/bin/env python3
"""062-C 밝은 심플 후속·글 줄이기 회귀 테스트 (오프라인, 소스 파일만 검사).

- 긴 노트(>180자)는 nx-note-more로 접혀 첫 화면에 그대로 노출되지 않는다.
  (법적 고지 foot-note와 내비게이션 의사 문단은 제외)
- 밝은 테마에서 파스텔 글자색이 남았던 자리마다 light 오버라이드가 있다.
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


NOTE_CLASSES = {"note", "gi-note", "sr-note", "wu-note", "card-note",
                "src", "data-note", "nx-note"}
hubs = sorted((ROOT / "site/extra").glob("*/index.html"))
check("허브 14종 존재", len(hubs) == 14)

for hub in hubs:
    s = hub.read_text(encoding="utf-8")
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
    body = re.sub(r"<details.*?</details>", "", body, flags=re.S)
    offenders = []
    for attrs, inner in re.findall(r"<p(\s[^>]*)?>(.*?)</p>", body, re.S):
        attrs = attrs or ""
        cm = re.search(r'class="([^"]*)"', attrs)
        if not cm or "id=" in attrs:
            continue
        classes = set(cm.group(1).split())
        if not (classes & NOTE_CLASSES) or any("foot-note" in c for c in classes):
            continue
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", inner)).strip()
        if len(text) > 180:
            offenders.append(text[:40])
    check(f"{hub.parent.name}: 접히지 않은 긴 노트 없음", not offenders)

# 접기 스타일은 공통 크롬에 있다 (14허브 모두 로드)
chrome = (ROOT / "site/static/css/nexa-chrome.css").read_text(encoding="utf-8")
check("chrome: nx-note-more 스타일", ".nx-note-more summary" in chrome)
check("chrome: nx-tag light 대비",
      'html[data-theme="light"] .nx-tag--ok' in chrome
      and 'html[data-theme="light"] .nx-tag--wait' in chrome)

LIGHT_OVERRIDES = {
    "pokemon": [".counts .x4 b", ".counts .x05 b", ".tt.res .mul",
                ".tt.imm .mul", ".tier-S", ".tier-A", ".tier-B", ".brand-mark"],
    "genshin": [".gi-tier.t1"],
    "starrail": [".sr-tier.t1"],
    "wuwa": [".wu-tier.t1"],
    "lol": [".grade.gold", ".grade.silver"],
    "maplestory": [".jc--war", ".jc--thi"],
    "codes": ['.gtag[data-g="silver"]', '.gtag[data-g="genshin"]',
              '.gtag[data-g="wuwa"]', '.gtag[data-g="starrail"]',
              '.gtag[data-g="pokemon"]'],
}
for hub, selectors in LIGHT_OVERRIDES.items():
    s = (ROOT / f"site/extra/{hub}/index.html").read_text(encoding="utf-8")
    for sel in selectors:
        check(f"{hub}: light {sel}",
              f'html[data-theme="light"] {sel}' in s)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
