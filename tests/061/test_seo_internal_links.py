#!/usr/bin/env python3
"""061-A SEO 내부링크·FAQ 오프라인 테스트 (빌드 산출물 없이 단위 검증)."""
import json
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
seo = json.loads((ROOT / "data/seo-related.json").read_text(encoding="utf-8"))

# 모든 독립 허브에 관련 링크가 있고, 자기 자신·외부 링크는 없다
for slug in builder.EXTRA_APPS:
    links = site.extra_seo_links(slug, "ko")
    hrefs = [h for h, _ in links]
    check(f"{slug} related 3+", len(links) >= 3)
    check(f"{slug} no self/external",
          f"/{slug}/" not in hrefs and all(h.startswith("/") for h in hrefs))
    check(f"{slug} guides link", "/ko/guides/" in hrefs)

# 쿠폰 있는 게임만 codes 링크, codes 허브는 각 게임 허브로 역링크
for slug in seo["codes_for"]:
    check(f"{slug} -> codes",
          "/codes/" in [h for h, _ in site.extra_seo_links(slug, "ko")])
check("lol no codes link",
      "/codes/" not in [h for h, _ in site.extra_seo_links("lol", "ko")])
codes_hrefs = [h for h, _ in site.extra_seo_links("codes", "ko")]
check("codes -> game hubs",
      all(f"/{s}/" in codes_hrefs for s in seo["codes_for"]))

# FAQ: 자료 있는 허브만, 화면 문장 = JSON-LD 문장, 기존 FAQPage 있으면 중복 금지
for slug, faq in seo["faq"].items():
    block = site.extra_seo_block(slug, "ko", has_faq=False)
    check(f"{slug} faq visible", all(i["q"] in block and i["a"] in block for i in faq))
    payload = json.loads(site.extra_seo_faq_jsonld(slug).split(">", 1)[1].rsplit("<", 1)[0])
    check(f"{slug} faq jsonld matches",
          [e["name"] for e in payload["mainEntity"]] == [i["q"] for i in faq])
    check(f"{slug} faq suppressed when existing",
          seo["faq_title"] not in site.extra_seo_block(slug, "ko", has_faq=True))

html = "<html><head><title>t</title></head><body><footer>f</footer></body></html>"
once = site.extra_seo_inject(html, "lol", "ko")
check("inject adds related+faqpage",
      'data-seo-related="lol"' in once and once.count('"FAQPage"') == 1)
check("inject idempotent", site.extra_seo_inject(once, "lol", "ko") == once)
existing = html.replace("</head>", '<script type="application/ld+json">'
                        '{"@type":"FAQPage"}</script></head>')
injected = site.extra_seo_inject(existing, "lol", "ko")
check("no duplicate FAQPage", injected.count('"FAQPage"') == 1
      and 'data-seo-related="lol"' in injected)

# 가이드: 화면 FAQ 가 JSON-LD 에도 있고, 실버 가이드에서 허브·쿠폰 링크가 붙는다
guide = next(g for g in site.guides if g.slug.startswith("silver-palace-"))
graph = site.guide_jsonld(guide, "ko")["@graph"]
faq_ld = [n for n in graph if n["@type"] == "FAQPage"]
check("guide FAQPage jsonld", len(faq_ld) == 1
      and len(faq_ld[0]["mainEntity"]) == len(guide.faq))
body = site.guide_body(guide, "ko")
check("guide -> silver hub + codes",
      'href="/silver-palace/"' in body and 'href="/codes/"' in body)
check("guide index -> codes/calendar/feed",
      all(f'href="/{a}/"' in site.guide_index_body("ko")
          for a in ("codes", "calendar", "feed")))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
