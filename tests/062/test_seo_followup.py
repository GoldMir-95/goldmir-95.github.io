#!/usr/bin/env python3
"""062-B 검색 유입 후속 오프라인 테스트 (빌드 산출물 없이 단위 검증).

- FAQPage JSON-LD 만 있고 화면 Q&A 가 없던 허브 6곳: 같은 문장이 화면에도 렌더링
- sitemap lastmod: 전 페이지 빌드 날짜가 아니라 실제 갱신일
- 가이드 관련 글/목록: 독립 허브(실버 팰리스) 가이드도 같은 게임끼리 묶임
- 관련 링크 앵커: '원신 공략 허브'처럼 검색어에 가깝게, 쿠폰은 '리딤 코드 센터'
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

# 1) 원본에 FAQPage 가 있는 허브는 전부 화면에도 같은 Q&A 가 있어야 한다
faq_hubs = []
for slug in builder.EXTRA_APPS:
    src = (ROOT / "site" / "extra" / slug / "index.html").read_text(encoding="utf-8")
    if '"FAQPage"' not in src:
        continue
    faq_hubs.append(slug)
    extracted = site.extra_faq_from_jsonld(src)
    check(f"{slug} faq extracted 3+", len(extracted) >= 3)
    out = site.extra_seo_inject(src, slug, "ko")
    body = re.sub(r'<script type="application/ld\+json">.*?</script>', "", out, flags=re.S)
    check(f"{slug} faq visible == jsonld",
          all(i["q"] in body and i["a"] in body for i in extracted))
    check(f"{slug} faqpage not duplicated", out.count('"FAQPage"') == src.count('"FAQPage"'))
    check(f"{slug} inject idempotent", site.extra_seo_inject(out, slug, "ko") == out)
check("faq hubs are the known six",
      sorted(faq_hubs) == ["calendar", "codes", "genshin", "silver-palace", "starrail", "wuwa"])

# FAQPage 없는 허브는 061-A 동작 유지 (seo-related FAQ + JSON-LD 1개)
lol_src = (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8")
lol_out = site.extra_seo_inject(lol_src, "lol", "ko")
check("lol faq added once", lol_out.count('"FAQPage"') == 1 and "자주 묻는 질문" in lol_out)

# 2) 앵커 텍스트
genshin_links = dict(site.extra_seo_links("genshin", "ko"))
check("genshin -> codes anchor", genshin_links.get("/codes/") == "리딤 코드 센터")
codes_links = dict(site.extra_seo_links("codes", "ko"))
check("codes -> genshin anchor", codes_links.get("/genshin/") == "원신 공략 허브")
check("codes -> silver anchor", codes_links.get("/silver-palace/") == "실버 팰리스 공략 허브")
check("platform anchor unchanged",
      dict(site.extra_seo_links("lol", "ko")).get("/calendar/") == "게임 캘린더")

# 3) 가이드 묶음
silver = [g for g in site.guides if g.slug.startswith("silver-palace-")]
check("silver guides grouped", len(silver) >= 10
      and all(site.guide_game_slug(g) == "silver-palace" for g in silver))
rel = site.related_guides(silver[0])
check("silver related only silver",
      len(rel) == 3 and all(g.slug.startswith("silver-palace-") for g in rel))
ananta = next(g for g in site.guides if g.game == "ananta")
check("ananta related only ananta",
      all(g.game == "ananta" for g in site.related_guides(ananta)))
index = site.guide_index_body("ko")
check("guide index silver hub + count",
      f'href="/silver-palace/"' in index and f"<span>{len(silver)}</span>" in index)
check("guide index no zero-count games", "<span>0</span>" not in index)
check("guide index codes anchor", ">리딤 코드 센터<" in index)

# 4) sitemap lastmod = 실제 갱신일
check("lastmod picks latest", site._lastmod("2026-12-15", "2026-12-20") == "2026-12-20")
check("lastmod future capped", site._lastmod("2999-01-01") == site.build_date)
check("lastmod empty fallback", site._lastmod("", "x") == site.build_date)
groups = site.url_groups()
guide_mods = {g.updated_at for g in site.guides}
check("url_groups carry lastmod", all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", m) for _, m in groups))
check("guide lastmod from updated_at",
      any(m in guide_mods for urls, m in groups
          if any("/guides/" in u and not u.endswith("/guides/") for u in urls.values())))
check("not all lastmod == build_date",
      any(m != site.build_date for _, m in groups) or site.build_date in guide_mods)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
