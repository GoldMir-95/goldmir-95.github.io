#!/usr/bin/env python3
"""069-A 홈/검색+SEO/신선도 오프라인 테스트 (065/066 비중복).

- 최근 업데이트 레일: 3언어 8건, 날짜 내림차순, 상대시간 라벨, 실제 updated만
- 검색: 인덱스 updated, URL 동기화/공유/스켈레톤/신선도 칩 토큰, highlight 전체 일치
- SEO: robots 미리보기, og locale alternate/image type, twitter alt,
  WebSite alternateName/dateModified, sitemap image 확장
- 069-A CSS 글자 하한 11.5px, 모바일 레일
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
    items = site.fresh_items(lang)
    check(f"{lang} fresh 8", len(items) == 8)
    check(f"{lang} fresh sorted desc",
          [i["updated"] for i in items] == sorted((i["updated"] for i in items), reverse=True))
    check(f"{lang} fresh real dates",
          all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", i["updated"]) and i["days"] >= 0 for i in items))
    body = site.hub_body(lang)
    check(f"{lang} fresh section", 'data-fresh' in body and body.count("data-fresh-slug=") == 8)
    check(f"{lang} fresh time", body.count("data-fresh-date=") == 8 and "<time" in body)
    box = site.search_box(lang, variant="inline")
    check(f"{lang} search labels", all(k in box for k in
          ("data-label-updated=", "data-label-share=", "data-label-copied=")))
    check(f"{lang} status live", 'aria-live="polite"' in box)
    graph = site.hub_jsonld(lang)["@graph"]
    website = next(n for n in graph if n.get("@type") == "WebSite")
    check(f"{lang} jsonld dateModified",
          re.fullmatch(r"\d{4}-\d{2}-\d{2}", website.get("dateModified", "")) is not None)
    check(f"{lang} jsonld alternateName",
          bool(website.get("alternateName")) if lang == "ko"
          else website.get("alternateName") == [])

idx = site.search_index()["entries"]
check("index updated coverage", sum(1 for e in idx if e.get("updated")) > 300)
check("index updated format", all(
    re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["updated"]) for e in idx if e.get("updated")))

base = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
for token in ("og:image:type", "twitter:image:alt", "{{OG_LOCALE_ALT}}",
              "{{SEARCH_UPDATED_LABEL}}", "{{SEARCH_SHARE_LABEL}}"):
    check(f"base {token}", token in base)

build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
for token in ("max-image-preview:large", "og:locale:alternate", "sitemap-image/1.1",
              "def sitemap_image", "def fresh_section"):
    check(f"build {token}", token in build_py)
check("sitemap image hub", site.sitemap_image("/ko/").endswith("og-default.png"))
check("sitemap image game", site.sitemap_image("/lol/").endswith("/og/lol.jpg"))  # 073-F 카드
check("sitemap image guide none", site.sitemap_image("/ko/guides/x/") == "")
extra = site.extra_social_meta(
    '<head><meta property="og:image" content="x.png">'
    '<meta property="og:title" content="T"></head>')
check("extra meta robots", "max-image-preview:large" in extra)
check("extra meta twitter alt", "twitter:image:alt" in extra)
check("extra meta locale alt", extra.count("og:locale:alternate") == 2)

search_js = (ROOT / "site/static/js/search.js").read_text(encoding="utf-8")
for token in ("syncUrl", "copyShareLink", "data-search-share", "quick-skeleton",
              "quick-result-updated", "popstate", "replaceState"):
    check(f"search.js {token}", token in search_js)
hub_js = (ROOT / "site/static/js/hub.js").read_text(encoding="utf-8")
check("hub.js fresh", "freshRelLabel" in hub_js and "data-fresh-date" in hub_js)

css = (ROOT / "site/static/css/style.css").read_text(encoding="utf-8")
layer = css.split("069-A 홈/검색", 1)[1]
sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)px", layer)]
check("069 css font floor", all(s >= 11.5 for s in sizes))
rems = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)rem", layer)]
check("069 css rem floor", all(s * 16 >= 11.5 for s in rems))
check("069 css rail", ".fresh-rail" in layer and "overflow-x: auto" in layer)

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
    out = ctx.eval('__MIRSEARCH__.highlight("롤 롤체 롤", "롤")')
    check("highlight all", out.count("<mark>") == 3)
    out2 = ctx.eval('__MIRSEARCH__.highlight("<롤> & 롤", "롤")')
    check("highlight escape", "<롤>" not in out2 and "&lt;<mark>롤</mark>&gt;" in out2)
    out3 = ctx.eval('__MIRSEARCH__.highlight("Genshin genshin", "genshin")')
    check("highlight case", out3.count("<mark>") == 2)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
