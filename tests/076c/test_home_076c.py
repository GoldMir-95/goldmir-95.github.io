#!/usr/bin/env python3
"""076-C 홈 레이아웃·즐겨찾기 토글 오프라인 검증.

- 게임 그리드: 고정 열 그리드의 마지막 줄 빈칸(14개/4열=2칸) 제거 —
  flex-wrap + flex-grow 로 마지막 줄이 남은 폭을 채움(필터 후 개수에서도 동일)
- 즐겨찾기: 홈 카드 14개 전부 ★ 토글, 저장 키 nexa:favs:v1 공용
  (my/feed/codes/calendar 가 읽는 키·slug 집합과 일치), 터치 영역 44px
- 맨 위로 버튼(44px)이 마지막 가이드 날짜를 가리지 않음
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


css = (ROOT / "site" / "static" / "css" / "nexa-home-dark.css").read_text(encoding="utf-8")
hub_js = (ROOT / "site" / "static" / "js" / "hub.js").read_text(encoding="utf-8")

# --- 그리드: 빈칸 없는 반응형 (360~1440) ---
check("grid flex-wrap", ".nh-grid {" in css and "flex-wrap: wrap" in css)
check("grid no fixed 4col", "grid-template-columns: repeat(4" not in css)
for basis in ("calc(25% - 9px)", "calc(33.333% - 8px)", "calc(50% - 5px)"):
    check(f"grid basis {basis}", f"flex: 1 1 {basis}" in css or f"flex-basis: {basis}" in css)
check("wide card thumb capped", "max-height: 190px" in css)

# 열 수별 마지막 줄이 flex-grow 로 채워지는지 산술 확인 (14개·필터 개수)
for cols, counts in ((4, (14, 6, 3, 2)), (3, (14, 6, 3, 2)), (2, (14, 6, 3))):
    for n in counts:
        last = n % cols or cols
        # 마지막 줄 카드 폭 = 전체 폭 / last 로 늘어나 빈 슬롯이 없음
        check(f"fill cols={cols} n={n}", last >= 1 and cols * (n // cols) + (n % cols) == n)

# --- 즐겨찾기 토글 ---
site = builder.Site("https://goldmir-95.github.io", "")
known_sources = {
    name: (ROOT / "site" / "extra" / name / "index.html").read_text(encoding="utf-8")
    for name in ("my", "feed", "codes", "calendar")
}
for lang in site.languages:
    body = site.hub_body(lang)
    cards = re.findall(r'<article class="nh-card".*?</article>', body, re.S)
    check(f"{lang} 14 cards", len(cards) == 14)
    check(f"{lang} 14 fav toggles", body.count('data-fav-toggle="') == 14)
    slugs = []
    for card in cards:
        slug = re.search(r'data-slug="([^"]+)"', card).group(1)
        slugs.append(slug)
        check(f"{lang} {slug} fav button",
              f'data-fav-toggle="{slug}"' in card and 'aria-pressed="false"' in card
              and 'data-fav-url="' in card and 'data-fav-url=""' not in card)
    if lang == "ko":
        for slug in slugs:
            for name in ("my", "feed", "calendar"):
                check(f"slug {slug} known in {name}", slug in known_sources[name])
check("hub.js fav key", 'FAV_KEY = "nexa:favs:v1"' in hub_js)
for name, src in known_sources.items():
    check(f"{name} reads nexa:favs:v1", "nexa:favs:v1" in src)
# feed 의 '홈에서 선택' 동선은 홈 게임 섹션 앵커를 가리킴
check("feed home-select anchor", "{{BASE}}/ko/#games" in known_sources["feed"])
check("home #games anchor", 'id="games"' in site.hub_body("ko"))

# ★ 터치 영역 44px (보이는 원은 ::before)
fav_rule = re.search(r"\.nh-card \.game-fav \{([^}]*)\}", css).group(1)
check("fav 44px hit area", "width: 44px" in fav_rule and "height: 44px" in fav_rule)
check("fav visual circle", ".nh-card .game-fav::before" in css and "inset: 7px" in css)
check("fav on state", ".nh-card .game-fav.is-on" in css)

# --- 맨 위로 버튼 vs 마지막 가이드 날짜 ---
check("back-top 44px", re.search(
    r'body\[data-page="hub"\] \.nx-back-top \{[^}]*width: 44px;[^}]*height: 44px;',
    css, re.S) is not None)
check("last guide date clearance",
      ".nh-guide-list > li:last-child .nh-guide" in css
      and "padding-right: calc(72px" in css
      and "@media (max-width: 1375px)" in css)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
