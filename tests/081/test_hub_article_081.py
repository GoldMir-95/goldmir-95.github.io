#!/usr/bin/env python3
"""081 게임 허브 프리즘 UI 통일 + 공략·가이드 읽기 UX — 정적 검증 (빌드 후 실행).

- 허브 공통: nexa-chrome.css 081 블록 — 헤더 1px 프리즘 라인·활성 탭 시안 하단 라인·
  주요 CTA(바로 교환 ↗) 프리즘 엣지·포커스 링, 390px 탭 압축(실버 7탭 두 줄 포함),
  리딤코드 줄바꿈·복사 피드백(is-copied) 스타일
- chrome.js: 리딤코드 복사/교환 ‘✓ 복사됨’ 1.5초 · 슬림 맨 위로 주입(기존 버튼 페이지 제외) ·
  하단 독(#of-dock) has-of-dock 표시
- app.js: 가이드 페이지(data-page="guide") 읽기 진행률 바(nx-read-progress, rAF, scaleX) ·
  맨 위로 등장 임계 480px
- CSS: .nx-read-progress(2px·fixed·pointer-events none·reduced-motion) ·
  .nx-back-top(44px·독 오프셋 calc(68px + env(safe-area-inset-bottom))) ·
  모바일 표/코드블록 자체 가로 스크롤(overflow-x:auto) + 4열 이상 최소 폭
- 보존: 076 로고/파비콘 · 074-E 다크 홈 · 077 ?code= · 078/079 기능 · 만료 확정 코드 2종
"""
from __future__ import annotations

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


css = (SITE / "static/css/nexa-chrome.css").read_text(encoding="utf-8")
dist_css = (DIST / "assets/css/nexa-chrome.css").read_text(encoding="utf-8")
app_js = (SITE / "static/js/app.js").read_text(encoding="utf-8")
chrome_js = (SITE / "static/js/chrome.js").read_text(encoding="utf-8")
dist_app_js = (DIST / "assets/js/app.js").read_text(encoding="utf-8")
dist_chrome_js = (DIST / "assets/js/chrome.js").read_text(encoding="utf-8")

# ------------------------------------------------------------ 1. 허브 프리즘 CSS
check("css: 081 블록 존재", "081 — 게임 허브 프리즘 UI 통일 + 공략·가이드 상세 읽기 UX" in css)
check("css: 허브 헤더 1px 프리즘 라인",
      "html[data-nxs-game] .nx-top::after" in css and "var(--nx-prism-cyan, #38BDF8)" in css
      and "var(--nx-prism-violet, #818CF8)" in css and "pointer-events: none;" in css)
check("css: 활성 탭 프리즘 보더 + 시안 하단 라인",
      'html[data-nxs-game] .nx-tab[aria-selected="true"]' in css
      and "box-shadow: inset 0 -2px 0 var(--nx-prism-cyan, #38BDF8);" in css)
check("css: 주요 CTA(바로 교환) 프리즘 엣지",
      ":is(.gi-redeem, .sr-redeem, .wu-redeem, .coupon-redeem, .sp-redeem, [data-coupon-redeem])" in css
      and "var(--nx-prism-blue, #3B82F6) 58%" in css
      and "inset 0 -2px 0 color-mix(in srgb, var(--nx-prism-cyan, #38BDF8) 82%, transparent)" in css)
check("css: 허브 키보드 포커스 링 프리즘",
      "html[data-nxs-game] :where(a, button, input, select, textarea, summary, [tabindex]):focus-visible" in css
      and "outline: 2px solid var(--nx-prism-ring, #38BDF8);" in css)
check("css: 390px 허브 탭 압축 + 보조 숫자 접기",
      "html[data-nxs-game] .nx-tab small," in css and "display: none;" in css
      and "html[data-nxs-game] .nx-tab {" in css and "flex: 1 1 auto; justify-content: center;" in css)
check("css: 실버 팰리스 7탭 두 줄 허용", 'html[data-nxs-game="silver-palace"] .nx-tab' in css
      and "white-space: normal; text-align: center;" in css)
check("css: 리딤코드 390px 줄바꿈(잘림 방지)",
      "html[data-nxs-game] :is(.gi-code-main b, .sr-code-main b, .wu-code-main b)" in css
      and "text-overflow: clip;" in css and "word-break: break-all;" in css)
check("css: 복사됨(is-copied) 피드백 스타일",
      "button.coupon-code, [data-coupon-copy]).is-copied {" in css
      and "var(--nx-prism-ink, #7DD3FC)" in css)
check("css: 44px 미만 주요 컨트롤 보정",
      "html[data-nxs-game] :is(.gi-qa, .sr-qa, .wu-qa) { min-width: 44px; }" in css
      and "html[data-nxs-game] .sr-hero-face { min-width: 44px; }" in css)
check("css: 실버 카드 아이콘 버튼 44px 터치 영역",
      "html[data-nxs-game] .db-add,\n  html[data-nxs-game] .db-own {" in css
      and "width: 44px; min-width: 44px; height: 44px; padding: 0;" in css)

# ------------------------------------------------------------ 2. 공략·가이드 읽기 UX CSS
check("css: 읽기 진행률 바 2px 고정 시안→블루→바이올렛",
      ".nx-read-progress {" in css and "height: 2px; z-index: 130;" in css
      and "pointer-events: none;" in css and "transform: scaleX(0);" in css
      and "var(--nx-prism-grad" in css)
check("css: reduced-motion 에서 진행률 전환 해제",
      "@media (prefers-reduced-motion: reduce) {\n  .nx-read-progress > i { transition: none; }" in css)
check("css: 슬림 맨 위로 44px + 독 안전 오프셋",
      ".nx-back-top {" in css and "width: 44px; height: 44px;" in css
      and "border-radius: 14px;" in css
      and "body.has-of-dock .nx-back-top," in css
      and "bottom: calc(68px + env(safe-area-inset-bottom, 0px));" in css)
check("css: 표·코드블록 자체 가로 스크롤",
      ".prose .table-wrap,\n.guide-body .table-wrap {" in css and "overflow-x: auto;" in css
      and ".prose pre,\n.guide-body pre {" in css and "overscroll-behavior-x: contain;" in css)
check("css: 4열 이상 넓은 표 최소 폭(가로 스크롤)",
      ".prose table.data:has(thead th:nth-child(4)) { min-width: 480px; }" in css
      and ".prose table.data:has(thead th:nth-child(5)) { min-width: 560px; }" in css
      and ".prose table.data:has(thead th:nth-child(6)) { min-width: 620px; }" in css)
check("css: 081 추가 규칙에 11.5px 미만 글자 없음",
      "font-size: 11px" not in css and "font-size: 10." not in css)

# ------------------------------------------------------------ 3. app.js
check("app.js: 가이드 페이지에만 읽기 진행률 바 삽입",
      'document.body.getAttribute("data-page") === "guide"' in app_js
      and 'progressBar.className = "nx-read-progress";' in app_js
      and 'progressBar.setAttribute("aria-hidden", "true")' in app_js)
check("app.js: rAF 스로틀 + scaleX + data-progress",
      "window.requestAnimationFrame(updateReadProgress)" in app_js
      and 'progressFill.style.transform = "scaleX(" + p.toFixed(4) + ")"' in app_js
      and 'progressBar.setAttribute("data-progress"' in app_js)
check("app.js: 맨 위로 등장 임계 480px", "if (backTop) backTop.hidden = y < 480;" in app_js)

# ------------------------------------------------------------ 4. chrome.js
check("chrome.js: 081 허브 공용 블록",
      "081 — 허브 공용 UX" in chrome_js and "function nx081HubUx()" in chrome_js)
check("chrome.js: 복사/교환 ✓ 복사됨 1.5초",
      '"✓ 복사됨"' in chrome_js and "}, 1500);" in chrome_js
      and 'el.classList.add("is-copied")' in chrome_js
      and "document.documentElement" in chrome_js and 'copyRoot.addEventListener("click", onCopyClick)' in chrome_js)
check("chrome.js: 만료·비활성 버튼 피드백 제외",
      "if (node.disabled) return;" in chrome_js and 'contains("is-dead")' in chrome_js)
check("chrome.js: 허브 슬림 맨 위로 주입 + 기존 버튼 제외",
      'document.querySelector("[data-back-top], .nx-back-top, .b069-top, [data-069b=\'back-top\']")' in chrome_js
      and 'backBtn.className = "nx-back-top";' in chrome_js
      and "backBtn.hidden = y < 480;" in chrome_js
      and 'backBtn.setAttribute("aria-label", "맨 위로")' in chrome_js)
check("chrome.js: 하단 독 페이지 has-of-dock 표시",
      'if (document.getElementById("of-dock")) document.body.classList.add("has-of-dock");' in chrome_js)

# ------------------------------------------------------------ 5. dist 정합·페이지 로드
check("dist: 081 CSS·JS 반영",
      "081 — 게임 허브 프리즘 UI 통일" in dist_css
      and "081: 공략·가이드 상세 페이지 상단 2px 프리즘 읽기 진행률 바" in dist_app_js
      and "081 — 허브 공용 UX" in dist_chrome_js)
check("dist: 081 소스·dist 일치(핵심 문자열 동일)",
      css.count("nx-read-progress") == dist_css.count("nx-read-progress")
      and chrome_js.count("nx081HubUx") == dist_chrome_js.count("nx081HubUx")
      and app_js.count("nx-read-progress") == dist_app_js.count("nx-read-progress"))

for name in ("genshin", "starrail", "wuwa", "silver-palace", "lol"):
    hub = (DIST / name / "index.html").read_text(encoding="utf-8")
    check(f"dist: /{name}/ nexa-chrome.css + chrome.js 로드", "assets/css/nexa-chrome.css" in hub
          and "assets/js/chrome.js" in hub)

guide = (DIST / "ko/guides/silver-palace-thinking-experiment-guide/index.html").read_text(encoding="utf-8")
guide_en = (DIST / "en/guides/ananta-beginner-guide/index.html").read_text(encoding="utf-8")
check("dist: 가이드 상세에 data-page=guide · app.js · 맨 위로 버튼",
      'data-page="guide"' in guide and "assets/js/app.js" in guide and 'class="nx-back-top"' in guide
      and 'data-page="guide"' in guide_en)
check("dist: 가이드 표는 .table-wrap 안에 있음(자체 스크롤 컨테이너)",
      '<div class="table-wrap"><table class="data">' in guide and guide.count('class="table-wrap"') >= 5)

# ------------------------------------------------------------ 6. 보존
check("preserve: 076 로고·파비콘 자산",
      (DIST / "assets/img/brand/nexa-logo-dark.png").is_file()
      and (DIST / "assets/img/brand/nexa-logo-light.png").is_file()
      and (DIST / "assets/img/brand/favicon-32.png").is_file())
ko_home = (DIST / "ko/index.html").read_text(encoding="utf-8")
home_dark_css = (DIST / "assets/css/nexa-home-dark.css").read_text(encoding="utf-8")
check("preserve: 074-E 다크 홈 4섹션 + nh-top",
      "nx-top nh-top" in ko_home and "#0B0D12" in home_dark_css and "nh-grid" in ko_home)
codes = (DIST / "codes/index.html").read_text(encoding="utf-8")
check("preserve: 077 ?code= 딥링크 + 078/079 기능",
      "redeemCodeParam" in codes and 'class="redeem-link"' in codes
      and "co-return" in codes and "data-mark-expired=" in codes)
shared = (DIST / "assets/js/nexa-shared-data.js").read_text(encoding="utf-8")
check("preserve: 만료 확정 코드 2종(AZHGG7H2ZQZS·2BJ64QRZ7RT8)",
      "AZHGG7H2ZQZS" in shared and "2BJ64QRZ7RT8" in shared)


# ------------------------------------------------------------ 7. 문서
check("docs: CHANGELOG has 081 entry", "081 게임 허브 프리즘 UI 통일" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
check("docs: HANDOFF has 081 entry", "081 게임 허브 프리즘 UI" in (ROOT / "HANDOFF.md").read_text(encoding="utf-8"))
check("docs: BUGS has 081 entry", "081 허브 복사 피드백" in (ROOT / "BUGS.md").read_text(encoding="utf-8"))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
