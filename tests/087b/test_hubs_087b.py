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

# ================================================================== 5. TFT — 126-B 슬림 헤드·컨트롤 바 (히어로/레일 제거)
check("tft: 거대 히어로·우측 레일 제거", 'nx-rail' not in tft and 'id="strip-decks"' not in tft)
check("tft: 슬림 헤드 h1 유지", '<h1>롤토체스 <em>19.2 메타 덱 티어표' in tft)
check("tft: 컨트롤 바 id 보존", all(m in tft for m in ('id="deck-q"','id="tier-filters"','id="tempo-filters"','id="deck-sort"','id="deck-reset"','id="deck-compare"','id="deck-rows"','id="deck-count"')))
check("tft: 보조 도구 id 보존", all(m in tft for m in ('id="b070-contest"','id="b071-units"','id="b072-pivot"')))

# ================================================================== 7. TFT — 126-B 보존·접근성
check("tft: CSS 글자 하한 11.5px", floor(tft) >= 11.5, f"min={floor(tft)}")
check("tft: '19.2 메타 덱 티어표' 문자열 유지", "19.2 메타 덱 티어표" in tft)
check("tft: 핵심 JS 함수 유지", all(f"function {fn}(" in tft for fn in ("renderDecks","toggleCompare","openDeck","toggleDeckExpand")))
check("tft: 교차 링크(증바람) 푸터에 유지", 'href="{{BASE}}/lol/"' in tft)
check("tft: 이미지 폴백 onerror", "onerror" in tft and "is-broken" in tft)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(1 if failed else 0)
