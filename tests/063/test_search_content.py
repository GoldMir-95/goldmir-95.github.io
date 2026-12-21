#!/usr/bin/env python3
"""063-A 검색 유입 콘텐츠 오프라인 테스트 (빌드 산출물 없이 단위 검증).

- 가이드 목록: SEO 제목 키·화면 FAQ = FAQPage JSON-LD 같은 문장
- 가이드 카드 요약은 짧게(110자), 관련 글은 공통 태그 많은 순
- 실버 가이드: 글 끝 허브·쿠폰 내부링크 + JSON-LD about/keywords
- 독립 허브 FAQ 4개(검색 의도 질문 포함), 가이드 앵커는 '게임 공략 가이드'
"""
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

# 가이드 목록 제목·FAQ
for lang in site.languages:
    check(f"{lang} guides meta title", bool(site.P.get("meta.guides.title", lang)))
    faq = site.guide_index_faq(lang)
    check(f"{lang} guide index faq 3", len(faq) == 3
          and all(i["q"] and i["a"] for i in faq))
    body = site.guide_index_body(lang)
    check(f"{lang} guide index faq visible",
          all(i["q"] in body and i["a"] in body for i in faq))
    graph = site.guide_index_jsonld(lang)["@graph"]
    faq_ld = [n for n in graph if n["@type"] == "FAQPage"]
    check(f"{lang} guide index faq jsonld matches",
          len(faq_ld) == 1
          and [e["name"] for e in faq_ld[0]["mainEntity"]] == [i["q"] for i in faq])
check("guide index no dev note", "data/guides" not in site.guide_index_body("ko"))

# 카드 요약 짧게 + 관련 글 태그 순
for guide in site.guides:
    card = site.guide_card(guide, "ko")
    summary = card.split('guide-card-summary">', 1)[1].split("</p>", 1)[0]
    check(f"{guide.slug} card summary short", len(summary) <= 115)
silver = [g for g in site.guides if g.slug.startswith("silver-palace-")]
for guide in silver:
    rel = site.related_guides(guide)
    scores = [len(set(guide.tags) & set(g.tags)) for g in rel]
    check(f"{guide.slug} related tag order",
          len(rel) == 3 and scores == sorted(scores, reverse=True)
          and all(g.slug.startswith("silver-palace-") for g in rel))

# 실버 가이드 글 끝 내부링크 + JSON-LD about/keywords
body = site.guide_body(silver[0], "ko")
check("guide end hub anchor", 'href="/silver-palace/">실버 팰리스 공략 허브<' in body)
check("guide end codes anchor", 'href="/codes/">리딤 코드 센터<' in body)
article = site.guide_jsonld(silver[0], "ko")["@graph"][0]
check("guide jsonld about silver",
      article.get("about", {}).get("name") == site.app_label("silver-palace", "ko")
      and article["about"]["url"].endswith("/silver-palace/"))
check("guide jsonld keywords", bool(article.get("keywords")))

# 허브 FAQ 4개 + 가이드 앵커
seo = json.loads((ROOT / "data/seo-related.json").read_text(encoding="utf-8"))
for slug, faq in seo["faq"].items():
    check(f"{slug} faq 4", len(faq) == 4)
    block = site.extra_seo_block(slug, "ko", has_faq=False)
    check(f"{slug} faq visible", all(i["q"] in block and i["a"] in block for i in faq))
check("guides anchor", dict(site.extra_seo_links("lol", "ko")).get("/ko/guides/")
      == "게임 공략 가이드")

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
