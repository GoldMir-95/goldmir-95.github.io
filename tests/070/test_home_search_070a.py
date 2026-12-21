#!/usr/bin/env python3
"""070-A 홈/검색 보완 오프라인 테스트 (065~069 비중복).

- 검색: 결과 더 보기(10→24)·Tab 자동완성·빈 패널 그룹 헤더·활성 스크롤 토큰
- 홈: 게임 정렬(기본/최신/이름)·카드/목록 보기·장르 탭 ←→, 카드 data-updated
- 최근 업데이트 레일: 좌우 버튼·진행바 마크업
- 070-A CSS 글자 하한 11.5px
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


site = builder.Site("https://goldmir-95.github.io", "")

for lang in site.languages:
    body = site.hub_body(lang)
    check(f"{lang} sort controls", body.count("data-game-sort=") == 3)
    check(f"{lang} view controls", body.count("data-game-view=") == 2)
    check(f"{lang} fresh nav", "data-fresh-prev" in body and "data-fresh-next" in body
          and "data-fresh-progress" in body and "data-fresh-rail" in body)
    dates = re.findall(r'data-updated="([^"]*)"', body)
    check(f"{lang} card updated format", len(dates) >= 10 and all(
        d == "" or re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in dates))
    check(f"{lang} card names", body.count('data-name="') >= 10)
    box = site.search_box(lang, variant="inline")
    check(f"{lang} search 070 labels", all(k in box for k in
          ("data-label-more=", "data-label-group-mine=", "data-label-group-featured=")))
    check(f"{lang} keys hint tab", "Tab" in box)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("MAX_EXPANDED", "completionFor", "data-search-more", "quick-group-head",
              "scrollIntoView", "resultLimit"):
    check(f"search.js {token}", token in search_js)
genre_js = (ROOT / "site/static/js/genre.js").read_text(encoding="utf-8")
for token in ("compareCards", "nexa:hub-sort:v1", "nexa:hub-view:v1", "is-list-view",
              "ArrowRight"):
    check(f"genre.js {token}", token in genre_js)
hub_js = (ROOT / "site/static/js/hub.js").read_text(encoding="utf-8")
check("hub.js fresh rail", "initFreshRail" in hub_js and "data-fresh-progress" in hub_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("070-A 홈/검색", 1)[1]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
rems = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("070 css font floor", all(s >= 11.5 for s in sizes)
      and all(s * 16 >= 11.5 for s in rems))
check("070 css list view", ".is-list-view .game-card-main" in layer)

# 순수 함수 실행 검증 (quickjs 있을 때)
try:
    import quickjs
except ImportError:
    quickjs = None
if quickjs:
    stub = """
    var window = globalThis;
    var document = { querySelector: function(){return null;},
      querySelectorAll: function(){return [];},
      documentElement: { getAttribute: function(){return "ko";} },
      addEventListener: function(){} };
    window.localStorage = { getItem: function(){return null;},
      setItem: function(){}, removeItem: function(){} };
    """
    ctx = quickjs.Context()
    ctx.eval(stub)
    ctx.eval(search_js)
    entries = [{"kind": "game", "lang": "ko", "title": f"게임{i} 테스트",
                "sub": "", "url": f"/g{i}/", "badge": "게임", "cat": "game",
                "keys": "테스트"} for i in range(30)]
    ctx.eval(f"var E = {json.dumps(entries, ensure_ascii=False)};")
    check("filter default 10", ctx.eval(
        "__MIRSEARCH__.filter(E,'테스트','ko',null).filter(function(e){return !e.related}).length") == 10)
    check("filter expanded 24", ctx.eval(
        "__MIRSEARCH__.filter(E,'테스트','ko',null,24).filter(function(e){return !e.related}).length") == 24)
    check("completion prefix", ctx.eval(
        "__MIRSEARCH__.completionFor({title:'리그 오브 레전드'},'리그')") == "리그 오브 레전드")
    check("completion no match", ctx.eval(
        "__MIRSEARCH__.completionFor({title:'리그 오브 레전드'},'원신')") == "")
    check("completion exact empty", ctx.eval(
        "__MIRSEARCH__.completionFor({title:'원신'},'원신')") == "")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
