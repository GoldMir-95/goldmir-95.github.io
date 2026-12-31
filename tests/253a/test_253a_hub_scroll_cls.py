"""253-A: 메이플스토리 허브 바닥 점프 스크롤 CLS 0.105 회귀 가드.

    python3 -m pytest tests/253a -q

원인: nexa-chrome.css 의 `.prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px }`
와 메이플 페이지의 `section[data-seo-related]{contain-intrinsic-size:auto 576px}` 예약이 화면 밖 SEO 요약 카드를
578px 로 잡아 두었다가, 바닥 점프 스크롤로 카드가 뷰포트에 들어오면 실높이(390 681px)로 커지며 푸터가 밀린다
(layout-shift 0.10501 @390 · 0.00785 @1280 live). 수리: 252-A tft · 225-A ARC 와 같은 고특이도 오버라이드 1줄.
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
MS_PAGE = ROOT / "site/extra/maplestory/index.html"
LOL_PAGE = ROOT / "site/extra/lol/index.html"
CHROME_CSS = ROOT / "site/static/css/nexa-chrome.css"
DOC = ROOT / "docs/253a-hub-scroll-cls.md"


def test_maplestory_page_overrides_prerender_content_visibility():
    html = MS_PAGE.read_text(encoding="utf-8")
    assert '<html lang="ko" data-theme="light" data-nxs-game="maplestory">' in html
    rule = 'html[data-nxs-game="maplestory"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }'
    assert rule in html
    # 인라인 <style> 안 — nexa-chrome.css 링크보다 뒤, 그 <style> 블록의 </style> 앞.
    link = 'href="{{BASE}}/assets/css/nexa-chrome.css'
    link_at = html.index(link)
    rule_at = html.index(rule)
    assert link_at < rule_at
    assert rule_at < html.index("</style>", rule_at)
    assert "253-A" in html


def test_existing_page_reservations_kept():
    # 기존 예약 규칙(230-B·100-B)은 지우지 않고 오버라이드로만 덮는다.
    html = MS_PAGE.read_text(encoding="utf-8")
    assert ".nx-main>.prerender-summary{contain-intrinsic-size:auto 336px}" in html
    assert "section[data-seo-related]{contain-intrinsic-size:auto 576px}" in html


def test_global_rule_still_needs_page_override():
    # 전역 규칙(뒤에 로드)은 유지 — 이 페이지 오버라이드가 있어야만 점프 CLS 가 0 이 된다.
    css = CHROME_CSS.read_text(encoding="utf-8")
    assert ".prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px; }" in css


def test_lol_page_override_is_251b_not_253a():
    # 253-A 는 /lol/ 은 뮤즈 251-B 독점이라 스냔만 하고 손대지 않았다.
    # 256-A: 251-B(PR #432)가 같은 오버라이드 1줄을 넣어 lol 점프 CLS 를 닫았으므로,
    # 옛 "253-A 0건" 단언을 "규칙은 251-B 가 넣었다"로 현행화한다.
    html = LOL_PAGE.read_text(encoding="utf-8")
    rule = 'html[data-nxs-game="lol"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }'
    assert rule in html
    assert "251-B" in html  # lol 오버라이드는 뮤즈 251-B 산출물
    assert "253-A 메이플과 같은 원인" in html  # 253-A 는 주석의 참조일 뿐(253-A 수정 아님)
    # 253-A 스캔 문서의 기록(lol 수정 금지 · 0.46086)은 그대로 남아 있다.
    doc = DOC.read_text(encoding="utf-8")
    assert "0.46086" in doc and "수정 금지" in doc


def test_doc_records_scan_and_repair():
    doc = DOC.read_text(encoding="utf-8")
    for needle in (
        "/maplestory/", "/wuwa/", "/silver-palace/", "/calendar/", "/ko/guides/", "/lol/",
        "0.10501", "0.46086", "390×844", "1280×720",
        "content-visibility: visible; contain-intrinsic-size: none;",
        "6818→6818", "0.05", "수정 금지",
    ):
        assert needle in doc, needle
