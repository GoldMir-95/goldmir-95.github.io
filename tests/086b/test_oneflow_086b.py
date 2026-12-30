#!/usr/bin/env python3
"""086-B nexa-oneflow.css 모바일 H1·빈 내 게임·액션 줄 압축 — 정적 검증 (빌드 후 실행).

- site/static/css/nexa-oneflow.css 단독 수정 확인
  · 모바일 .nx-strip H1 복구(1줄 19px, 부제·KPI·게임 수 배지·details 접기)
  · 빈 .of-mygames(:has(.of-empty)) 전역 숨김 (calendar·feed·MY 공통)
  · .of-actions 한 줄 균등 분할 · .of-btn 44px·12px 하한
  · 12px 미만 글자 제거 (of-* 공용 요소)
- 068-E/069-F/080/082 규칙·dist 산출물 보존 확인

234-A: 모듈 레벨 SystemExit 을 없애 pytest 수집 가능하게 하고, 현행 마크업 기준으로 최소 정합.
  · 전역 숨김 규칙은 `.of-mygames:has(.of-empty), .of-mygames:has(.of-games:empty)` 로 확장됨(빈 .of-games 행도 접음)
  · /my/ HTML 은 140-D B-1 첫 페인트 예약(`html.nx-my-nofavs .of-mygames{display:none}` + <head> 스크립트)을 갖고,
    렌더 후 접힘은 여전히 oneflow 전역 :has 규칙이 담당한다(HTML 안 :has 선택자 규칙 0 — 주석에만 언급).
  · dist 의 nexa-oneflow.css 는 build.py brandify 로 주석 헤더 NEXA→TIERQ 치환되어 소스와 그 부분만 다르다.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
DIST = ROOT / "dist"

GLOBAL_MYGAMES_RULE = ".of-mygames:has(.of-empty), .of-mygames:has(.of-games:empty) { display: none; }"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def run_checks() -> int:
    global passed, failed
    passed = failed = 0

    CSS = (SITE / "static/css/nexa-oneflow.css").read_text(encoding="utf-8")
    DIST_CSS = (DIST / "assets/css/nexa-oneflow.css").read_text(encoding="utf-8")

    # ------------------------------------------------------------------ 1. 모바일 H1 복구
    check("source: 모바일에서 .nx-strip 를 display:none 하지 않음",
          ".nx-strip { display: none" not in CSS and ".nx-strip{display:none" not in CSS)
    mob_start = CSS.index("@media (max-width: 720px) {\n  /* 086-B: 모바일에서도 페이지 제목")
    mob = CSS[mob_start:CSS.index("\n}\n", mob_start)]
    check("mobile: .nx-strip 노출(display: block · 하단 구분선)",
          ".nx-strip { display: block !important; border-bottom: 1px solid var(--line); }" in mob)
    check("mobile: .nx-strip-inner 1열 블록 · 패딩 압축(padding: 8px 0 7px)",
          ".nx-strip-inner { display: block; padding: 8px 0 7px; }" in mob)
    check("mobile: eyebrow·lede·kpis·strip-art·details 접기",
          ".nx-strip .nx-eyebrow, .nx-strip .nx-lede," in mob
          and ".nx-strip .nx-kpis, .nx-strip .nx-strip-art, .nx-strip details { display: none !important; }" in mob)
    h1_rule = mob[mob.index(".nx-strip h1 {"):mob.index("}", mob.index(".nx-strip h1 {"))]
    fs = re.search(r"font-size:\s*([0-9.]+)px", h1_rule)
    check("mobile: H1 1줄 헤딩 18~20px · 말줄임 · 줄간격 1.3",
          fs is not None and 18 <= float(fs.group(1)) <= 20
          and "white-space: nowrap; overflow: hidden; text-overflow: ellipsis;" in h1_rule
          and "line-height: 1.3" in h1_rule)
    check("base: strip eyebrow 12px 하한", ".nx-strip .nx-eyebrow { font-size: 12px; }" in CSS)
    check("base: KPI·strip-art·details 기존 숨김 유지",
          ".nx-strip .nx-kpis, .nx-strip .nx-strip-art, .nx-strip details { display: none; }" in CSS)
    check("mobile: 레이아웃 상단 패딩 6px로 H1 자리 보정", ".nx-layout { padding: 6px 0 24px !important; }" in mob)

    # ------------------------------------------------------------------ 2. 빈 내 게임 접기 (전역)
    check("source: .of-mygames:has(.of-empty)·:has(.of-games:empty) 전역 숨김 (페이지 스코프 없음)",
          GLOBAL_MYGAMES_RULE in CSS.splitlines()
          and not re.search(r"^[^\n]*\[data-nxs-game[^\n]*\.of-mygames:has\(\.of-empty\)", CSS, re.M))
    check("source: calendar/feed 기존 페이지 스코프 규칙은 그대로(수정 금지 파일)",
          'html[data-nxs-game="calendar"] #of-top .of-mygames:has(.of-empty) { display: none; }'
          in (SITE / "extra/calendar/index.html").read_text(encoding="utf-8")
          and 'html[data-nxs-game="feed"] #of-top .of-mygames:has(.of-empty) { display: none; }'
          in (SITE / "extra/feed/index.html").read_text(encoding="utf-8"))
    my_html = (SITE / "extra/my/index.html").read_text(encoding="utf-8")
    my_no_css_comments = re.sub(r"/\*.*?\*/", "", my_html, flags=re.S)
    check("source: MY HTML 에는 :has(.of-empty) 숨김 규칙이 없어 oneflow 전역 규칙이 담당 — 140-D B-1 첫 페인트 예약(nx-my-nofavs)만",
          ":has(.of-empty)" not in my_no_css_comments
          and "html.nx-my-nofavs .of-mygames{display:none}" in my_no_css_comments
          and 'classList.add("nx-my-nofavs")' in my_no_css_comments)

    # ------------------------------------------------------------------ 3. .of-actions 한 줄 압축
    act = CSS[CSS.index(".of-actions {"):CSS.index("}", CSS.index(".of-actions {"))]
    check(".of-actions: 한 줄 균등 분할(grid-auto-flow: column · minmax(0, 1fr))",
          "grid-auto-flow: column" in act and "grid-auto-columns: minmax(0, 1fr)" in act
          and "auto-fit" not in act)
    btn = CSS[CSS.index(".of-btn {"):CSS.index("}", CSS.index(".of-btn {"))]
    check(".of-btn: 44px 터치 · 줄바꿈은 단어 단위 · 두 줄도 44px 안에",
          "min-height: 44px" in btn and "word-break: keep-all" in btn and "line-height: 1.2" in btn)
    check("mobile: .of-actions 간격 5px · auto-fit 제거", ".of-actions { gap: 5px; margin-top: 0; }" in mob
          and "minmax(92px" not in CSS)
    check("mobile: .of-btn 12px 하한 · 44px 유지",
          ".of-btn { min-height: 44px; padding: 4px 6px; font-size: 12px; border-radius: 11px; }" in mob)

    # ------------------------------------------------------------------ 4. 12px 하한 (of-* 공용)
    bad = re.findall(r"font-size:\s*(?:[0-9]|10|11(?:\.[0-9]+)?)px", CSS)
    check("source: nexa-oneflow.css 에 12px 미만 font-size 없음", len(bad) == 0)
    for sel in (".of-count", ".of-date", ".of-scope-note", ".of-sub-head .of-count", ".of-tag",
                ".of-left", ".of-when", ".of-ptag", ".of-patch-when", ".of-dock a",
                ".of-unread-n", ".of-seg-note", ".of-seg button small"):
        i = CSS.index(sel + " {") if (sel + " {") in CSS else CSS.index(sel + " {")
        seg = CSS[i:CSS.index("}", i)]
        m = re.search(r"font-size:\s*([0-9.]+)px", seg)
        check(f"12px 하한: {sel} ({m.group(1) if m else '없음'}px)",
              m is not None and float(m.group(1)) >= 12)

    # ------------------------------------------------------------------ 5. 오늘 핵심 카드 모바일 압축
    for rule in (".of-today { padding: 4px 10px 6px; }",
                 ".of-today > .of-head { margin-bottom: 2px; }",
                 ".of-today > .of-today-line { margin-bottom: 3px; }",
                 ".of-today .of-controls { margin-top: 2px; gap: 4px; }",
                 ".of-today .of-controls-left { gap: 2px; }",
                 ".of-today .of-scope { padding: 2px; }",
                 ".of-today .of-scope-note { margin: 0; line-height: 1.4; }",
                 ".of-today .of-sub-head { margin-bottom: 0; }",
                 ".of-today .of-sub-link { display: none; }"):
        check(f"mobile 압축: {rule}", rule in mob)
    check("mobile: 패치·쿠폰 행 44px 최소 높이", ".of-patch { min-height: 44px; padding: 3px 8px;" in mob
          and ".of-coupon { min-height: 44px; padding: 5px 9px;" in mob)

    # ------------------------------------------------------------------ 6. 보존 (068-E / 069-F / 080 / 082)
    check("068-E: of-card·of-stack·of-dock·of-gbtn 규칙 유지",
          all(s in CSS for s in (".of-stack {", ".of-card {", ".of-dock {", ".of-gbtn {", ".of-scope-btn {")))
    check("069-F: seg 44px·focus-visible·reduced-motion 유지",
          "min-height: 44px" in CSS.split(".of-seg button {")[1][:400]
          and ".of-seg button:focus-visible" in CSS
          and ".of-seg button { transition: none !important; }" in CSS)
    check("080: 프리즘 활성·포커스 링 토큰 유지",
          "080 — 프리즘 브랜드 포인트" in CSS and "--nx-prism-blue" in CSS
          and ".of-gbtn[aria-pressed=\"true\"]" in CSS)
    check("082: 하단 이동 바 활성(.is-active/aria-current) 유지",
          "082 — 하단 한 손 이동 바" in CSS and ".of-dock a.is-active" in CSS
          and '.of-dock a[aria-current="page"]' in CSS)

    # ------------------------------------------------------------------ 7. 페이지 로드·dist 반영
    for page in ("calendar", "feed", "my"):
        html = (SITE / "extra" / page / "index.html").read_text(encoding="utf-8")
        check(f"{page}: nexa-oneflow.css 로드 · H1 마크업 유지",
              "assets/css/nexa-oneflow.css" in html and "<h1>" in html)
    for page in ("codes",):
        html = (SITE / "extra" / page / "index.html").read_text(encoding="utf-8")
        check(f"{page}: oneflow.css 미로드(이 PR 영향 없음)", "nexa-oneflow.css" not in html)
    # 234-A: build.py brandify 가 주석 헤더의 NEXA 단어를 TIERQ 로 바꾼다(그 외 내용은 소스와 동일해야).
    expected_dist_css = re.sub(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])", "TIERQ", CSS)
    check("dist: 빌드 산출물의 nexa-oneflow.css 가 소스와 동일(브랜드 치환 반영)",
          DIST_CSS == expected_dist_css and GLOBAL_MYGAMES_RULE in DIST_CSS)
    for page in ("calendar", "feed", "my"):
        d = (DIST / page / "index.html").read_text(encoding="utf-8")
        check(f"dist {page}: oneflow.css 연결 유지",
              "assets/css/nexa-oneflow.css" in d and "id=\"of-top\"" in d)

    return failed


def test_oneflow_086b():
    failed_count = run_checks()
    assert failed_count == 0, f"086b 실패 {failed_count}건"


if __name__ == "__main__":
    failed_count = run_checks()
    print(f"\n{passed} passed, {failed_count} failed")
    raise SystemExit(0 if failed_count == 0 else 1)
