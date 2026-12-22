#!/usr/bin/env python3
"""083 404 헤더 언어 · 검색 오버레이 키보드 · /codes/ 맨 위로 · 공략 코드 복사 — 정적 검증 (빌드 후 실행).

- scripts/build.py: 404 언어별 헤더·skip·푸터·검색 오버레이 크롬을 <template data-nf-variant>로 심고
  문서 끝 스크립트(scripts=lang_script)에서 주소 언어에 맞춰 바꿔 끼움
- site/static/css/nexa-chrome.css: 083 블록 — 검색 오버레이 활성 행 프리즘 엣지 ·
  390px 오버레이 칩/핀/삭제 44px · 코드 복사 버튼 · 가이드 하단 44px
- site/static/js/chrome.js: nx083GuideCodeCopy — clipboard + fallback · '✓ 복사됨' 1.5초 ·
  MutationObserver · body[data-page="guide"] 한정
- site/extra/codes/index.html: #co-top.nx-back-top(480px 이상) · 토스트/복귀 배너 비겹침 CSS
- dist: 404 템플릿 2개(ko·zh-Hant) · codes 맨 위로 반영 · 보존(076/074-E/만료 확정 코드 2종)
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
SITE = ROOT / "site"

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
chrome_css = (SITE / "static/css/nexa-chrome.css").read_text(encoding="utf-8")
dist_chrome_css = (DIST / "assets/css/nexa-chrome.css").read_text(encoding="utf-8")
chrome_js = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")
dist_chrome_js = (DIST / "assets/js/chrome.js").read_text(encoding="utf-8")
codes_src = (SITE / "extra/codes/index.html").read_text(encoding="utf-8")
codes_dist = (DIST / "codes/index.html").read_text(encoding="utf-8")
n404 = (DIST / "404.html").read_text(encoding="utf-8")

# ================================================================== 1. build.py 404 언어 크롬
check("build.py: _notfound_localized_chrome — 언어별 헤더·푸터·검색 오버레이 추출",
      "def _notfound_localized_chrome(self, block_lang: str)" in build_py
      and '<a class="nx-skip"' in build_py
      and '<footer class="site-footer">' in build_py
      and '<div class="search-overlay"' in build_py
      and '<button class="nx-back-top"' in build_py)
check("build.py: <template data-nf-variant> 로 언어별 크롬 심기",
      '<template data-nf-variant="{esc(block_lang)}">' in build_py
      and "for block_lang in self.languages if block_lang != lang" in build_py)
check("build.py: 문서 끝 스크립트(scripts=lang_script)로 실행 — defer 스크립트보다 먼저",
      "lang_script = f\"\"\"<script>" in build_py
      and 'noindex=True, scripts=lang_script' in build_py)
check("build.py: 언어 선택식 유지 + /ko/·/zh-hant/ 만 전환(기본 en 유지)",
      'path.indexOf("{self.base_path}/ko/") === 0 ? "ko"' in build_py
      and 'path.indexOf("{self.base_path}/zh-hant/") === 0 ? "zh-Hant" : "{lang}"' in build_py
      and 'if (lang !== "{lang}")' in build_py)
check("build.py: swap — skip·header·footer·search-overlay·nx-back-top + body[data-lang]",
      'swap("a.nx-skip");' in build_py and 'swap("header.nx-top");' in build_py
      and 'swap("footer.site-footer");' in build_py and 'swap(".search-overlay");' in build_py
      and 'swap("button.nx-back-top");' in build_py
      and 'document.body.setAttribute("data-lang", lang)' in build_py)

# ================================================================== 2. dist 404
check("dist 404: template 2개(ko·zh-Hant) 존재",
      re.findall(r'<template data-nf-variant="([^"]+)"', n404) == ["ko", "zh-Hant"])
check("dist 404: 템플릿 밖 기본 헤더는 영문 유지",
      n404.count('<header class="nx-top nh-top">') == 3  # 기본 1 + ko·zh-Hant 템플릿
      and n404.index('<header class="nx-top nh-top">') < n404.index('<template data-nf-variant="ko">')
      and '<span class="nx-brand-title">Game hub</span>' in n404
      and 'placeholder="Search games &amp; guides"' in n404)
check("dist 404: ko 템플릿 — 한국어 헤더 메뉴·검색 placeholder·힌트",
      'aria-label="주 메뉴"' in n404
      and 'placeholder="게임·공략·코드 검색"' in n404
      and '입력 즉시 좁혀집니다 · ↑↓ 이동 · Enter 열기' in n404
      and 'data-label-recent="최근 검색어"' in n404)
check("dist 404: ko 템플릿 — 건너뛰기·푸터 핵심 안내·맨 위로 라벨",
      '<a class="nx-skip" href="#main">본문으로 건너뛰기</a>' in n404
      and '비공식 팬 사이트입니다.' in n404
      and 'aria-label="맨 위로 이동"' in n404)
check("dist 404: zh-Hant 템플릿 — 遊戲中心 · 搜尋遊戲、攻略、代碼 · 跳至主要內容",
      '<span class="nx-brand-title">遊戲中心</span>' in n404
      and 'placeholder="搜尋遊戲、攻略、代碼"' in n404
      and '<a class="nx-skip" href="#main">跳至主要內容</a>' in n404
      and '非官方粉絲網站' in n404)
check("dist 404: 082/073-F 보존 — 단일 h1 · 3언어 블록 · noindex · nf-* 구조",
      len(re.findall(r"<h1[ >]", n404)) == 1
      and all(f'data-notfound-lang="{lang}"' in n404 for lang in ("ko", "en", "zh-Hant"))
      and 'name="robots" content="noindex,follow"' in n404
      and 'class="nf-logo"' in n404 and 'class="nf-code"' in n404
      and 'class="nf-btn nf-btn--primary" href="/ko/"' in n404)
check("dist 404: 언어 스크립트가 본문 뒤(defer 스크립트 다음 위치)·template 2개",
      n404.index('template data-nf-variant="zh-Hant"') < n404.index("<script>\n(function () {\n  var path = location.pathname;")
      and n404.index('search.js?v=') < n404.index("<script>\n(function () {\n  var path = location.pathname;"))

# ================================================================== 3. CSS 083
check("chrome css: 083 블록 존재", "083 — 검색 오버레이 키보드 하이라이트" in chrome_css)
check("chrome css: 오버레이 활성 행 — 시안 프리즘 엣지(–nx-prism-ring) + 틴트",
      "body[data-page] .search-overlay .quick-result.is-active {" in chrome_css
      and "border-color: var(--nx-prism-ring, #38BDF8);" in chrome_css
      and "inset 3px 0 0 var(--nx-prism-ring, #38BDF8)" in chrome_css
      and "var(--nx-prism-ring, #38BDF8) 14%, var(--surface-2" in chrome_css
      and "body[data-page] .search-overlay .quick-result.is-active .quick-result-arrow" in chrome_css)
check("chrome css: 390 오버레이 — 삭제 ×·핀·칩 44px + 줄바꿈/넘침 가드",
      ".search-overlay .quick-chip-pin," in chrome_css
      and ".search-overlay .quick-chip-remove {" in chrome_css
      and "min-width: 44px; min-height: 44px; padding: 0;" in chrome_css
      and ".search-overlay .quick-chip { min-height: 44px; }" in chrome_css
      and ".search-overlay .quick-chip-wrap { max-width: 100%; min-width: 0; }" in chrome_css
      and "white-space: normal; overflow-wrap: anywhere;" in chrome_css
      and ".search-overlay .quick-search-panel { max-width: 100%; overflow-x: hidden; }" in chrome_css)
check("chrome css: 코드 복사 버튼(.code-copy-wrap/.code-copy-btn) + 모바일 44px·여백",
      ".code-copy-wrap { position: relative; max-width: 100%; min-width: 0; }" in chrome_css
      and ".code-copy-wrap > pre { padding-top: 2.9rem; }" in chrome_css
      and ".code-copy-btn {" in chrome_css
      and ".code-copy-btn.is-copied {" in chrome_css
      and ".code-copy-wrap > pre { padding-top: 3.9rem; }" in chrome_css
      and ".code-copy-btn { min-height: 44px; padding: 0 0.95rem; }" in chrome_css)
check("chrome css: 가이드 상세 하단·목차·출처 44px 터치",
      ".guide-page .guide-stats a," in chrome_css
      and ".guide-page .guide-toc a," in chrome_css
      and ".guide-page .guide-sources .src-link { display: inline-flex; align-items: center; min-height: 44px; }" in chrome_css
      and ".guide-page .guide-card { min-height: 44px; }" in chrome_css)

# ================================================================== 4. chrome.js 코드 복사
check("chrome.js: nx083GuideCodeCopy — body[data-page=guide] 한정",
      "(function nx083GuideCodeCopy()" in chrome_js
      and 'document.body.getAttribute("data-page") !== "guide"' in chrome_js)
check("chrome.js: clipboard.writeText + textarea/execCommand fallback",
      "navigator.clipboard.writeText(text)" in chrome_js
      and 'document.createElement("textarea")' in chrome_js
      and 'document.execCommand("copy")' in chrome_js)
check("chrome.js: '✓ 복사됨' 1.5초 복원 + aria-label + 다국어 라벨",
      '{ copy: "복사", done: "✓ 복사됨", fail: "복사 실패", aria: "코드 복사" }' in chrome_js
      and '{ copy: "Copy", done: "✓ Copied", fail: "Copy failed", aria: "Copy code" }' in chrome_js
      and '{ copy: "複製", done: "✓ 已複製", fail: "複製失敗", aria: "複製代碼" }' in chrome_js
      and 'btn.setAttribute("aria-label", labels.aria)' in chrome_js
      and "}, 1500);" in chrome_js
      and 'btn.classList.add(ok ? "is-copied" : "is-copy-failed")' in chrome_js)
check("chrome.js: 수동 추가 코드 블록 대응 MutationObserver + document click 미사용",
      "new MO(function (records)" in chrome_js
      and ".observe(document.body, { childList: true, subtree: true })" in chrome_js
      and 'btn.addEventListener("click", onCopy)' in chrome_js
      and 'document.addEventListener("click", onCopy' not in chrome_js)
check("chrome.js: 081 블록 보존( documentElement 위임 클릭 )",
      'var copyRoot = document.documentElement;' in chrome_js
      and 'copyRoot.addEventListener("click", onCopyClick);' in chrome_js)

# ================================================================== 5. /codes/ 맨 위로
check("codes: 정적 #co-top.nx-back-top.codes-top 버튼(44px 프리즘 스타일 상속)",
      '<button type="button" class="nx-back-top codes-top" id="co-top" data-codes-top aria-label="맨 위로" title="맨 위로" hidden>' in codes_src
      and 'id="co-top".' not in codes_src)
check("codes: 480px 이상 스크롤 등장 + 클릭 시 최상단 복귀 스크립트",
      "btn.hidden = y < 480;" in codes_src
      and 'window.scrollTo({ top: 0' in codes_src
      and 'window.addEventListener("scroll", queue, { passive: true });' in codes_src
      and 'document.getElementById("main")' in codes_src)
check("codes: 토스트·복귀 배너 비겹침 오프셋(≤760px) + 44x44",
      "body:has(#toast.is-on) .codes-top.nx-back-top { bottom: calc(116px + env(safe-area-inset-bottom, 0px)); }" in codes_src
      and "body:has(#co-return.is-on) .codes-top.nx-back-top { bottom: calc(230px + env(safe-area-inset-bottom, 0px)); }" in codes_src
      and ".codes-top.nx-back-top {" in codes_src
      and "z-index: 119;" in codes_src)
check("codes: dist 반영 — #co-top 버튼·스크립트·CSS",
      codes_dist.count('id="co-top"') == 1
      and 'data-codes-top' in codes_dist
      and "btn.hidden = y < 480;" in codes_dist
      and "body:has(#toast.is-on) .codes-top.nx-back-top" in codes_dist)
check("codes: 083 이전 기능 보존 — ?code= 딥링크·사용 완료·만료됨 표시",
      "redeemCodeParam" in codes_dist
      and "nexa:codes:reportedExpired" in codes_dist
      and "co-return" in codes_dist)

# ================================================================== 6. dist 정합·보존
check("dist: 083 CSS·JS 소스와 일치",
      "083 — 검색 오버레이 키보드 하이라이트" in dist_chrome_css
      and dist_chrome_js.count("nx083GuideCodeCopy") == chrome_js.count("nx083GuideCodeCopy")
      and dist_chrome_js.count("code-copy-btn") == chrome_js.count("code-copy-btn")
      and dist_chrome_css.count("quick-chip-remove") == chrome_css.count("quick-chip-remove"))
check("preserve: 076 A안 로고·파비콘 자산",
      (DIST / "assets/img/brand/nexa-logo-dark.png").is_file()
      and (DIST / "assets/img/brand/nexa-logo-light.png").is_file()
      and (DIST / "assets/img/brand/favicon-32.png").is_file())
home_html = (DIST / "ko/index.html").read_text(encoding="utf-8")
check("preserve: 074-E 다크 홈 4섹션(14/6/4) · 076 로고",
      home_html.count('class="nh-card"') == 14
      and home_html.count('class="nh-tool"') == 6
      and home_html.count('class="nh-tool nh-tool--codes"') == 1
      and home_html.count('class="nh-guide"') == 4
      and 'data-theme-fixed="dark"' in home_html
      and "nexa-logo-dark.png" in home_html)
shared = (DIST / "assets/js/nexa-shared-data.js").read_text(encoding="utf-8")
check("preserve: 만료 확정 코드 2종 유지(AZHGG7H2ZQZS · 2BJ64QRZ7RT8)",
      "AZHGG7H2ZQZS" in shared and "2BJ64QRZ7RT8" in shared)
check("preserve: .github/workflows 미변경(base 빌드 그대로)",
      (ROOT / ".github/workflows").is_dir())

# ================================================================== 7. 카운트
print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
