#!/usr/bin/env python3
"""074-E 홈 전면 리디자인(고밀도 다크 게이밍 UI · 4섹션 · 검색 버그 수정) 오프라인 검증.

- Header + Section 1~3 (games / tools / guides) 만 남았는지
- 게임 14 · 인기 도구 6 · 최신 가이드 4 · 도구 4종(codes/calendar/my/feed) 게임 목록 제외
- 내부 관리 문구(게임 상태·데이터 연동 완료)·홍보 섹션·'게임을 바꿔도 같은 자리' 0건
- 알파벳 원형 배지 대신 16:9 썸네일(실제 webp) + 다크 그라데이션 대체 커버
- 데이터 없는 2027 출시 예정 카드(palworld-mobile·dednet)는 버튼 1개만
- 검색창: data-popular-games / data-popular-tools, 로딩·무결과 상태 상호 배타(viewState)
- 색인 URL 후보: 메타 → 스크립트 주소 기준 상대 경로 → 루트 기준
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
hub_games = site.hub_game_items()
assert len(hub_games) == 14, len(hub_games)

for lang in site.languages:
    body = site.hub_body(lang)
    check(f"{lang} 3 sections", body.count('class="nh-sec nh-') == 3)
    for sid in ("games", "tools", "guides"):
        check(f"{lang} section #{sid}", f'id="{sid}"' in body)
    for gone in ("platform", "roadmap", "today", "popular", "fresh", "quick-tools", "my-games"):
        check(f"{lang} removed #{gone}", f'id="{gone}"' not in body)
    check(f"{lang} 14 cards", body.count('class="nh-card"') == 14)
    check(f"{lang} 6 tools", body.count('class="nh-tool"') == 6)
    check(f"{lang} 4 guides", body.count('class="nh-guide"') == 4)
    for slug in builder.PLATFORM_TOOLS:
        check(f"{lang} tool {slug} not in game grid", f'data-slug="{slug}"' not in body)
    for banned in ("게임을 바꿔도 같은 자리", "데이터 연동 완료", "게임 상태", "state-chip", "cover-fallback-mark"):
        check(f"{lang} banned {banned!r}", banned not in body)
    check(f"{lang} soon badge x3", body.count('class="nh-soon"') == 3)
    for slug in ("palworld-mobile", "dednet"):
        card = re.search(r'<article class="nh-card"[^>]*data-slug="' + slug + r'".*?</article>', body, re.S)
        check(f"{lang} {slug} card", bool(card))
        if card:
            check(f"{lang} {slug} cta only",
                  'class="nh-chip"' not in card.group(0) and card.group(0).count('class="nh-cta"') == 1)
    # 모든 카드에 16:9 썸네일 슬롯 + 실제 이미지(webp)
    check(f"{lang} thumbs", body.count('class="nh-thumb"') == 14)
    check(f"{lang} webp covers", body.count("/assets/img/games/") >= 14)
    check(f"{lang} fav buttons", body.count('data-fav-toggle="') == 14)
    for tab, key in builder.HUB_CATEGORY_TABS:
        check(f"{lang} tab {tab}", f'data-genre-filter="{tab}"' in body and site.P.get(key, lang) in body)
    # 카드 내부 텍스트는 [게임명 + 칩 최대 3개] — 요약 문단·상태 줄 없음
    check(f"{lang} no card summary", "nh-card-summary" not in body and "nh-release" not in body)

# 헤더 — 56px 슬림(로고·검색창·메뉴 3·언어)
nav = site.hub_nav("ko")
check("hub nav 3 links", nav.count('class="nh-nav-link') == 3)
for href in ("/codes/", "/calendar/", "/my/"):
    check(f"hub nav href {href}", href in nav)
box = site.search_box("ko", variant="inline")
check("search box popular attrs",
      "data-popular-games=" in box and "data-popular-tools=" in box and 'class="nh-slash"' in box)
check("search box popular labels",
      site.P.get("hub.home.popular_games", "ko") in box and site.P.get("hub.home.popular_tools", "ko") in box)

search_js = (ROOT / "site" / "static" / "js" / "search.js").read_text(encoding="utf-8")
for needle in ("indexCandidates", "assets/data/search.json", "viewState", "panelVisibility",
               "data-popular-games", "data-popular-tools", "labelPopularGames"):
    check(f"search.js {needle}", needle in search_js)

genre_js = (ROOT / "site" / "static" / "js" / "genre.js").read_text(encoding="utf-8")
for needle in ('genre === "upcoming"', "favoriteFirst", "data-genre-blocks"):
    check(f"genre.js {needle}", needle in genre_js)

hub_js = (ROOT / "site" / "static" / "js" / "hub.js").read_text(encoding="utf-8")
check("hub.js markCards before early return",
      hub_js.index("markCards();") < hub_js.index("var list = document.querySelector(\"[data-fav-list]\")"))

app_js = (ROOT / "site" / "static" / "js" / "app.js").read_text(encoding="utf-8")
check("app.js theme fixed + slash focus", "data-theme-fixed" in app_js and ".nh-top [data-search-input]" in app_js)

css = (ROOT / "site" / "static" / "css" / "nexa-home-dark.css").read_text(encoding="utf-8")
# 076-A: 홈 다크 색은 nexa-chrome.css --nx-* 토큰 참조로 통일됨
for token in ("var(--nx-bg)", "var(--nx-surface)", "var(--nx-border-solid)",
              "var(--nx-text)", "var(--nx-muted)"):
    check(f"home-dark css token {token}", token in css)
for size, unit in re.findall(r"font-size\s*:\s*([0-9.]+)(px|rem)", css):
    px = float(size) * (16 if unit == "rem" else 1)
    check(f"home-dark css font floor {size}{unit}", px >= 11.5)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
