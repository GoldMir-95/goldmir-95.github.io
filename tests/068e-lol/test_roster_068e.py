#!/usr/bin/env python3
"""068-E LoL 도감 검색/탐색 UX 테스트 (오프라인).

- 검색 자동완성(빈 검색어=즐겨찾기·최근 상단, 매칭 순위, 하이라이트, 키보드/IME 가드)
- 역할+난이도+즐겨찾기만 필터 조합, 적용 중 필터 칩, 빈 결과 단계 완화
- 카드 정보 밀도(074-A: 아이콘+이름+역할·영문명, 지표 바는 상세에서만), 그리드 방향키 이동
- 순수 로직은 node로 실제 실행해 검증, 068-E CSS 글자 하한 11.5px
"""
import json
import re
import shutil
import subprocess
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


def extract_fn(src, name):
    i = src.index(f"function {name}(")
    j = src.find("\n  function ", i)
    return src[i:j] if j != -1 else src[i:]


lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
block = lol[lol.index("/* ---------------- 064"):lol.index("function setTab(")]
css = lol[lol.index("068-E LoL 도감"):lol.index("</style>", lol.index("068-E LoL 도감"))]

# ---------- (1) 자동완성 마크업/접근성 ----------
for marker in ('id="roster-suggest"', 'role="combobox"', 'aria-controls="roster-suggest"',
               'aria-autocomplete="list"', 'onkeydown="onRosterKey(event)"',
               'onfocus="onRosterFocus()"', 'id="roster-q-clear"',
               'aria-activedescendant', 'renderRosterSuggest', 'pickRosterSuggest',
               'rosterSuggestRows', 'window.onRosterKey', 'window.pickRosterSuggest'):
    check(f"suggest marker {marker}", marker in lol)
check("suggest IME guard", "isComposingEvent(e)" in extract_fn(block, "onRosterKey"))
check("suggest caps 8 + more note", "slice(0,8)" in block and "그리드에서 모두 보기" in block)
check("suggest highlight", "<mark>" in block and "rosterMark" in block)
check("count aria-live", 'id="roster-count" role="status" aria-live="polite"' in lol)

# ---------- (2) 난이도/즐겨찾기 필터 + 활성 칩 ----------
for marker in ('id="roster-diff-filters"', 'id="roster-fav-filter"', 'id="roster-active"',
               "ROSTER_DIFFS", "쉬움 0–3", "보통 4–6", "어려움 7–10",
               "setRosterDiff", "toggleRosterFavOnly", "clearRosterPart",
               "renderRosterActive", "★ 즐겨찾기만", "즐겨찾기·최근 먼저",
               "window.setRosterDiff", "window.clearRosterPart"):
    check(f"filter marker {marker}", marker in lol)
check("diff counts within role", "현재 역할 안에서 센다" in block)
check("clearRoster resets all", "roster.diff=''; roster.favOnly=false" in block)

# ---------- (3) 카드 밀도 + 그리드 키보드 ----------
for marker in ("data-roster-card", "rd-diff", "rd-bar", "rd-info", "rd-role", "rd-en",
               "onRosterGridKey", 'onkeydown="onRosterGridKey(event)"',
               "window.onRosterGridKey"):
    check(f"card/grid marker {marker}", marker in lol)
check("074-A card has no apt stats", "rd-apt" not in lol)
check("grid cols from layout", "cards[cols].offsetTop===top" in block)
check("personal row capped", "fav.slice(0,10)" in block)

# ---------- (4) 빈 결과 ----------
for marker in ("rosterEmptyHtml", "조건에 맞는 챔피언이 없어요", "검색어 지우기",
               "난이도 전체로", "역할 전체로", "즐겨찾기만 해제", "초성(ㅇㅌㄹㅅ)"):
    check(f"empty marker {marker}", marker in block)

# ---------- (5) CSS ----------
check("068-E CSS font floor 11.5px",
      all(float(x) >= 11.5 for x in re.findall(r"font-size:\s*([\d.]+)px", css)))
check("068-E touch targets", css.count("min-height:44px") >= 3 and "height:44px" in css)
check("068-E suggest responsive", "calc(100vw - 32px)" in css and "@media(max-width:700px)" in css)

# ---------- (6) 순수 로직 node 실행 ----------
node = shutil.which("node")
check("node available", bool(node))
if node:
    prelude = """
var CHO = ["ㄱ","ㄲ","ㄴ","ㄷ","ㄸ","ㄹ","ㅁ","ㅂ","ㅃ","ㅅ","ㅆ","ㅇ","ㅈ","ㅉ","ㅊ","ㅋ","ㅌ","ㅍ","ㅎ"];
"""
    fns = ["norm", "choseong", "hits", "esc"]
    js = prelude + "\n".join(extract_fn(lol, f) for f in fns)
    # roster 상태/상수/의존 함수
    i = block.index("var ROSTER_TAGS")
    js += block[i:block.index("function rosterVer()")]
    js = js.replace(
        "fav: rosterReadIds(ROSTER_FAV_KEY), recent: rosterReadIds(ROSTER_RECENT_KEY)",
        "fav: [], recent: []")
    js += "\n".join(extract_fn(block, f) for f in
                    ["rosterDiffBand", "rosterInDiff", "rosterFiltered",
                     "rosterById", "rosterSuggestRows", "rosterMark", "rosterEmptyHtml"])
    js += """
function C(id,name,tags,diff){return {id:id,name:name,title:'',tags:tags,info:{difficulty:diff,attack:5,defense:5,magic:5},image:{full:id+'.png'}};}
roster.all=[C('Aatrox','아트록스',['Fighter'],4),C('Ahri','아리',['Mage','Assassin'],5),
 C('Ashe','애쉬',['Marksman'],4),C('Azir','아지르',['Mage'],9),C('Garen','가렌',['Fighter','Tank'],1),
 C('Lux','럭스',['Mage','Support'],4),C('Zed','제드',['Assassin'],7),C('Yasuo','야스오',['Fighter'],10)];
var out={};
roster.diff='easy'; out.easy=rosterFiltered().map(c=>c.id);
roster.diff='hard'; roster.tag='Mage'; out.hardMage=rosterFiltered().map(c=>c.id);
roster.tag=''; roster.diff=''; roster.fav=['Lux','Ashe']; roster.favOnly=true;
out.favOnly=rosterFiltered().map(c=>c.id);
roster.favOnly=false; roster.recent=['Zed','Lux']; roster.q='';
out.suggestEmpty=rosterSuggestRows().rows.map(c=>c.id);
roster.q='아'; out.suggestA=rosterSuggestRows().rows.map(c=>c.id);
roster.q='ㅇㄹ'; out.suggestCho=rosterSuggestRows().rows.map(c=>c.id);
roster.q='az'; out.suggestEn=rosterSuggestRows().rows.map(c=>c.id);
out.mark=rosterMark('Azir');
roster.q='없는챔프'; roster.tag='Tank'; roster.diff='hard';
out.empty=rosterEmptyHtml();
console.log(JSON.stringify(out));
"""
    r = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=30)
    check("node harness runs", r.returncode == 0)
    if r.returncode != 0:
        print(r.stderr[:2000])
    else:
        out = json.loads(r.stdout.strip().splitlines()[-1])
        check("diff easy 0-3", out["easy"] == ["Garen"])
        check("diff hard + role Mage", out["hardMage"] == ["Azir"])
        check("favOnly", sorted(out["favOnly"]) == ["Ashe", "Lux"])
        check("suggest empty = fav then recent dedup",
              out["suggestEmpty"] == ["Lux", "Ashe", "Zed"])
        check("suggest prefix rank name order", out["suggestA"] == ["Ahri", "Azir", "Aatrox"])
        check("suggest choseong ㅇㄹ -> 아리", out["suggestCho"] == ["Ahri"])
        check("suggest english az -> Azir", out["suggestEn"] == ["Azir"])
        check("mark wraps match", "<mark>" in out["mark"])
        check("empty shows conds + relax btns",
              all(m in out["empty"] for m in
                  ("없는챔프", "탱커", "검색어 지우기", "난이도 전체로", "역할 전체로")))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
