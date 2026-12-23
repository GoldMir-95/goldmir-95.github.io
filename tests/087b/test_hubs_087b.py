#!/usr/bin/env python3
"""087-B /tft/ · /lol/ 허브 2중 탭·필터벽 대수술 — 정적 검증 (빌드 후 실행).

084-B 감사 P1 (tft 16/40 · lol 17/40) 후속:
- /lol/  : 상단 nx-tabbar와 겹치던 nav.b073-nav(빠른 이동 12알약) 제거 → 2중 탭 해소,
           패치·모드 3중 중복 정리(헤더 chip·eyebrow·cp-sum), 필터 알약 벽 →
           모바일 1줄 가로 스크롤(filter-scroll), 흐름 스텝 1줄 압축.
- /tft/  : 제목 어색 줄바꿈 해소(h1 두 줄 의도 분리), lede와 #tft-sum 2중 요약 통합 +
           초기 HTML 9종 → 11종 정합, nav.b073-nav 제거(맨 아래 카드의 바로가기 줄로 이동),
           #strip-decks 5→3(모바일 3열 그리드), 특성 21개 알약 → 접힌 필터(trait-fold),
           덱 도구줄 2줄 압축(deck-chipscroll · #deck-count 카드 헤더로), 보조 도구 3개를
           티어표 아래로 이동, 헤더 우측 공식 패치 노트 알약 → eyebrow 텍스트 링크,
           패치 19.2 반복 제거.
- 보존  : 기존 JS 기능·id·073-B 마커·44px 터치 타깃·CSS 글자 하한(11.5px).
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"

passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {detail}")


lol = (SITE / "extra/lol/index.html").read_text(encoding="utf-8")
tft = (SITE / "extra/tft/index.html").read_text(encoding="utf-8")


def css_087b(src: str) -> str:
    i = src.index("087-B")
    return src[i:src.index("</style>", i)]


def floor(src: str) -> float:
    sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)px", css_087b(src))]
    return min(sizes) if sizes else 0.0


# ================================================================== 1. LoL — 2중 탭 해소
check("lol: nav.b073-nav 마크업 제거(2차 빠른이동 바 없음)", '<nav class="b073-nav"' not in lol)
check("lol: role=tablist 탭 바 1개", lol.count('role="tablist"') == 1 and lol.count('class="nx-tab" role="tab"') == 6)
check("lol: 탭 6개 유지(증바람·협곡·전체 챔피언·증강 도감·LCK·초보 가이드)",
      all(f'id="tab-{t}"' in lol for t in ("mayhem", "solo", "roster", "augments", "lck", "guide")))
check("lol: 073-B quick-nav 마커는 3단계 흐름 카드로 이동",
      'data-068d="flow" data-073b="quick-nav"' in lol)
check("lol: 073-B core-reverse 마커 유지", 'data-073b="core-reverse"' in lol)
check("lol: 교차 링크(롤토체스) 푸터에 유지", 'href="{{BASE}}/tft/"' in lol)

# ================================================================== 2. LoL — 패치·모드 중복 정리
check("lol: 헤더 hero-mode-chip 제거", 'id="hero-mode-chip"' not in lol)
check("lol: eyebrow 한 곳만 — '증바람 ARAM MAYHEM · 패치 26.24'",
      '<p class="eyebrow" id="hero-eyebrow">증바람 ARAM MAYHEM · 패치 26.24</p>' in lol)
check("lol: eyebrow 알약 테두리 제거(조용한 라벨 CSS)",
      'html[data-nxs-game="lol"] #hero-eyebrow {' in lol
      and "display: inline-block; padding: 0; border: 0; border-radius: 0; background: none;" in lol)
check("lol: cp-sum 패치 문구 제거", '<b id="kpi-augs">83</b>종</p>' in lol
      and '<b id="kpi-augs">83</b>종 · 패치 <b>26.24</b>' not in lol)
check("lol: TAB_HERO eyebrow '리그 오브 레전드 ·' 접두 제거",
      lol.count("eyebrow: '리그 오브 레전드 · ") == 0
      and "eyebrow: '증바람 ARAM MAYHEM · 패치 ' + PATCH" in lol)
check("lol: 탭바 메타 확인 시각 1곳 유지", "KR · 2026-12-15 확인" in lol)

# ================================================================== 3. LoL — 필터벽·첫 화면 압축
check("lol: filter-scroll 래퍼 + filter-meta 래퍼",
      '<div class="filter-scroll">' in lol and '<div class="filter-meta">' in lol)
check("lol: 필터 id 전부 유지",
      all(f'id="{i}"' in lol for i in ("role-filters", "tier-filters", "sort-chips", "filter-count", "filter-reset")))
check("lol: 데스크톱은 display:contents(기존 배치 유지)",
      "html[data-nxs-game=\"lol\"] .filter-bar .filter-scroll," in lol
      and "html[data-nxs-game=\"lol\"] .filter-bar .filter-meta { display: contents; }" in lol)
check("lol: 모바일 필터 칩 1줄 가로 스크롤 CSS",
      "flex-wrap: nowrap; align-items: center; gap: 5px;" in lol
      and "overflow-x: auto; scrollbar-width: none;" in lol
      and "html[data-nxs-game=\"lol\"] .filter-bar .chip { flex: none; white-space: nowrap; }" in lol)
check("lol: 흐름 스텝 모바일 1줄 가로 스크롤 CSS",
      "html[data-nxs-game=\"lol\"] .d068-steps {" in lol
      and "html[data-nxs-game=\"lol\"] .d068-step { flex: 0 0 auto; gap: 7px; padding: 6px 10px; }" in lol)
check("lol: 흐름 스텝 3개 id 유지",
      all(f'id="d068-step-{s}"' in lol for s in ("pick", "build", "team")))

# ================================================================== 4. LoL — 보존·접근성
check("lol: 44px 터치 타깃 유지(.chip/.nx-tab/.cp-item/.d068-step/.btn)",
      ".chip { min-height: 44px;" in lol and ".nx-tab { min-height: 44px;" in lol
      and ".cp-item { width: 44px; height: 44px; }" in lol
      and ".d068-step{flex:1 1 180px;min-width:0;min-height:44px;" in lol
      and ".btn, .btn-mini { min-height: 44px; }" in lol)
check("lol: 087-B CSS 글자 하한 11.5px", floor(lol) >= 11.5, f"min={floor(lol)}")
check("lol: 필터 그룹 aria-label 유지(역할군·티어 필터)", "역할군·티어 필터" in lol)
check("lol: 전체 챔피언 목록 마커 유지", 'data-074b="all-champs"' in lol and 'id="b074-all-grid"' in lol)
check("lol: 핵심 JS 함수 유지(renderFilters/renderChampGrid/setTab/pickChamp/openModal)",
      all(f"function {fn}(" in lol for fn in ("renderFilters", "renderChampGrid", "setTab", "pickChamp", "openModal", "resetFilters")))

# ================================================================== 5. TFT — 제목·요약
check("tft: h1 두 줄 의도 분리 — em 안에 '· 아이템 조합' 없음",
      "<h1>롤토체스 <em>19.2 메타 덱 티어표</em> <span class=\"tft-h1-line\">아이템 조합</span></h1>" in tft
      and "19.2 메타 덱 티어표 · 아이템 조합</em>" not in tft)
check("tft: h1 둘째 줄 block·gold CSS", ".tft-h1-line { display: block; color: var(--gold-2); }" in tft)
check("tft: #tft-sum 이 lede 한 문장(중복 요약 제거)",
      '<p class="nx-lede" id="tft-sum">' in tft and tft.count('class="nx-lede"') == 1
      and 'class="nx-sum"' not in tft)
sum_html = re.search(r'<p class="nx-lede" id="tft-sum">(.*?)</p>', tft, re.S).group(1)
check("tft: #tft-sum 초기 HTML 실제 11종·36종·20종",
      "<b>11</b>종" in sum_html and "<b>36</b>종" in sum_html and "<b>20</b>종" in sum_html)
check("tft: #tft-sum 초기 HTML '9종'·'집계 19.1' 없음",
      "<b>9</b>종" not in sum_html and "19.1" not in sum_html and "패치 <b>19.2</b>" not in sum_html)
check("tft: renderHero 요약이 같은 문장으로 갱신(패치 번호 반복 제거)",
      "sum.innerHTML = '메타 덱 <b>' + D.decks.length" in tft
      and "티어·운영·특성으로 좁히고 최대 3덱까지 나란히 비교하세요.'" in tft
      and "D.patch.sampleVersion" not in tft[tft.index("function renderHero()"):tft.index("function renderRailTop()")])

# ================================================================== 6. TFT — 2차 네비·가로 스크롤·알약벽
check("tft: nav.b073-nav 마크업 제거", '<nav class="b073-nav"' not in tft)
check("tft: 073-B quick-nav 마커 → '덱 고르는 순서' 카드의 바로가기 줄(tft-jump)",
      'class="tft-jump" data-073b="quick-nav"' in tft
      and tft.index('id="b073-anchor-order"') < tft.index('class="tft-jump"'))
check("tft: b073Jump 대상 전부 존재",
      all(f'id="{j}"' in tft for j in re.findall(r"b073Jump\('([^']+)'\)", tft)))
check("tft: strip-decks 5→3 (renderHero slice(0, 3))",
      "}).slice(0, 3);" in tft[tft.index("function renderHero()"):tft.index("function renderRailTop()")])
check("tft: strip-decks 모바일 3열 그리드 CSS(가로 스크롤 없음)",
      "html[data-nxs-game=\"tft\"] #strip-decks { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }" in tft)
check("tft: 특성 21개 알약 벽 → trait-fold(details) 접힘",
      '<details class="trait-fold" id="trait-fold">' in tft
      and '<div class="deck-filters" id="trait-filters"' in tft
      and tft.index('id="trait-fold"') < tft.index('id="trait-filters"'))
check("tft: trait-fold summary 현재 특성·개수 갱신(renderTraits)",
      "document.getElementById('trait-fold-cur')" in tft and "state.trait === '전체' ? '전체' : state.trait" in tft)
check("tft: trait-fold 44px summary · 펼치면 1줄 가로 스크롤",
      "min-height: 44px; padding: 4px 16px;" in tft
      and "html[data-nxs-game=\"tft\"] .trait-fold .deck-filters {" in tft
      and "flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none;" in tft)
check("tft: 덱 도구줄 deck-chipscroll 래퍼(tier+tempo 한 줄 스크롤)",
      '<div class="deck-chipscroll">' in tft
      and tft.index('class="deck-chipscroll"') < tft.index('id="tier-filters"')
      and tft.index('id="tier-filters"') < tft.index('id="tempo-filters"')
      and tft.index('id="tempo-filters"') < tft.index('</div>', tft.index('id="tempo-filters"')))
check("tft: #deck-count 카드 헤더로 이동", 
      tft.index('id="b073-anchor-decks"') < tft.index('id="deck-count"') < tft.index('class="deck-toolbar"'))
check("tft: 보조 도구 3개(b070/b071/b072)는 티어표(#deck-rows) 아래로",
      tft.index('id="deck-rows"') < tft.index('id="b070-contest"')
      and tft.index('id="b070-contest"') < tft.index('id="b071-units"')
      and tft.index('id="b071-units"') < tft.index('id="b072-pivot"'))
check("tft: 기존 필터 id·마커 보존",
      all(m in tft for m in ('id="deck-q"', 'id="tier-filters"', 'id="tempo-filters"', 'id="deck-sort"',
                             'id="deck-reset"', 'id="deck-compare"', 'data-070b="contest"',
                             'data-071b="unit-match"', 'data-072b="pivot"', 'data-073b="deck-style"')))

# ================================================================== 7. TFT — 헤더 정리·패치 19.2 반복 제거
header_utils = tft[tft.index('<div class="nx-utils">'):tft.index('</header>')]
check("tft: 헤더 우측 공식 패치 노트 알약 제거", "공식 패치 노트" not in header_utils and "nx-chip--data" not in header_utils)
check("tft: eyebrow 줄에 공식 패치 노트 텍스트 링크",
      '<p class="nx-eyebrow">TFT SET 19 · PRISMATIC TOUR <a class="tft-patch-link"' in tft
      and "https://teamfighttactics.leagueoflegends.com/ko-kr/news/game-updates/" in tft)
meta = re.search(r'class="nx-tabbar-meta[^"]*">([^<]*)<', tft).group(1)
check("tft: 탭바 메타 19.2 제거(지역·확인일만)", meta == "KR · 2026-12-20 확인", meta)
tab_decks = re.search(r'id="tab-decks"[^>]*>(.*?)</button>', tft, re.S).group(1)
tab_aug = re.search(r'id="tab-aug"[^>]*>(.*?)</button>', tft, re.S).group(1)
check("tft: 탭 라벨 19.2 제거(메타 덱 티어표 / 증강·팁 20종)",
      "19.2" not in tab_decks and "19.2" not in tab_aug and "20종" in tab_aug)
check("tft: 카드 h2 '메타 덱 티어표' · small 'S 5 · A 6 · 2026-12-20 확인'",
      "<h2>메타 덱 티어표</h2>" in tft and "<small>S 5 · A 6 · 2026-12-20 확인</small>" in tft)
fold_hero = tft[tft.index('<section class="nx-strip">'):tft.index('</section>', tft.index('<section class="nx-strip">'))]
visible_fold = re.sub(r"<details[\s\S]*?</details>", "", fold_hero)
visible_fold = re.sub(r"<[^>]+>", " ", visible_fold)
check("tft: 접힌 hero 영역의 19.2 는 제목 1곳뿐", visible_fold.count("19.2") == 1,
      f"count={visible_fold.count('19.2')} :: {visible_fold.strip()[:120]}")
check("tft: details summary 문구에서 19.2 제거", "<summary>덱 집계 기준 · 2026-12-20 확인 — 자세히</summary>" in tft)

# ================================================================== 8. TFT — 보존·접근성
check("tft: 44px 터치 타깃 유지(.deck-toolbar .chip/.dk-cmp/.tft-jump button/.trait-fold summary)",
      ".deck-toolbar .chip { min-height: 44px; }" in tft
      and "min-height: 44px; padding: 6px 8px;" in tft
      and "html[data-nxs-game=\"tft\"] .tft-jump button { min-height: 44px;" in tft
      and "html[data-nxs-game=\"tft\"] .trait-fold > summary {" in tft)
check("tft: 087-B CSS 글자 하한 11.5px", floor(tft) >= 11.5, f"min={floor(tft)}")
check("tft: '19.2 메타 집계' 표기 유지(073-B·070/071/072·075)",
      "19.2 메타 집계(2026-12-20 확인)" in tft and "평균 등수(19.2 메타 집계)" in tft)
check("tft: '19.2 메타 덱 티어표' 문자열 유지(041)", "19.2 메타 덱 티어표" in tft)
check("tft: 핵심 JS 함수 유지(renderDeckToolbar/renderDecks/renderTraits/toggleCompare/openDeck)",
      all(f"function {fn}(" in tft for fn in ("renderDeckToolbar", "renderDecks", "renderTraits", "toggleCompare", "openDeck")))
check("tft: 교차 링크(증바람) 푸터에 유지", 'href="{{BASE}}/lol/"' in tft)

# ================================================================== 9. dist 반영 확인(빌드 후)
if (DIST / "tft/index.html").exists() and (DIST / "lol/index.html").exists():
    dlol = (DIST / "lol/index.html").read_text(encoding="utf-8")
    dtft = (DIST / "tft/index.html").read_text(encoding="utf-8")
    check("dist/lol: nav.b073-nav 없음 · filter-scroll 있음",
          '<nav class="b073-nav"' not in dlol and 'class="filter-scroll"' in dlol)
    check("dist/tft: nav.b073-nav 없음 · trait-fold·tft-sum 11종 반영",
          '<nav class="b073-nav"' not in dtft and 'class="trait-fold"' in dtft and "<b>11</b>종" in dtft)
else:
    check("dist 빌드 존재(먼저 scripts/build.py --clean 실행)", False)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
