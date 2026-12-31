#!/usr/bin/env python3
"""256-A: 무광고 클린 모드 영구 잠금 · /tft/ 메타 19.2b · /codes/ 점프 CLS 회귀 가드.

    python3 -m pytest tests/256a -q
    python3 tests/256a/test_256a_guards.py

검증 항목
1) check_build.ADSENSE_CLEAN_EXEMPT == () — /lol/ 포함 전체 HTML 무광고 클린 모드 영구 잠금.
2) /tft/ <title> · description · og:title · og:description · JSON-LD description 이 19.2b (SEO Title ≤ 60자).
3) /codes/ 인라인 <style> 에 .prerender-summary 오버라이드 1줄(전역 CSS 무수정) · /pokemon/ 무수정(이미 0).
4) docs/255a-adsense-deferral.md §4 에 PR #432 완료 · 유예 해제 기록.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
SCRIPTS = ROOT / "scripts"
DIST = ROOT / "dist"
TFT_PAGE = SITE / "extra/tft/index.html"
CODES_PAGE = SITE / "extra/codes/index.html"
POKEMON_PAGE = SITE / "extra/pokemon/index.html"
CHROME_CSS = SITE / "static/css/nexa-chrome.css"
DOC = ROOT / "docs/255a-adsense-deferral.md"

RULE_CODES = 'html[data-nxs-game="codes"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }'


def _load_check_build():
    scripts = str(SCRIPTS)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import check_build  # noqa: E402
    return check_build


def test_clean_mode_exempt_is_empty():
    cb = _load_check_build()
    assert cb.ADSENSE_CLEAN_EXEMPT == (), cb.ADSENSE_CLEAN_EXEMPT
    src = (SCRIPTS / "check_build.py").read_text(encoding="utf-8")
    assert 'ADSENSE_CLEAN_EXEMPT = ("lol/index.html",)' not in src


def test_tft_meta_is_19_2b():
    src = TFT_PAGE.read_text(encoding="utf-8")
    title = re.search(r"<title>([^<]+)</title>", src)
    assert title is not None
    assert "19.2b 메타 덱 티어표" in title.group(1), title.group(1)
    assert len(title.group(1)) <= 60, len(title.group(1))
    desc = re.search(r'<meta name="description" content="([^"]+)"', src)
    assert desc and "패치 19.2b 메타 덱 티어표" in desc.group(1)
    og_title = re.search(r'<meta property="og:title" content="([^"]+)"', src)
    assert og_title and "19.2b 메타 덱 티어표" in og_title.group(1)
    og_desc = re.search(r'<meta property="og:description" content="([^"]+)"', src)
    assert og_desc and "패치 19.2b" in og_desc.group(1)
    # JSON-LD description 도 19.2b
    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', src, re.S)
    assert ld is not None
    graph = json.loads(ld.group(1)).get("@graph") or []
    app = next(n for n in graph if n.get("@type") == "WebApplication")
    assert "패치 19.2b 메타 덱 티어표" in app.get("description", "")
    # head 메타에는 옛 "패치 19.2 " (b 없음) 표기가 남아 있지 않다
    head = src.split("</head>", 1)[0]
    meta_head = head.split("<style>", 1)[0]
    assert "패치 19.2 " not in meta_head and "19.2 메타 덱 티어표" not in meta_head
    # dist 가 있으면 twitter:title/description·og:image:alt 도 19.2b 로 전파됐는지
    if DIST.is_dir():
        dist_tft = (DIST / "tft/index.html").read_text(encoding="utf-8")
        for pat in (r'<meta name="twitter:title" content="([^"]+)"',
                    r'<meta name="twitter:description" content="([^"]+)"',
                    r'<meta property="og:image:alt" content="([^"]+)"'):
            m = re.search(pat, dist_tft)
            assert m and "19.2b" in m.group(1), (pat, m.group(1) if m else None)


def test_codes_hub_overrides_prerender_summary():
    html = CODES_PAGE.read_text(encoding="utf-8")
    assert '<html lang="ko" data-theme="light" data-nxs-game="codes"' in html
    assert RULE_CODES in html
    # 인라인 <style> 안 — nexa-chrome.css 링크보다 뒤, 그 <style> 블록의 </style> 앞.
    link = 'href="{{BASE}}/assets/css/nexa-chrome.css'
    assert html.index(link) < html.index(RULE_CODES)
    assert html.index(RULE_CODES) < html.index("</style>", html.index(RULE_CODES))
    assert "256-A" in html


def test_pokemon_and_global_css_untouched():
    # /pokemon/ 은 이미 content-visibility: visible (181-B) 이라 실측 0/0 — 256-A 미수정.
    pk = POKEMON_PAGE.read_text(encoding="utf-8")
    assert "256-A" not in pk
    assert ".prerender-summary{content-visibility:visible}" in pk
    # 전역 CSS 의 auto 320px 규칙은 그대로 유지(페이지별 오버라이드로만 덮는다).
    css = CHROME_CSS.read_text(encoding="utf-8")
    assert ".prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px; }" in css


def test_deferral_doc_marks_exemption_lifted():
    text = DOC.read_text(encoding="utf-8")
    assert "PR #432" in text and "유예 해제" in text
    assert "ADSENSE_CLEAN_EXEMPT" in text and "162/162" in text


def main() -> int:
    tests = [
        test_clean_mode_exempt_is_empty,
        test_tft_meta_is_19_2b,
        test_codes_hub_overrides_prerender_summary,
        test_pokemon_and_global_css_untouched,
        test_deferral_doc_marks_exemption_lifted,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"\n[256-A] {len(tests) - failed} passed · {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
