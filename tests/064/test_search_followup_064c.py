#!/usr/bin/env python3
"""064-C 검색 유입 후속 오프라인 테스트.

- 홈: 화면 FAQ = FAQPage JSON-LD 같은 문장, ItemList 가 전체 타이틀(14) 포함
- 게임 홈: 패널 FAQ(아난타·GTA 6) JSON-LD, 출시 전 게임 FAQ 화면+JSON-LD
- 게임 홈·모듈 끝 관련 내부링크(다른 게임 공략 허브·가이드 목록)
"""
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


def faq_nodes(graph):
    return [n for n in graph if n.get("@type") == "FAQPage"]


# 홈 FAQ + ItemList
for lang in site.languages:
    faq = site.hub_faq(lang)
    check(f"{lang} hub faq 3", len(faq) == 3 and all(i["q"] and i["a"] for i in faq))
    body = site.hub_body(lang)
    check(f"{lang} hub faq visible", "data-seo-faq" in body
          and all(builder.esc(i["q"]) in body and builder.esc(i["a"]) in body
                  for i in faq))
    graph = site.hub_jsonld(lang)["@graph"]
    nodes = faq_nodes(graph)
    check(f"{lang} hub faq jsonld matches", len(nodes) == 1
          and [e["name"] for e in nodes[0]["mainEntity"]] == [i["q"] for i in faq]
          and [e["acceptedAnswer"]["text"] for e in nodes[0]["mainEntity"]]
          == [i["a"] for i in faq])
    item_list = [n for n in graph if n.get("@type") == "ItemList"][0]
    urls = [e["url"] for e in item_list["itemListElement"]]
    check(f"{lang} hub itemlist all titles",
          item_list["numberOfItems"] == len(urls) == 14
          and len(set(urls)) == 14
          and not any(u.endswith(("/codes/", "/calendar/", "/my/", "/feed/"))
                      for u in urls))

# 게임 홈 FAQ (액티브=패널, 출시 전=메타 조합) + 관련 링크
for game in site.games:
    for lang in site.languages:
        faq = site.game_faq(game, lang)
        check(f"{lang} {game.slug} faq present",
              len(faq) >= 3 and all(i["q"] and i["a"] for i in faq))
        graph = site.game_jsonld(game, lang, "home")["@graph"]
        nodes = faq_nodes(graph)
        check(f"{lang} {game.slug} faq jsonld matches", len(nodes) == 1
              and [e["name"] for e in nodes[0]["mainEntity"]]
              == [i["q"] for i in faq])
        body = (site.game_home_body(game, lang) if game.status == "active"
                else site.upcoming_body(game, lang))
        check(f"{lang} {game.slug} faq visible",
              all(builder.esc(i["q"]) in body for i in faq))
        check(f"{lang} {game.slug} related links",
              f'data-seo-related-game="{game.slug}"' in body
              and site.static_url(lang, "guides") in body
              and all(site.url(lang, o, "home") in body
                      for o in site.games if o.slug != game.slug))
    # 모듈 페이지는 FAQ 중복 없이 관련 링크만
    for module in ("characters", "calculator", "map"):
        if module in game.modules:
            graph = site.game_jsonld(game, "ko", module)["@graph"]
            check(f"ko {game.slug} {module} no dup faq", not faq_nodes(graph))
            section = site.game_related_section(game, "ko", module)
            check(f"ko {game.slug} {module} related siblings",
                  site.url("ko", game, "home") in section
                  and "공략 허브" in section)

# 출시 전 FAQ 답은 확인된 메타에서만 (플랫폼·개발사 포함, 날짜 단정 없음)
for slug in ("dednet", "palworld-mobile"):
    game = site.by_slug[slug]
    faq = site.game_faq(game, "ko")
    joined = " ".join(i["a"] for i in faq)
    check(f"{slug} faq from meta",
          game.meta["developer"] in joined
          and all(p["label"] in joined for p in game.meta["platforms"]))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
