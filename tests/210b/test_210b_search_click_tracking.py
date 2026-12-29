#!/usr/bin/env python3
"""210-B: 검색 결과 클릭·칩 클릭 시 /api/events/search 전송 연결 (209-A 핸드오프).

- a.quick-result 클릭: 같은 검색 박스의 검색어로 sendSearchEvent 1회
  (Enter 직후 클릭은 1500ms 중복 창이 1건으로 접음).
- window.NEXA_ANALYTICS.submitSearch 공개, search.js 칩 4경로(추천/최근 칩,
  오타 교정 칩, 0건 폴백 칩, 홈 인기 칩)가 runQuery 뒤 호출.
- 입력 중(input) 경로는 여전히 API search 를 보내지 않음.
- postEvent("search") 호출 지점은 1곳 유지.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
chrome = (ROOT / "site/static/js/chrome.js").read_text(encoding="utf-8")
search = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


# --- chrome.js: 공개 훅 + 결과 클릭 ---
check("submitSearch exposed",
      "submitSearch: function (term) { sendSearchEvent(term); }" in chrome)
result_branch = chrome.split('closest(node, "a.quick-result"', 1)[1].split(
    'closest(node, "[data-slug]"', 1)[0]
check("result click reads box-scoped input",
      'result.closest("[data-search-box]")' in result_branch
      and 'box.querySelector("[data-search-input]")' in result_branch)
check("result click sends search event",
      "sendSearchEvent(input.value)" in result_branch)
check("result click keeps search_select record",
      'record("search_select"' in result_branch)
check("dedup window kept", "SEARCH_DEDUP_MS = 1500" in chrome
      and "query === lastSearchSent.q" in chrome)
check("single search postEvent", chrome.count('postEvent("search"') == 1)
check("pii guard kept in sendSearchEvent",
      "containsPII(full)" in chrome.split("function sendSearchEvent", 1)[1][:400])

# --- search.js: 칩 4경로 ---
check("submitSearchEvent helper",
      "function submitSearchEvent(term)" in search
      and "analytics.submitSearch(term)" in search)
check("chip paths submit (4)", search.count("submitSearchEvent(term);") == 3
      and search.count("submitSearchEvent(fixed);") == 1)
for marker in ("runQuery(term);\n        submitSearchEvent(term);",
               "runQuery(fixed);\n          submitSearchEvent(fixed);",
               "box.update(term);\n      submitSearchEvent(term);"):
    check(f"submit after query: {marker.splitlines()[0].strip()}",
          marker in search)

# --- 입력 중 미기록 계약 ---
input_handler = chrome.split('on(document, "input"', 1)[1].split(
    'on(document, "keydown"', 1)[0]
check("typing sends no api search", "sendSearchEvent" not in input_handler)
check("search.js input schedule submits nothing",
      "submitSearchEvent" not in search.split("function schedule()", 1)[1].split(
          "input.addEventListener", 1)[0])

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
