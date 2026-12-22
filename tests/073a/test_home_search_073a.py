#!/usr/bin/env python3
"""073-A 홈/검색 보완 오프라인 테스트 (065~072 비중복, 대형 플랫폼 패턴).

- 홈 점프 내비(Steam 서브내비/YouTube 칩): 6섹션 앵커, calendar/feed/MY 제외
- 상태 필터(Steam 스토어): 카드 data-state 버킷·개수 합=전체·AND/초기화/URL 토큰
- 오타 교정 안내(Google): correctionFor 경계(정확/약칭/초성/짧은어 제외)
- 검색 결과 ★(Steam 위시리스트): toggleFavList 상한/토글, favHtml 게임만
- 073-A CSS 글자 하한 11.5px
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
    jump = re.search(r'data-hub-jump.*?</nav>', body, re.S)
    check(f"{lang} jump nav", bool(jump))
    if jump:
        ids = re.findall(r'data-jump-link="([^"]+)"', jump.group(0))
        check(f"{lang} jump ids", ids == ["fresh", "popular", "quick-tools",
                                          "games", "tools", "guides"])
        check(f"{lang} jump excludes calendar/feed/my/today",
              not any(x in ids for x in ("calendar", "feed", "my-games", "today")))
        for sid in ids:
            check(f"{lang} jump target #{sid}", f'id="{sid}"' in body)
    cards = re.findall(r'data-genre-card[^>]*data-state="(live|upcoming)"', body)
    check(f"{lang} card data-state all", len(cards) == total)
    seg = re.search(r'class="games-state".*?</div>', body, re.S)
    check(f"{lang} state seg", bool(seg) and 'data-game-state="live"' in seg.group(0)
          and 'data-game-state="upcoming"' in seg.group(0))
    if seg:
        counts = [int(n) for n in re.findall(r"<small>(\d+)</small>", seg.group(0))]
        check(f"{lang} state counts sum", len(counts) == 2 and sum(counts) == total
              and counts[0] == cards.count("live")
              and counts[1] == cards.count("upcoming"))
    check(f"{lang} game empty hidden", "data-game-empty hidden" in body)
    box = site.search_box(lang, variant="inline")
    check(f"{lang} search labels corrected/fav",
          "data-label-corrected=" in box and "data-label-fav=" in box
          and "data-label-fav-on=" in box)

base = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
check("overlay labels", "{{SEARCH_CORRECTED_LABEL}}" in base
      and "{{SEARCH_FAV_LABEL}}" in base and "{{SEARCH_FAV_ON_LABEL}}" in base)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("correctionFor", "toggleFavList", "favHtml", "data-search-correct",
              "data-search-fav", "quick-correct-chip", "quick-result-fav"):
    check(f"search.js {token}", token in search_js)
genre_js = (ROOT / "site/static/js/genre.js").read_text(encoding="utf-8")
for token in ("currentState", "stateMatch", "data-game-state", "data-game-empty",
              'searchParams.set("state"'):
    check(f"genre.js {token}", token in genre_js)
hub_js = (ROOT / "site/static/js/hub.js").read_text(encoding="utf-8")
check("hub.js scrollspy", "initJumpNav" in hub_js and "IntersectionObserver" in hub_js
      and "data-jump-link" in hub_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("073-A 홈/검색", 1)[1]
sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", layer)]
rems = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("073 css font floor", all(s >= 11.5 for s in sizes)
      and all(s * 16 >= 11.5 for s in rems))
check("073 css jump/state/fav", ".hub-jump" in layer and ".games-state" in layer
      and ".quick-result-fav" in layer and ".quick-correct-chip" in layer)
check("073 css jump sticky+scroll-margin",
      "position: sticky" in layer and "scroll-margin-top" in layer)

i18n = json.loads((ROOT / "data/i18n.json").read_text(encoding="utf-8"))["strings"]
for key in ("search.corrected", "hub.games.state.label", "hub.games.empty",
            "hub.jump.label"):
    check(f"i18n {key} 3lang", set(i18n.get(key, {})) == {"ko", "en", "zh-Hant"})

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
    entries = [
        {"kind": "game", "cat": "game", "slug": "pokemon", "title": "포켓몬 챔피언스",
         "sub": "", "url": "/pokemon/", "badge": "게임", "img": "", "color": "#000",
         "keys": "pokemon 포챔스"},
        {"kind": "game", "cat": "game", "slug": "genshin", "title": "원신",
         "sub": "", "url": "/genshin/", "badge": "게임", "img": "", "color": "#111",
         "keys": "genshin"},
    ]
    ej = json.dumps(entries, ensure_ascii=False)
    corr = lambda q: ctx.eval(
        f"__MIRSEARCH__.correctionFor({ej}, {json.dumps(q, ensure_ascii=False)})")
    check("correction typo", corr("포캣몬") == "포켓몬")
    check("correction exact none", corr("포켓몬") == "")
    check("correction alias none", corr("포챔스") == "")
    check("correction jamo none", corr("ㅇㅅ") == "")
    check("correction short none", corr("원신") == "")
    check("correction unrelated none", corr("명조우") == "")
    check("correction empty results", ctx.eval(
        "__MIRSEARCH__.correctionFor([], '포캣몬')") == "")
    # 실제 filter 결과로도 교정이 잡히는지
    check("correction via filter", ctx.eval(
        f"__MIRSEARCH__.correctionFor(__MIRSEARCH__.filter({ej}, '포캣몬', 'ko'), '포캣몬')")
        == "포켓몬")
    fav = lambda lst, e: json.loads(ctx.eval(
        f"JSON.stringify(__MIRSEARCH__.toggleFavList({json.dumps(lst)}, "
        f"{json.dumps(e, ensure_ascii=False)}))"))
    e1 = {"slug": "pokemon", "title": "포켓몬 챔피언스", "url": "/pokemon/",
          "color": "#000", "img": "x.png", "kind": "game"}
    added = fav([], e1)
    check("fav add shape", added == [{"slug": "pokemon", "name": "포켓몬 챔피언스",
                                      "url": "/pokemon/", "color": "#000", "img": "x.png"}])
    check("fav toggle off", fav(added, e1) == [])
    many = [{"slug": f"g{i}", "name": "", "url": "", "color": "", "img": ""}
            for i in range(12)]
    capped = fav(many, e1)
    check("fav cap 12", len(capped) == 12 and capped[-1]["slug"] == "pokemon"
          and capped[0]["slug"] == "g1")
    check("fav no slug noop", fav([], {"title": "x"}) == [])
    star = ctx.eval(f"__MIRSEARCH__.favHtml({json.dumps(e1, ensure_ascii=False)}, "
                    f"'추가', '빼기', false)")
    check("favHtml game star", "data-search-fav=\"pokemon\"" in star
          and 'aria-pressed="false"' in star)
    star_on = ctx.eval(f"__MIRSEARCH__.favHtml({json.dumps(e1, ensure_ascii=False)}, "
                       f"'추가', '빼기', true)")
    check("favHtml on state", "is-on" in star_on and 'aria-pressed="true"' in star_on)
    check("favHtml non-game empty", ctx.eval(
        "__MIRSEARCH__.favHtml({kind:'tool',slug:'x',title:'도구'},'a','b',false)") == "")

    gctx = quickjs.Context()
    gctx.eval(stub.replace("querySelectorAll: function(){return [];}",
                           "querySelectorAll: function(){return {length:0};}"))
    gctx.eval(genre_js.replace(
        'if (!tabs.length || !cards.length) return;',
        'window.__NEXAGENRE__ = { shouldShowReset: shouldShowReset,'
        ' countLabel: countLabel, stateMatch: stateMatch }; return;'))
    check("stateMatch live", gctx.eval("__NEXAGENRE__.stateMatch('live','live')") is True)
    check("stateMatch mismatch",
          gctx.eval("__NEXAGENRE__.stateMatch('upcoming','live')") is False)
    check("stateMatch all", gctx.eval("__NEXAGENRE__.stateMatch('upcoming','all')") is True)
    check("reset state only",
          gctx.eval("__NEXAGENRE__.shouldShowReset('all', false, 'live')") is True)
    check("reset none",
          gctx.eval("__NEXAGENRE__.shouldShowReset('all', false, 'all')") is False)
    check("reset legacy 2args",
          gctx.eval("__NEXAGENRE__.shouldShowReset('all', false)") is False)
else:
    print("SKIP quickjs 없음")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
