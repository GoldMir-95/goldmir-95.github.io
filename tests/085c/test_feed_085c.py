#!/usr/bin/env python3
"""085-C /feed/ 필터벽·반복문구 대수술 — 정적 검증 (빌드 후 실행).

- site/extra/feed/index.html 단독 수정 확인(필터 2줄 컨트롤 · 확인시각 1줄 통합 ·
  컴팩트 읽음 토글 · 12px 하한 · 066-E/068-E/080/082 규칙 보존)
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


feed_src = (SITE / "extra/feed/index.html").read_text(encoding="utf-8")
feed = (DIST / "feed/index.html").read_text(encoding="utf-8")

# ------------------------------------------------------------------ 1. 컨트롤 바
check("source: 게임 칩 1줄 가로 스크롤 레일(#chips-game.fd-rail)",
      'class="fd-chips fd-rail" id="chips-game"' in feed_src
      and "flex-wrap: nowrap; overflow-x: auto;" in feed_src)
check("source: 우측 페이드 힌트(mask-image, 모바일)",
      "mask-image: linear-gradient(90deg, #000 calc(100% - 28px), transparent)" in feed_src)
check("source: 구분 칩 컴팩트 세그먼트(#chips-type.fd-segchips)",
      'class="fd-chips fd-segchips" id="chips-type"' in feed_src
      and ".fd-segchips" in feed_src)
check("source: 검색·보기·초기화가 한 행(.fd-row-sub)에 결합",
      'class="fd-row fd-row-sub"' in feed_src
      and 'id="feed-q"' in feed_src and 'id="feed-density"' in feed_src
      and 'id="feed-reset"' in feed_src)
check("source: 필터 초기화는 활성 필터가 있을 때만 노출(hidden + renderActiveFilters)",
      'id="feed-reset" onclick="resetFilters()" aria-label="필터 초기화" hidden' in feed_src
      and 'resetBtn.hidden = !tags.length' in feed_src)

# ------------------------------------------------------------------ 2. 반복 문구 통합
check("source: 확인 시각 상단 메타 1줄(#feed-stamp) · 카드별 .checked 제거",
      'id="feed-stamp"' in feed_src
      and "function renderStamp()" in feed_src
      and '<span class=\\"checked\\">' not in feed_src)
card_fn = feed_src[feed_src.index("function cardHTML(it) {"):feed_src.index("function groupHTML(")]
check("cardHTML: 확인 시각 .checked 없음 · data-checked 유지",
      'class="checked"' not in card_fn and 'data-checked="' in card_fn)
check("cardHTML: 읽음 토글은 컴팩트 아이콘(문구는 fd-sr로 유지, class=\"fd-read-btn\" 정확히)",
      'class="fd-read-btn" data-read-toggle="' in card_fn
      and 'class="fd-sr visually-hidden"' in card_fn
      and "읽음 취소" in card_fn)
check("css: 읽음 토글 원형 체크 아이콘(.fd-read-btn::before / aria-pressed::after)",
      ".fd-read-btn::before" in feed_src and '.fd-read-btn[aria-pressed="true"]::after' in feed_src)
check("source: updateReadDom 이 fd-sr 문구를 갱신",
      'btn.querySelector(".fd-sr")' in feed_src and 'lbl.textContent = read ? "읽음 취소" : "읽음 표시";' in feed_src)

# ------------------------------------------------------------------ 3. 레이아웃·12px 하한
check("source: 12px 미만 메타 금지 하한 규칙",
      "12px 미만 메타 금지" in feed_src and "font-size: 12px;" in feed_src)
check("source: 빈 내 게임 카드 접기(:has(.of-empty))",
      'html[data-nxs-game="feed"] #of-top .of-mygames:has(.of-empty) { display: none; }' in feed_src)
check("source: 모바일 of-top 압축·검색 우선 배치",
      '@media (max-width: 720px)' in feed_src and "html[data-nxs-game=\"feed\"] #of-top { gap: 6px !important; }" in feed_src)
check("source: 카드 상단 배지 radius 8px(완전 pill 금지)",
      'html[data-nxs-game="feed"] .fd-g { border-radius: 8px;' in feed_src)

# ------------------------------------------------------------------ 4. 보존 (066-E/068-E/080/082)
check("066-E/068-E: 전체/내 게임 토글(#of-scope) 유지",
      'id="of-scope"' in feed_src and 'OF.scopeHtml' in feed_src)
check("066-E: 안 읽은 것만·모두 읽음 유지",
      'id="unread-toggle"' in feed_src and 'id="feed-bulk-read"' in feed_src
      and "function toggleUnread()" in feed_src)
check("080: 390px 1열 카드·44px 주요 링크·프리즘 활성 규칙 유지",
      "grid-template-columns: minmax(0, 1fr)" in feed_src
      and ".fd-g, .fd-foot .hub, .fd-foot .srcs a { display: inline-flex; align-items: center; min-height: 44px; }" in feed_src
      and 'html[data-theme] .fd-chip[aria-pressed="true"],' in feed_src)
check("082: #of-dock 유지", 'id="of-dock"' in feed_src and "OF.dockHtml" in feed_src)
check("보존: 핵심 id 유지",
      all(s in feed_src for s in ('id="of-top"', 'id="of-fav-row"', 'id="of-scope"', 'id="of-coupons"',
                                  'id="of-patches"', 'id="feed-panel"', 'id="feed-groups"', 'id="feed-empty"',
                                  'id="feed-count"', 'id="feed-mode"', 'id="feed-q"', 'id="feed-density"',
                                  'id="feed-active"', 'id="feed-quiet"', 'id="feed-stamp"', 'id="feed-reset"')))
check("dist: 빌드 산출물에도 같은 마크업 반영",
      'class="fd-chips fd-rail" id="chips-game"' in feed and 'id="feed-stamp"' in feed
      and "12px 미만 메타 금지" in feed and 'id="feed-reset"' in feed)

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
