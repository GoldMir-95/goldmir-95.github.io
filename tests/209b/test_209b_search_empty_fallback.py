#!/usr/bin/env python3
"""209-B 묶음 B: 검색 0건 추천 칩 원클릭 폴백 & 칩/엔터 search 이벤트 계약.

- 0건 empty state: 한국어 큐레이션 추천어(비번·루시안·ㅅㄱㅌ·실버·아크)를
  인기 검색어 앞에 합치되, 색인에 실제로 걸리는 것만 최대 5개 노출
  (추천 칩 재검색이 또 0건이 되지 않게).
- 추천/인기/홈 인기/오타 교정 칩 클릭 = Enter 제출과 같은 search 이벤트 1회.
  입력 중(input) 기록은 자사 API로 보내지 않음(205-B 계약 유지).
- 0건 칩 클릭 시 최근 검색어 저장, 칩 터치 타깃 44px.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
search = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
chrome = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


# --- 정적 계약: search.js 폴백 칩 ---
for term in ("비번", "루시안", "ㅅㄱㅌ", "실버", "아크"):
    check(f"curated term {term}", f'"{term}"' in search)
check("emptyFallbackTerms exported", "emptyFallbackTerms: emptyFallbackTerms" in search)
check("empty state uses fallback terms",
      "emptyFallbackTerms(popular, query, lang, cache)" in search
      and "fallbackTerms.map" in search and "data-empty-top5" in search)
check("197b top5 literal kept", "popular.slice(0, 5)" in search)
# 0건 칩(패널)·교정 칩 클릭 시 최근 검색어 저장
panel_handler = search.split('panel.addEventListener("click"', 1)[1]
check("empty chip saves recent", "saveRecent(term)" in panel_handler.split("runQuery(term)")[0])
check("correct chip saves recent", "saveRecent(fixed)" in search)
# 플레이스홀더 예시 순환(진입 유도) 유지 + 인기 칩 즉시 검색 핸들러 유지
check("placeholder cycle kept", "data-placeholder-examples" in search
      and "prefers-reduced-motion" in search)
check("hot term immediate search kept", "data-hot-term" in search and "box.update(term)" in search)

# --- 정적 계약: chrome.js 이벤트 코어 ---
check("chip click selector",
      '"[data-search-chip], [data-hot-term], [data-search-correct]"' in chrome)
check("chip click sends search event", "sendSearchEvent(chipTerm)" in chrome
      and "trackSearch(chipTerm)" in chrome)
check("chip event deferred past re-render", "setTimeout(sendChipSearch, 0)" in chrome)
check("single search postEvent (205b)", chrome.count('postEvent("search"') == 1)
input_handler = chrome.split('on(document, "input"', 1)[1].split('on(document, "keydown"', 1)[0]
check("typing sends no api search", "sendSearchEvent" not in input_handler
      and 'postEvent("search"' not in input_handler)
keydown_handler = chrome.split('on(document, "keydown"', 1)[1].split('document.addEventListener("submit"', 1)[0]
check("enter submit sends search", "sendSearchEvent(node.value" in keydown_handler)

# --- CSS: 0건 칩 44px ---
check("empty top5 chip 44px", ".quick-empty-top5 .quick-chip" in css
      and "min-height: 44px" in css.split(".quick-empty-top5 .quick-chip", 1)[1].split("}", 1)[0])

# --- 순수 함수 실측 (node 있을 때) ---
node = shutil.which("node")
if node:
    harness = """
    var window = globalThis;
    var document = { querySelector: function(){return null;},
      querySelectorAll: function(){return [];},
      documentElement: { getAttribute: function(){return "ko";} },
      addEventListener: function(){} };
    window.localStorage = { getItem: function(){return null;},
      setItem: function(){}, removeItem: function(){} };
    """ + search + """
    var entries = [
      {title:"루시안", keys:"롤 챔피언 lucian", kind:"character", lang:"ko", url:"/lol/lucian"},
      {title:"실버 팰리스", keys:"실팰 silver", kind:"game", lang:"ko", url:"/silver", genre:"rpg"},
      {title:"롤 증바람", keys:"lol", kind:"page", lang:"ko", url:"/lol"},
      {title:"원신", keys:"genshin", kind:"game", lang:"ko", url:"/genshin", genre:"rpg"}
    ];
    var popular = ["롤 증바람","포켓몬 상성","실버 팰리스","원신","무한대"];
    var S = window.__MIRSEARCH__;
    console.log(JSON.stringify({
      ko: S.emptyFallbackTerms(popular, "없는검색어", "ko", entries),
      excludeQuery: S.emptyFallbackTerms(popular, "실버", "ko", entries),
      en: S.emptyFallbackTerms(["LoL mayhem","Genshin Impact"], "zzz", "en", entries),
      noIndex: S.emptyFallbackTerms(popular, "없는검색어", "ko", null),
      dedup: S.emptyFallbackTerms(["루시안","원신"], "없는검색어", "ko", entries),
      emptyIndex: S.emptyFallbackTerms(popular, "없는검색어", "ko", [])
    }));
    """
    out = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=30)
    check("node harness runs", out.returncode == 0)
    if out.returncode == 0:
        r = json.loads(out.stdout.strip().splitlines()[-1])
        # 색인에 걸리는 큐레이션(루시안·실버) 먼저, 인기어로 채워 5개. 안 걸리는
        # 비번·ㅅㄱㅌ·아크·포켓몬 상성·무한대는 제외.
        check("ko fallback hit-only top5",
              r["ko"] == ["루시안", "실버", "롤 증바람", "실버 팰리스", "원신"])
        check("current query excluded", "실버" not in r["excludeQuery"])
        check("en has no ko curated", r["en"] == ["Genshin Impact"] or r["en"] == [])
        check("no index falls back to curated", r["noIndex"] == ["비번", "루시안", "ㅅㄱㅌ", "실버", "아크"])
        check("dedup curated/popular", r["dedup"].count("루시안") == 1)
        check("empty index shows no dead chips", r["emptyIndex"] == [])
else:
    print("SKIP node harness (node 없음)")

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
