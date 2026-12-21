#!/usr/bin/env python3
"""071-A 홈/검색 보완 오프라인 테스트 (065~070 비중복).

- 홈: '★ 내 게임만' 토글 마크업·빈 상태·카드 신선도 배지 재료(data-label-fresh)
- 검색: 검색어 고정(핀) 라벨·placeholder 순환 재료·Ctrl+Enter 새 탭 토큰
- 순수 함수: togglePinnedList/mergeRecent/capRecent, daysSince/isFresh
- 071-A CSS 글자 하한 11.5px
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
    check(f"{lang} mine toggle", body.count("data-game-mine") >= 1
          and "data-game-mine-count" in body and "data-game-mine-empty" in body)
    check(f"{lang} mine toggle hidden default",
          re.search(r"data-game-mine aria-pressed=\"false\" hidden", body) is not None)
    check(f"{lang} fresh label", "data-label-fresh=" in body)
    box = site.search_box(lang, variant="inline")
    check(f"{lang} pin labels", "data-label-pin=" in box and "data-label-unpin=" in box)
    check(f"{lang} placeholder examples",
          re.search(r'data-placeholder-examples="[^"]+\|[^"]+"', box) is not None)
    check(f"{lang} keys hint ctrl-enter", "Ctrl+Enter" in box)
    overlay = site.search_box(lang, variant="overlay")
    check(f"{lang} overlay no placeholder cycle", "data-placeholder-examples" not in overlay)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("PINNED_KEY", "togglePinnedList", "mergeRecent", "capRecent",
              "data-search-pin", "quick-chip-pin", "data-placeholder-examples",
              '"_blank"', "prefers-reduced-motion"):
    check(f"search.js {token}", token in search_js)
genre_js = (ROOT / "site/static/js/genre.js").read_text(encoding="utf-8")
for token in ("nexa:hub-mine:v1", "favSlugs", "nexa:favs", "game-card-fresh",
              "daysSince", "isFresh", "data-game-mine-empty"):
    check(f"genre.js {token}", token in genre_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("071-A 홈/검색", 1)[1]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
rems = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("071 css font floor", all(s >= 11.5 for s in sizes)
      and all(s * 16 >= 11.5 for s in rems))
check("071 css mine+pin", ".games-mine" in layer and ".quick-chip-pin" in layer
      and ".game-card-fresh" in layer)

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
    check("pin add", json.loads(ctx.eval(
        "JSON.stringify(__MIRSEARCH__.togglePinnedList(['a'],'b'))")) == ["b", "a"])
    check("pin remove", json.loads(ctx.eval(
        "JSON.stringify(__MIRSEARCH__.togglePinnedList(['a','b'],'a'))")) == ["b"])
    check("merge pinned first dedup", json.loads(ctx.eval(
        "JSON.stringify(__MIRSEARCH__.mergeRecent(['a','b','c'],['c']))")) == ["c", "a", "b"])
    capped = json.loads(ctx.eval(
        "JSON.stringify(__MIRSEARCH__.capRecent(['1','2','3','4','5','6','7'],['7']))"))
    check("cap keeps pinned", capped[0] == "7" and len(capped) == 6 and "6" not in capped)

    # genre.js 는 탭/카드가 없으면 조기 반환하므로 최소 DOM 스텁으로 순수 함수만 검증
    gctx = quickjs.Context()
    gctx.eval("""
    var window = globalThis;
    window.localStorage = { getItem: function(){return null;},
      setItem: function(){}, removeItem: function(){} };
    window.addEventListener = function(){};
    function fakeEl(attrs) {
      return { attrs: attrs || {}, hidden: false, children: [],
        getAttribute: function(k){ return this.attrs[k] || null; },
        setAttribute: function(k,v){ this.attrs[k] = v; },
        removeAttribute: function(k){ delete this.attrs[k]; },
        querySelector: function(){ return null; },
        querySelectorAll: function(){ return []; },
        addEventListener: function(){} };
    }
    var tab = fakeEl({"data-genre-filter":"all"});
    tab.parentNode = { appendChild: function(){} };
    tab.textContent = "전체";
    var card = fakeEl({"data-genre":"rpg","data-slug":"genshin","data-updated":"2026-12-20","data-name":"원신"});
    var document = {
      querySelectorAll: function(sel){
        if (sel === "[data-genre-filter]") return [tab];
        if (sel === "[data-genre-card]") return [card];
        return [];
      },
      querySelector: function(){ return null; },
      createElement: function(){ return fakeEl({}); }
    };
    """)
    gctx.eval(genre_js)
    check("daysSince", gctx.eval(
        "__NEXAGENRE__.daysSince('2026-12-20', new Date(2026,11,21))") == 1)
    check("isFresh 7d edge", gctx.eval(
        "__NEXAGENRE__.isFresh('2026-12-14', new Date(2026,11,21))") is True)
    check("isFresh 8d out", gctx.eval(
        "__NEXAGENRE__.isFresh('2026-12-13', new Date(2026,11,21))") is False)
    check("isFresh future out", gctx.eval(
        "__NEXAGENRE__.isFresh('2026-12-25', new Date(2026,11,21))") is False)
    check("isFresh blank out", gctx.eval(
        "__NEXAGENRE__.isFresh('', new Date(2026,11,21))") is False)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
