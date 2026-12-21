#!/usr/bin/env python3
"""065-A 홈/검색 UX 오프라인 테스트.

- 홈 히어로 인기 검색 순위 스트립(3언어, 칩 5개, 순위 1~5)
- 검색 박스/오버레이 카테고리 필터 자리 + 라벨 데이터 속성
- search.js 순수 함수 catCounts/filterByCat/entryCat, 최근 개별 삭제, 핫 칩 바인딩
- app.js Ctrl/⌘+K, 헤더 kbd 힌트
- 065-A CSS 레이어 글자 하한 11.5px
"""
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
    check(f"{lang} hot strip", 'class="hub-hot"' in body and body.count("data-hot-term=") == 5)
    check(f"{lang} hot ranks", all(f">{n}</b>" in body for n in range(1, 6)))
    box = site.search_box(lang, variant="inline")
    check(f"{lang} filters slot", "data-search-filters" in box)
    check(f"{lang} filter labels", "data-cat-labels=" in box and "game:" in box
          and "data-label-count=" in box and "data-label-remove-recent=" in box)

base = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
check("overlay filters slot", "data-search-filters" in base and "{{SEARCH_CAT_LABELS}}" in base)
check("header kbd hint", 'class="nx-kbd"' in base)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("catCounts", "filterByCat", "entryCat", "removeRecent",
              "data-search-remove-recent", "data-hot-term", "quick-filter-chip"):
    check(f"search.js {token}", token in search_js)

app_js = (ROOT / "site/static/js/app.js").read_text(encoding="utf-8")
check("app.js ctrl/cmd+k", "ctrlKey" in app_js and "metaKey" in app_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("065-A 홈/검색 UX", 1)[1]
sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("065-A css font floor", all(s >= 11.5 for s in sizes))
rems = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("065-A css rem floor", all(s * 16 >= 11.5 for s in rems))
check("065-A css hot+filter", ".hub-hot-chip" in layer and ".quick-filter-chip.is-on" in layer)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
