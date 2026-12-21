#!/usr/bin/env python3
"""072-A 홈/검색 보완 오프라인 테스트 (065~071 비중복).

- 홈: 보이는 결과 개수 칩(서버 초기값=전체 수)·필터 초기화 버튼(기본 숨김)
- 검색: 초성/붙여쓰기 매칭 강조, Alt+1~9 키 칩(쿼리+첫 9개만), Esc 2단계 토큰
- 순수 함수: shouldShowReset/countLabel, highlight, resultHtml
- 072-A CSS 글자 하한 11.5px, 키 칩은 hover 가능한 데스크톱에서만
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
total = len(site.genre_items())

for lang in site.languages:
    body = site.hub_body(lang)
    check(f"{lang} count chip", "data-game-count" in body and "data-count-tpl=" in body)
    count_text = re.search(r'data-game-count[^>]*>([^<]+)<', body)
    check(f"{lang} count initial total",
          bool(count_text) and str(total) in count_text.group(1))
    check(f"{lang} reset hidden default",
          re.search(r"data-game-reset hidden", body) is not None)
    # 개수·초기화는 컨트롤 줄 안에 있어야 한다
    controls = body.split("games-controls-side", 1)[1].split("genre-blocks", 1)[0]
    check(f"{lang} count+reset in controls",
          "data-game-count" in controls and "data-game-reset" in controls)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("mappedRange", "quick-result-key", "Alt+", "Esc 2단계",
              "panel && !panel.hidden"):
    check(f"search.js {token}", token in search_js)
genre_js = (ROOT / "site/static/js/genre.js").read_text(encoding="utf-8")
for token in ("shouldShowReset", "countLabel", "syncCountReset",
              "data-game-count", "data-game-reset"):
    check(f"genre.js {token}", token in genre_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("072-A 홈/검색", 1)[1]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
rems = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("072 css font floor", all(s >= 11.5 for s in sizes)
      and all(s * 16 >= 11.5 for s in rems))
check("072 css count+reset+key", ".games-count" in layer
      and ".games-reset" in layer and ".quick-result-key" in layer)
check("072 css key desktop only",
      "(hover: hover) and (pointer: fine)" in layer
      and re.search(r"\.quick-result-key \{ display: none; \}", layer) is not None)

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
    hl = lambda t, q: ctx.eval(
        f"__MIRSEARCH__.highlight({json.dumps(t, ensure_ascii=False)}, "
        f"{json.dumps(q, ensure_ascii=False)})")
    check("highlight exact unchanged", hl("원신 계산기", "원신") == "<mark>원신</mark> 계산기")
    check("highlight jamo", hl("원신", "ㅇㅅ") == "<mark>원신</mark>")
    check("highlight jamo partial", hl("리그 오브 레전드", "ㄹㄱ") == "<mark>리그</mark> 오브 레전드")
    check("highlight squish", hl("실버 팰리스", "실버팰리스") == "<mark>실버 팰리스</mark>")
    check("highlight no match plain", hl("원신", "명조") == "원신")
    check("highlight escapes", hl("<원신>", "ㅇㅅ") == "&lt;<mark>원신</mark>&gt;")
    entry = {"kind": "game", "cat": "game", "title": "원신", "sub": "",
             "url": "/ko/genshin/", "badge": "게임", "img": "", "color": "#000"}
    row = ctx.eval(
        f"__MIRSEARCH__.resultHtml({json.dumps(entry, ensure_ascii=False)}, "
        f"'원신', '', '', 2)")
    check("resultHtml Alt+3 chip", "Alt+3" in row and "quick-result-key" in row)
    row10 = ctx.eval(
        f"__MIRSEARCH__.resultHtml({json.dumps(entry, ensure_ascii=False)}, "
        f"'원신', '', '', 9)")
    check("resultHtml no chip past 9", "quick-result-key" not in row10)
    row_empty = ctx.eval(
        f"__MIRSEARCH__.resultHtml({json.dumps(entry, ensure_ascii=False)}, "
        f"'', '', '', 0)")
    check("resultHtml no chip empty query", "quick-result-key" not in row_empty)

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
    check("reset hidden all+off",
          gctx.eval("__NEXAGENRE__.shouldShowReset('all', false)") is False)
    check("reset shown genre",
          gctx.eval("__NEXAGENRE__.shouldShowReset('rpg', false)") is True)
    check("reset shown mine",
          gctx.eval("__NEXAGENRE__.shouldShowReset('all', true)") is True)
    check("countLabel", gctx.eval(
        "__NEXAGENRE__.countLabel('{n}개', 7)") == "7개")
    check("countLabel fallback", gctx.eval(
        "__NEXAGENRE__.countLabel('', 3)") == "3")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
