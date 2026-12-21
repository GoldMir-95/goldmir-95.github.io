#!/usr/bin/env python3
"""065-D 명조·원신·스타레일 UX 회귀 테스트 (오프라인, 소스 파일만 검사).

- 히어로 빠른 진입 4버튼(코드·픽업·파티 빌더·검색)이 3개 허브에 있다.
- 캐릭터 카드가 div 래퍼 + 상세 버튼 + 퀵 액션(+파티/★보유) 구조다(중첩 버튼 없음).
- 보유만 토글·보유 저장 키·ownedOnly 필터가 연결돼 있다.
- 코드 전부 복사·파티 링크 복사·?party= 불러오기가 있다.
- 레일 픽업 카드 id(rail-pickup)와 065-D CSS 글자 하한(11.5px)을 지킨다.
기능 동작은 hub_ux_065d.test.js(node)가 검증한다.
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


HUBS = {
    "wuwa": ("wu", "tower", "4.0 예정 픽업"),
    "genshin": ("gi", "reactions", "7.3 기원"),
    "starrail": ("sr", "endgame", "4.7 픽업"),
}

for slug, (p, party_tab, pickup) in HUBS.items():
    t = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")

    # 히어로 빠른 진입
    check(f"{slug} quick nav", f'class="{p}-quick" aria-label="빠른 진입"' in t)
    check(f"{slug} quick codes", "switchTab('codes')" in t and 'id="quick-code-count"' in t)
    check(f"{slug} quick pickup", 'onclick="goPickup()"' in t and pickup in t)
    check(f"{slug} quick party", f"switchTab('{party_tab}')" in t)
    check(f"{slug} quick search", 'onclick="goCharSearch()"' in t)
    i = t.index('id="rail-pickup"')
    m = re.search(r"<h2>([^<]+)</h2>", t[i:i + 600])
    check(f"{slug} rail pickup id on pickup card", bool(m) and m.group(1) == pickup)

    # 카드 구조: div 래퍼 + main 버튼 + 퀵 액션, 중첩 버튼 아님
    check(f"{slug} card wrapper", f"""'<div class="{p}-card" """ in t)
    check(f"{slug} card main btn", f'class="{p}-card-main"' in t)
    check(f"{slug} card actions", "cardActionsHtml(c)" in t and f"{p}-card-actions" in t)
    check(f"{slug} no nested card button",
          f"""<button type="button" class="{p}-card" """ not in t)

    # 보유
    check(f"{slug} owned toggle", 'id="owned-toggle"' in t and "toggleOwnedOnly()" in t)
    check(f"{slug} owned key", f'LS.get("{p}_owned"' in t and f'LS.set("{p}_owned"' in t)
    check(f"{slug} owned filter", "state.ownedOnly && !ownedSet[c.id]" in t)
    check(f"{slug} owned state init", "ownedOnly: false" in t)

    # 복사·공유
    check(f"{slug} copy all codes", 'onclick="copyAllCodes()"' in t)
    check(f"{slug} copy party link", 'onclick="copyPartyLink()"' in t)
    check(f"{slug} party param parse", "[?&]party=" in t and "initQuick065();" in t)

    # 태그 균형 + CSS 글자 하한
    for tag in ("div", "button", "section", "nav"):
        check(f"{slug} {tag} balance", t.count(f"<{tag}") == t.count(f"</{tag}>"))
    layer = t.split("065-D 퀵 진입·카드 퀵 액션 (밝은 심플) */", 1)[1].split("</style>", 1)[0]
    sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)px", layer)]
    check(f"{slug} 065-D font floor", bool(sizes) and all(s >= 11.5 for s in sizes))

# 픽업 항목 -> 상세 (도감에 있는 캐릭터만 버튼화)
sr = (ROOT / "site/extra/starrail/index.html").read_text(encoding="utf-8")
for cid in ("aha", "acheron", "dhil", "jingyuan"):
    check(f"starrail pickup btn {cid}", f"""onclick="openChar('{cid}')" aria-label="픽업 캐릭터 상세 보기\"""" in sr)
gi = (ROOT / "site/extra/genshin/index.html").read_text(encoding="utf-8")
for cid in ("nicole", "varka"):
    check(f"genshin pickup btn {cid}", f"""onclick="openChar('{cid}')" aria-label="픽업 캐릭터 상세 보기\"""" in gi)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
