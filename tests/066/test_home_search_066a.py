#!/usr/bin/env python3
"""066-A 홈/검색 UX 오프라인 테스트.

- 빠른 이동 액션 5종(3언어, 인라인+오버레이 data-actions)
- 검색 인덱스 slug(개인화 랭킹 재료), search.js 순수 함수
  parseActions/matchActions/slugSet + filter 개인화 보너스·mine 표시
- Alt+숫자·Home/End/PageUp·Down, 키보드 힌트, 모바일 하단 검색 필
- 066-A CSS 레이어 글자 하한 11.5px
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
    check(f"{lang} sticky search", "data-sticky-search" in body and "hub-sticky-search" in body)
    box = site.search_box(lang, variant="inline")
    check(f"{lang} actions attr", "data-actions=" in box and box.count("/codes/") >= 1)
    actions = site.search_actions(lang).split("|")
    check(f"{lang} actions 5", len(actions) == 5 and all(a.count("~") == 3 for a in actions))
    check(f"{lang} keys hint", "quick-search-keys" in box)
    check(f"{lang} action cat label", "action:" in box)

base = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
check("overlay actions", 'data-actions="{{SEARCH_ACTIONS}}"' in base)
check("overlay keys hint", "{{SEARCH_KEYS_HINT}}" in base)

idx = site.search_index()["entries"]
check("index slugs", sum(1 for e in idx if e.get("slug")) > 200)
check("index game slug", any(e.get("slug") == "lol" for e in idx))

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("parseActions", "matchActions", "slugSet", "personalBoost",
              "quick-result-mine", "is-action", "PageDown", "PageUp",
              '"Home"', '"End"', "altKey", "pointerenter"):
    check(f"search.js {token}", token in search_js)

app_js = (ROOT / "site/static/js/app.js").read_text(encoding="utf-8")
check("app.js sticky toggle", "data-sticky-search" in app_js and "innerWidth <= 760" in app_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("066-A 홈/검색 UX", 1)[1]
sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("066-A css font floor", all(s >= 11.5 for s in sizes))
rems = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("066-A css rem floor", all(s * 16 >= 11.5 for s in rems))
check("066-A css sticky+action", ".hub-sticky-search" in layer and ".quick-result.is-action" in layer)

# 순수 함수 동작 — quickjs 있으면 실행, 없으면 건너뜀(표시)
try:
    import quickjs
except ImportError:
    print("SKIP quickjs 없음 — 순수 함수 실행 생략")
else:
    prelude = """
    var window = this;
    var document = {
      querySelector: function(){ return null; },
      querySelectorAll: function(){ return []; },
      documentElement: { getAttribute: function(){ return "ko"; } },
      addEventListener: function(){}
    };
    var location = { search: "" };
    """
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(search_js)
    raw = "쿠폰 센터~공식 코드~/codes/~쿠폰 코드 codes|게임 일정~패치~/calendar/~일정 패치"
    out = json.loads(ctx.eval(
        f'JSON.stringify(__MIRSEARCH__.matchActions('
        f'__MIRSEARCH__.parseActions({json.dumps(raw, ensure_ascii=False)}, "빠른 이동"), "쿠폰"))'))
    check("matchActions intent", len(out) == 1 and out[0]["url"] == "/codes/")
    out_all = json.loads(ctx.eval(
        f'JSON.stringify(__MIRSEARCH__.matchActions('
        f'__MIRSEARCH__.parseActions({json.dumps(raw, ensure_ascii=False)}, "빠른 이동"), ""))'))
    check("matchActions empty all", len(out_all) == 2)

    entries = [
        {"kind": "game", "cat": "game", "slug": "genshin", "lang": "ko",
         "title": "원신", "sub": "", "url": "/genshin/", "badge": "게임", "keys": "원신 genshin"},
        {"kind": "game", "cat": "game", "slug": "wuwa", "lang": "ko",
         "title": "명조", "sub": "", "url": "/wuwa/", "badge": "게임", "keys": "명조 원신 wuwa"},
    ]
    ctx.eval(f"var entries = {json.dumps(entries, ensure_ascii=False)};")
    plain = json.loads(ctx.eval('JSON.stringify(__MIRSEARCH__.filter(entries, "원신", "ko"))'))
    check("filter exact first", plain and plain[0]["slug"] == "genshin")
    personal = json.loads(ctx.eval(
        'JSON.stringify(__MIRSEARCH__.filter(entries, "원신", "ko",'
        ' {fav: __MIRSEARCH__.slugSet([{slug:"wuwa"}]), visited: {}}))'))
    check("personal mine mark", any(e.get("mine") for e in personal if e["slug"] == "wuwa"))
    check("personal keeps exact tier", personal[0]["slug"] == "genshin")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
