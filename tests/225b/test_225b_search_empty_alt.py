#!/usr/bin/env python3
"""225-B Queue4: 통합검색 0건 대안 칩 묶음.

- 0건 패널에 5대 주력 게임 인기 도구 원클릭 칩
  (/tft/, /lol/aram-augment-tier/, /arc-raiders/, /maplestory/, /wuwa/)과
  초성/부분검색 안내를 같은 렌더에서 즉시 노출(색인·인기어 유무 무관).
- 칩 터치 타깃 44px(인라인 + 기존 .quick-chip--lg CSS).
- 입력 중(input) 이벤트 미발사 불변식 유지: 대안 칩은 링크(<a>)라
  data-search-chip 이 없고 search 이벤트를 발사하지 않는다.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
search = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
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


HREFS = ["/tft/", "/lol/aram-augment-tier/", "/arc-raiders/",
         "/maplestory/", "/wuwa/"]

# --- 정적 계약: 칩 5개·안내·44px ---
for href in HREFS:
    check(f"alt chip href {href}", f'href: "{href}"' in search)
check("exactly five alt tools", search.count('href: "/') >= 5
      and "EMPTY_ALT_TOOLS" in search
      and search.split("EMPTY_ALT_TOOLS = [", 1)[1].split("];", 1)[0].count("href:") == 5)
check("ko guidance initials/partial",
      "초성(예: ㅁㅈ)이나 이름 일부만 입력해도 찾을 수 있어요." in search)
check("ko label", "인기 도구 바로가기" in search)
check("empty render shows alt immediately",
      "html += emptyAltHtml(lang);" in search
      and search.index("html += emptyAltHtml(lang);")
      < search.index("emptyFallbackTerms(popular, query, lang, cache)"))
check("alt chip inline 44px",
      "min-height:44px;min-width:44px" in search
      and 'data-empty-alt="' in search)
check("css lg chip 44px",
      "min-height: 44px" in css.split(".quick-chip--lg,", 1)[1].split("}", 1)[0])
check("alt exported", "emptyAltHtml: emptyAltHtml" in search)

# --- 이벤트 불변식: 입력 중 미발사, 대안 칩은 제출 아님 ---
input_handler = search.split('input.addEventListener("input", schedule);', 1)[0]
schedule = input_handler.split("function schedule()", 1)[1]
check("typing sends no search event",
      "submitSearchEvent" not in schedule and "submitSearch" not in schedule)
alt_fn = search.split("function emptyAltHtml(lang)", 1)[1].split("\n  function defaults", 1)[0]
check("alt chips are links not search chips",
      "data-search-chip" not in alt_fn and "<a " in alt_fn
      and "submitSearchEvent" not in alt_fn)
# 기존 0건 UI(추천어·TOP5·CTA) 델타 유지
check("existing empty UI kept",
      "quick-empty-suggest" in search and "data-empty-top5" in search
      and "SearchEmptyCtas" in search)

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
    var S = window.__MIRSEARCH__;
    console.log(JSON.stringify({
      ko: S.emptyAltHtml("ko"), en: S.emptyAltHtml("en"),
      zh: S.emptyAltHtml("zh-Hant"), tools: S.EMPTY_ALT_TOOLS.map(function(t){return t.href;})
    }));
    """
    out = subprocess.run([node, "-e", harness], capture_output=True, text=True, timeout=30)
    check("node harness runs", out.returncode == 0)
    if out.returncode == 0:
        r = json.loads(out.stdout.strip().splitlines()[-1])
        check("runtime href order", r["tools"] == HREFS)
        for href in HREFS:
            check(f"runtime ko chip {href}", f'href="{href}"' in r["ko"])
        check("runtime ko five chips", r["ko"].count("data-empty-alt=") == 5)
        check("runtime ko guidance", "초성(예: ㅁㅈ)" in r["ko"] and "이름 일부" in r["ko"])
        check("runtime ko 44px x5", r["ko"].count("min-height:44px") == 5)
        check("runtime en/zh no ko label",
              "인기 도구 바로가기" not in r["en"] and "인기 도구 바로가기" not in r["zh"]
              and r["en"].count("data-empty-alt=") == 5
              and r["zh"].count("data-empty-alt=") == 5)
else:
    print("SKIP node harness (node 없음)")

print(f"\n{passed} passed, {failed} failed")
if __name__ == "__main__":
    sys.exit(1 if failed else 0)
