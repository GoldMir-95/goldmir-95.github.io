#!/usr/bin/env python3
"""082 홈 리딤 뱃지 · 하단 독 프리즘 활성 · 404 리디자인 · 접근성 — 정적 검증 (빌드 후 실행).

- scripts/build.py: 홈 인기 도구에 '리딤 코드' 전체 폭 타일(+ data-home-codes-badge) ·
  홈에 nexa-shared-data.js 로드 · 404 A안 로고 + 원클릭 복귀 4버튼(홈·리딤 코드·캘린더·MY)
- site/static/js/hub.js: NEXA_CODES.summarize(used, now, "all", reported).eligible 로
  '미사용 N' 뱃지 갱신 · storage(nexa:codes:used / nexa:codes:reportedExpired) · pageshow/focus
- site/static/css/nexa-home-dark.css: 082 블록 — 카드 호버·포커스 프리즘 보더 ·
  '리딤 코드' 타일·뱃지(0개 '모두 사용 완료') · 404(.nf-*) 다크 프리즘
- site/static/css/nexa-oneflow.css: 082 블록 — #of-dock 활성(.is-active/aria-current) 시안 2px
  상단 인디케이터 + 프리즘 잉크 글자, 높이·배치 규칙 무변경
- site/static/css/nexa-chrome.css: 082 블록 — skip link 대비·44px · 댓글 링크 대비 ·
  플레이스홀더 대비 · guide-stats 44px · 푸터 가로 스크롤 폭 · 가이드 카드 줄바꿈
- preservce: 076 로고/파비콘 · 074-E 다크 홈 4섹션(14/6/4) · 077~081 기능 · 만료 확정 코드 2종
"""
from __future__ import annotations

import json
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


# ------------------------------------------------------------------ 파일 읽기
build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
home_css = (SITE / "static/css/nexa-home-dark.css").read_text(encoding="utf-8")
dist_home_css = (DIST / "assets/css/nexa-home-dark.css").read_text(encoding="utf-8")
oneflow_css = (SITE / "static/css/nexa-oneflow.css").read_text(encoding="utf-8")
dist_oneflow_css = (DIST / "assets/css/nexa-oneflow.css").read_text(encoding="utf-8")
chrome_css = (SITE / "static/css/nexa-chrome.css").read_text(encoding="utf-8")
dist_chrome_css = (DIST / "assets/css/nexa-chrome.css").read_text(encoding="utf-8")
hub_js = (SITE / "static/js/hub.js").read_text(encoding="utf-8")
dist_hub_js = (DIST / "assets/js/hub.js").read_text(encoding="utf-8")
i18n = json.loads((ROOT / "data/i18n.json").read_text(encoding="utf-8"))
strings = i18n["strings"]

# ================================================================== 1. 빌드 스크립트
check("build.py: 홈 '리딤 코드' 전체 폭 타일 마크업",
      'class="nh-tool nh-tool--codes"' in build_py and "data-home-codes-tile" in build_py
      and 'href="{esc(self.extra_app_href("codes"))}"' in build_py)
check("build.py: 실시간 뱃지 요소 + 데이터 속성(미사용/0개/설명)",
      "data-home-codes-badge" in build_py
      and "data-badge-unused" in build_py and "data-badge-zero" in build_py
      and "data-badge-title" in build_py and "hidden></span>" in build_py)
check("build.py: 홈에서 nexa-shared-data.js 를 hub.js 앞에 로드",
      "082: 홈 '리딤 코드' 타일의 실시간 미사용 뱃지가 NEXA_CODES.summarize 를" in build_py
      and build_py.index("/assets/js/nexa-shared-data.js") < build_py.index("/assets/js/hub.js")
      and build_py.index("/assets/js/nexa-shared-data.js") > build_py.index("assets/js/nexa-image-system.js"))
check("build.py: 404 A안 NEXA 로고(다크 가로 로고) + 404 코드",
      'class="nf-logo"' in build_py and "/assets/img/brand/nexa-logo-dark.png" in build_py
      and 'class="nf-code"' in build_py)
check("build.py: 404 원클릭 복귀 버튼(홈·리딤 코드·캘린더·MY) + 인기 허브/가이드 칩 유지",
      'class="nf-quick"' in build_py and 'nf-btn nf-btn--primary' in build_py
      and '("hub.nav.codes", self.extra_app_href("codes"))' in build_py
      and '("hub.nav.calendar", self.extra_app_href("calendar"))' in build_py
      and '("hub.nav.my", self.extra_app_href("my"))' in build_py
      and 'class="nf-chip"' in build_py)
check("build.py: 404 3개 언어 블록 + 언어 선택 스크립트 유지",
      'data-notfound-lang="{esc(block_lang)}"' in build_py
      and 'path.indexOf("{self.base_path}/ko/") === 0 ? "ko"' in build_py
      and 'page="hub"' in build_py and "noindex=True" in build_py)

# ================================================================== 2. i18n
for key in ("hub.tool.codes.tag", "hub.tool.codes.title", "hub.tool.codes.desc",
            "hub.tool.codes.badge", "hub.tool.codes.badge_zero", "hub.tool.codes.badge_title",
            "notfound.quick"):
    entry = strings.get(key) or {}
    check(f"i18n: {key} 3개 언어",
          all(entry.get(lang) for lang in ("ko", "en", "zh-Hant")))
check("i18n: 뱃지 템플릿에 {n} 자리",
      "{n}" in strings["hub.tool.codes.badge"]["ko"]
      and "{n}" in strings["hub.tool.codes.badge"]["en"]
      and "{n}" in strings["hub.tool.codes.badge"]["zh-Hant"])

# ================================================================== 3. 홈 CSS (082)
check("home css: 082 블록 존재", "082 — 홈 카드 프리즘 호버·포커스 + '리딤 코드' 실시간 미사용 뱃지 + 404 리디자인" in home_css)
check("home css: 게임·도구·가이드 카드 호버/포커스 프리즘 보더",
      'body[data-page="hub"] .nh-card:hover,' in home_css
      and 'body[data-page="hub"] .nh-tool:focus-visible,' in home_css
      and 'body[data-page="hub"] .nh-guide:focus-visible {' in home_css
      and "var(--nx-prism-blue, #3B82F6) 52%" in home_css
      and "var(--nx-prism-cyan, #38BDF8) 26%" in home_css)
check("home css: '리딤 코드' 타일 전체 폭(grid-column 1/-1)",
      'body[data-page="hub"] .nh-tool--codes {' in home_css and "grid-column: 1 / -1;" in home_css)
check("home css: 작은 프리즘 뱃지 + 0개 상태",
      'body[data-page="hub"] .nh-tool-badge {' in home_css
      and "var(--nx-prism-ink, #7DD3FC)" in home_css
      and "border-radius: 999px;" in home_css
      and 'body[data-page="hub"] .nh-tool-badge[data-state="zero"] {' in home_css
      and 'body[data-page="hub"] .nh-tool-badge[hidden] { display: none; }' in home_css)
check("home css: 404 다크 프리즘(.nf-*) 스타일",
      ".nf-page {" in home_css and ".nf-inner {" in home_css
      and ".nf-logo {" in home_css and ".nf-code {" in home_css
      and ".nf-quick {" in home_css and ".nf-btn {" in home_css
      and ".nf-btn--primary {" in home_css and ".nf-chip {" in home_css)
check("home css: 404 모바일 2×2 버튼 + 칩 44px",
      "@media (max-width: 560px) {" in home_css
      and ".nf-quick { grid-template-columns: repeat(2, minmax(0, 1fr)); }" in home_css
      and ".nf-chip { min-height: 44px; }" in home_css)
check("home css: 홈 검색 플레이스홀더 다크 대비",
      'body[data-page="hub"] .quick-search input[type="search"]::placeholder { color: #94A3B8; opacity: 1; }' in home_css)

# ================================================================== 4. 하단 독 CSS (082)
check("oneflow css: 082 블록 존재", "082 — 하단 한 손 이동 바(#of-dock) 활성 탭 프리즘 인디케이터" in oneflow_css)
check("oneflow css: .is-active / aria-current 모두 활성 표시",
      '.of-dock a.is-active,' in oneflow_css and '.of-dock a[aria-current="page"] {' in oneflow_css)
check("oneflow css: 시안 상단 라인 2px + 프리즘 잉크 글자",
      "border-top-color: var(--nx-prism-ring, #38BDF8);" in oneflow_css
      and "color: var(--nx-prism-ink, #0C4A6E);" in oneflow_css
      and ".of-dock a.is-active svg," in oneflow_css)
check("oneflow css: 독 높이·배치 규칙 무변경(2px border-top 그대로, min-height 54px 유지)",
      oneflow_css.count(".of-dock {") == 2
      and ".of-dock {\n  position: fixed;" in oneflow_css
      and ".of-dock a {" in oneflow_css
      and "min-height: 54px;" in oneflow_css
      and "border-top: 2px solid transparent;" in oneflow_css
      and ".of-dock { display: grid; }" in oneflow_css)

# ================================================================== 5. 접근성·가이드 CSS (082)
check("chrome css: 082 블록 존재", "082 — 접근성 마감 · 가이드 목록 390px · 도구 보조 텍스트 대비" in chrome_css)
check("chrome css: skip link 대비(라이트 흰 글자·다크 짙은 글자) + 44px",
      ".nx-skip {\n  display: inline-flex; align-items: center; min-height: 44px;\n  background: var(--nx-prism-cyan, #38BDF8); color: #0B0D12;\n}" in chrome_css
      and 'html[data-theme="light"] .nx-skip { color: #ffffff; }' in chrome_css)
check("chrome css: 댓글 링크 대비(라이트/다크) + 44px 터치 타깃",
      'html[data-theme="light"] .nx-comments-foot a { color: var(--nx-prism-ink, #0C4A6E); }' in chrome_css
      and 'html:not([data-theme="light"]) .nx-comments-foot a { color: var(--nx-prism-ink, #7DD3FC); }' in chrome_css
      and ".nx-comments-foot a { display: inline-flex; align-items: center; min-height: 44px; }" in chrome_css)
check("chrome css: 검색·MY 플레이스홀더 대비 토큰(opacity 1)",
      '.quick-search input[type="search"]::placeholder { color: var(--text-3, #5f6b7a); opacity: 1; }' in chrome_css
      and ".my-launch input::placeholder { color: var(--text-3, #5f6b7a); opacity: 1; }" in chrome_css)
check("chrome css: 가이드 목록 게임·도구 링크 44px 터치 타깃",
      ".guide-stats a { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; min-width: 44px; }" in chrome_css)
check("chrome css: 가이드 카드 390px 줄바꿈·정렬 가드",
      ".guide-card-title { overflow-wrap: anywhere; }" in chrome_css
      and ".guide-card-top .guide-game { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" in chrome_css
      and ".guide-card-top .guide-min { flex: none; }" in chrome_css)
check("chrome css: 푸터 게임 링크 가로 스크롤이 페이지를 밀지 않게",
      ".footer-games-wrap { min-width: 0; }" in chrome_css
      and ".footer-games { min-width: 0; flex: 1 1 100%; }" in chrome_css)

# ================================================================== 6. hub.js
check("hub.js: syncCodesBadge + NEXA_CODES.summarize(used, now, 'all', reported)",
      "function syncCodesBadge()" in hub_js
      and 'api.summarize(used, new Date(), "all", reported)' in hub_js
      and "typeof sum.eligible === \"number\"" in hub_js)
check("hub.js: 저장 키 두 개 · storage/pageshow/focus/visibilitychange 즉시 갱신",
      'var CODES_USED_KEY = "nexa:codes:used";' in hub_js
      and 'var CODES_REPORTED_KEY = "nexa:codes:reportedExpired";' in hub_js
      and 'window.addEventListener("storage"' in hub_js
      and 'window.addEventListener("pageshow", syncCodesBadge);' in hub_js
      and 'window.addEventListener("focus", syncCodesBadge);' in hub_js
      and 'document.addEventListener("visibilitychange"' in hub_js
      and "syncCodesBadge();" in hub_js)
check("hub.js: 0개면 '모두 사용 완료'(data-badge-zero) + data-state=zero",
      'badge.getAttribute(zero ? "data-badge-zero" : "data-badge-unused")' in hub_js
      and 'badge.setAttribute("data-state", zero ? "zero" : "unused");' in hub_js
      and "badge.hidden = false;" in hub_js)

# ================================================================== 7. dist 홈 3언어
EXPECT_BADGE = {
    "ko": ("미사용 {n}", "모두 사용 완료", "리딤 코드", "게임 5종 리딤 코드 센터"),
    "en": ("{n} unused", "All used", "Redeem codes", "Redeem code center for 5 games"),
    "zh-hant": ("未使用 {n}", "全部已使用", "兌換碼", "5 款遊戲兌換碼中心"),
}
for code, (unused_tpl, zero_tpl, tag, title) in EXPECT_BADGE.items():
    html = (DIST / code / "index.html").read_text(encoding="utf-8")
    check(f"dist /{code}/: 리딤 코드 타일 + 실시간 뱃지 요소",
          "data-home-codes-tile" in html and "data-home-codes-badge" in html
          and f'data-badge-unused="{unused_tpl}"' in html
          and f'data-badge-zero="{zero_tpl}"' in html
          and f'href="/codes/"' in html)
    check(f"dist /{code}/: 타일 문구(태그·제목) {tag!r}", tag in html and title in html)
    check(f"dist /{code}/: nexa-shared-data.js → genre.js → hub.js 순서 로드",
          html.index("nexa-shared-data.js") < html.index("assets/js/genre.js")
          and html.index("assets/js/genre.js") < html.index("assets/js/hub.js")
          and html.count("assets/js/nexa-shared-data.js") == 1)
    check(f"dist /{code}/: 074-E 구조 보존 — 게임 카드 14 · 인기 도구 6 · 가이드 4 · 섹션 3",
          html.count('class="nh-card"') == 14 and html.count('class="nh-tool"') == 6
          and html.count('class="nh-tool nh-tool--codes"') == 1
          and html.count('class="nh-guide"') == 4 and html.count('class="nh-sec nh-') == 3
          and 'class="nx-top nh-top"' in html)

# ================================================================== 8. dist 404
n404 = (DIST / "404.html").read_text(encoding="utf-8")
check("dist 404: A안 NEXA 로고 이미지",
      'class="nf-logo"' in n404 and '/assets/img/brand/nexa-logo-dark.png' in n404
      and 'alt="NEXA"' in n404)
check("dist 404: 원클릭 복귀 4버튼(ko 홈 /ko/ · 리딤 코드 · 캘린더 · MY)",
      'class="nf-btn nf-btn--primary" href="/ko/"' in n404
      and '<a class="nf-btn" href="/codes/">리딤 코드</a>' in n404
      and '<a class="nf-btn" href="/calendar/">캘린더</a>' in n404
      and '<a class="nf-btn" href="/my/">MY NEXA</a>' in n404
      and 'class="nf-quick"' in n404)
check("dist 404: 3개 언어 블록 + 단일 h1 + noindex",
      all(f'data-notfound-lang="{lang}"' in n404 for lang in ("ko", "en", "zh-Hant"))
      and len(re.findall(r"<h1[ >]", n404)) == 1
      and 'name="robots" content="noindex,follow"' in n404)
check("dist 404: 인기 허브·가이드·게임 목록 링크 보존(073-F)",
      all(f'href="/{slug}/"' in n404 for slug in ("lol", "tft", "pokemon", "wuwa", "genshin", "codes"))
      and 'href="/ko/guides/"' in n404 and 'href="/en/ananta/"' in n404)
check("dist 404: en 블록 홈 /en/ · zh-Hant 블록 홈 /zh-hant/",
      'class="nf-btn nf-btn--primary" href="/en/"' in n404
      and 'class="nf-btn nf-btn--primary" href="/zh-hant/"' in n404)
check("dist 404: 다크 허브 테마 CSS(nexa-home-dark.css) · hub 헤더 유지",
      'data-page="hub"' in n404 and "assets/css/nexa-home-dark.css" in n404
      and 'class="nx-top nh-top"' in n404)

# ================================================================== 9. dist 정합
check("dist: 082 CSS·JS 반영(소스와 핵심 문자열 동일)",
      "082 — 홈 카드 프리즘 호버·포커스" in dist_home_css
      and "082 — 하단 한 손 이동 바(#of-dock) 활성 탭 프리즘 인디케이터" in dist_oneflow_css
      and "082 — 접근성 마감 · 가이드 목록 390px" in dist_chrome_css
      and hub_js.count("syncCodesBadge") == dist_hub_js.count("syncCodesBadge")
      and home_css.count("nh-tool--codes") == dist_home_css.count("nh-tool--codes")
      and oneflow_css.count("of-dock a.is-active") == dist_oneflow_css.count("of-dock a.is-active")
      and chrome_css.count("nx-skip") == dist_chrome_css.count("nx-skip"))

# ================================================================== 10. 보존(076/074-E/077~081/만료 코드)
check("preserve: 076 A안 로고·파비콘 자산",
      (DIST / "assets/img/brand/nexa-logo-dark.png").is_file()
      and (DIST / "assets/img/brand/nexa-logo-light.png").is_file()
      and (DIST / "assets/img/brand/favicon-32.png").is_file()
      and "nexa-logo-dark.png" in (DIST / "ko/index.html").read_text(encoding="utf-8"))
home_css_text = (DIST / "ko/index.html").read_text(encoding="utf-8")
check("preserve: 074-E 다크 홈 #0B0D12 · 고정 다크 · 4섹션",
      'data-theme-fixed="dark"' in home_css_text and "#0B0D12" in dist_home_css
      and 'id="games"' in home_css_text and 'id="tools"' in home_css_text and 'id="guides"' in home_css_text)
codes_html = (DIST / "codes/index.html").read_text(encoding="utf-8")
check("preserve: 077 ?code= · 078 co-return · 079 data-mark-expired",
      "redeemCodeParam" in codes_html and 'class="redeem-link"' in codes_html
      and 'id="co-return"' in codes_html and "data-mark-expired=" in codes_html)
check("preserve: 080 프리즘 토큰 · 081 읽기 진행률/맨 위로 CSS",
      "--nx-prism-ink" in dist_oneflow_css and ".nx-read-progress {" in dist_chrome_css
      and ".nx-back-top {" in dist_chrome_css)
shared = (DIST / "assets/js/nexa-shared-data.js").read_text(encoding="utf-8")
check("preserve: 만료 확정 코드 2종(AZHGG7H2ZQZS·2BJ64QRZ7RT8)",
      "AZHGG7H2ZQZS" in shared and "2BJ64QRZ7RT8" in shared)
wf = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
check("preserve: 워크플로 변경 없음(배포 job 구조 그대로)",
      "name: Build & Deploy to GitHub Pages" in wf and "prepare-pages:" in wf and "deploy:" in wf)

# ================================================================== 11. 문서
check("docs: CHANGELOG has 082 entry", "082" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
check("docs: HANDOFF has 082 entry", "082" in (ROOT / "HANDOFF.md").read_text(encoding="utf-8"))
check("docs: BUGS has 082 entry", "082" in (ROOT / "BUGS.md").read_text(encoding="utf-8"))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
