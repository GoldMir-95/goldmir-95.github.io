"""252-A: /tft/ 바닥 점프 스크롤 CLS 0.41 회귀 가드.

    python3 -m pytest tests/252a -q

원인: nexa-chrome.css 의 `.prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px }`
가 화면 밖 prerender 요약 카드 2장을 320px 로 예약했다가, 바닥 점프 스크롤로 카드가 뷰포트에 들어오면
실높이(390 677px · 1280 641px)로 커져 아래 푸터가 밀린다(layout-shift 0.41 @390 · 0.18 @1280).
수리: 225-A ARC 와 같은 방식으로 tft 페이지 인라인 CSS 에 고특이도 오버라이드를 둔다.
"""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
TFT_PAGE = ROOT / "site/extra/tft/index.html"
CHROME_CSS = ROOT / "site/static/css/nexa-chrome.css"


def test_tft_page_overrides_prerender_content_visibility():
    html = TFT_PAGE.read_text(encoding="utf-8")
    assert '<html lang="ko" data-theme="light" data-nxs-game="tft">' in html
    rule = 'html[data-nxs-game="tft"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }'
    assert rule in html
    # 인라인 <style> 안, nexa-chrome.css 링크보다 앞이며 특이도(속성+클래스)가 전역 규칙보다 높다.
    link = 'href="{{BASE}}/assets/css/nexa-chrome.css'
    assert html.index(rule) < html.index("</style>", html.index(rule)) < html.index(link)
    assert "252-A" in html


def test_global_rule_still_needs_page_override():
    # 전역 규칙(뒤에 로드)은 유지된다 — 이 페이지 오버라이드가 있어야만 CLS 가 0 이 된다.
    css = CHROME_CSS.read_text(encoding="utf-8")
    assert ".prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px; }" in css
