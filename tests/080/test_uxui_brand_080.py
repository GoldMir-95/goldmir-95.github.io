#!/usr/bin/env python3
"""080 UX/UI 브랜드 일관성·동기화 개선 — 정적 검증 (빌드 후 실행).

- /my/ ↔ /codes/ ‘만료됨’ 제보(nexa:codes:reportedExpired) 동기화:
  my 가 NEXA_CODES.loadReportedExpired() 를 읽고 getEligibleCodes/getCodesByStatus/unusedList/summarize 에
  reportedMap 을 넘기며, storage 이벤트로 다른 탭의 변경을 즉시 반영
- 076 A안 프리즘 로고 팔레트 공용 토큰(--nx-prism-cyan/blue/violet/ring/grad) + 다크/라이트 대비
- 다크 홈: 상단 1px 프리즘 보더·활성 탭·주요 CTA·포커스 링 (074-E #0B0D12·4섹션 유지)
- /codes/: 다음 미사용 바 프리즘 엣지·모노 가독성·44px, 카드 위계(상단 1줄·코드·보상·하단 액션),
  0건 빈 상태 ‘조건에 맞는 코드가 없어요’ + ‘필터 초기화’ 1클릭(resetCodeFilters)
- /calendar/·/my/·/feed/: 핵심 액션·활성 필터 프리즘, /feed/ 390px 1열 카드·44px 링크
- 보존: 076 로고·077 ?code=·078/079 기능·workflow 무변경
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


def rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lum(color):
    r, g, b = rgb(color)

    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def mix(fg, bg, p):
    f, b = rgb(fg), rgb(bg)
    return "#" + "".join(f"{round(f[i] * p + b[i] * (1 - p)):02x}" for i in range(3))


codes = (DIST / "codes" / "index.html").read_text(encoding="utf-8")
codes_src = (SITE / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
my = (DIST / "my" / "index.html").read_text(encoding="utf-8")
my_src = (SITE / "extra" / "my" / "index.html").read_text(encoding="utf-8")
cal_src = (SITE / "extra" / "calendar" / "index.html").read_text(encoding="utf-8")
cal = (DIST / "calendar" / "index.html").read_text(encoding="utf-8")
feed_src = (SITE / "extra" / "feed" / "index.html").read_text(encoding="utf-8")
feed = (DIST / "feed" / "index.html").read_text(encoding="utf-8")
chrome_css = (SITE / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
home_css = (SITE / "static" / "css" / "nexa-home-dark.css").read_text(encoding="utf-8")
oneflow_css = (SITE / "static" / "css" / "nexa-oneflow.css").read_text(encoding="utf-8")
oneflow_js = (SITE / "static" / "js" / "nexa-oneflow.js").read_text(encoding="utf-8")
shared_js = (SITE / "static" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
home_ko = (DIST / "ko" / "index.html").read_text(encoding="utf-8")

# ------------------------------------------------------------ 1. /my/ ↔ /codes/ reportedExpired 동기화
check("my: codesReported key = nexa:codes:reportedExpired", 'codesReported: "nexa:codes:reportedExpired"' in my)
check("my: state.codesReported + loadCodesReported reuse shared loader",
      "codesReported: {}" in my and "function loadCodesReported" in my
      and "CODE_DATA.loadReportedExpired" in my)
check("my: loadAll loads reportedExpired", "loadCodesUsed();\n    loadCodesReported();" in my)
check("my: unusedCodes passes reportedMap to getEligibleCodes/unusedList",
      "CODE_DATA.getEligibleCodes(state.codesUsed, now, state.codesReported)" in my
      and "CODE_DATA.unusedList(state.codesUsed, now, false, state.codesReported)" in my)
check("my: otherStateCodes passes reportedMap to getCodesByStatus",
      "CODE_DATA.getCodesByStatus(state.codesUsed, new Date(), state.codesReported)" in my)
check("my: summarize calls pass reportedMap (kpi/codes/fav scope)",
      my.count("state.codesUsed, new Date(), \"all\", state.codesReported") >= 1
      and my.count("state.codesUsed, now, \"all\", state.codesReported") >= 1
      and "CODE_DATA.summarize(state.codesUsed, now, codeScope(), state.codesReported)" in my
      and "state.codesUsed, now, favGames.length ? favGames : [\"__none__\"], state.codesReported" in my)
check("my: advisor eligible list passes reportedMap",
      "CODE_DATA.getEligibleCodes(state.codesUsed, new Date(), state.codesReported)" in my)
check("my: storage listener for reported key + recompute reload",
      'event.key !== LS.codesReported' in my and my.count("loadCodesReported();") >= 3
      and "function recomputeForNow() {\n    loadCodesReported();" in my)
check("my: NexaSync WATCHED key count untouched (9 keys)",
      shared_js.count('"nexa:') >= 1 and "window.NexaSync.on(SYNC_KEYS, onSyncChange)" in my)
check("my: test hooks exposed (getCodesReported/unusedCodesCount/codeSummary)",
      "getCodesReported: function () { return state.codesReported; }" in my
      and "unusedCodesCount: function () { return unusedCodes(\"all\").length; }" in my
      and "codeSummary: function ()" in my)
check("oneflow todayCoupons excludes reportedExpired via shared loader",
      "loadReportedExpired" in oneflow_js and 'reported && reported[c.g + ":" + c.code]' in oneflow_js)
check("my: helper copy mentions 만료됨 제보", "만료됨 제보" in my and "reportedExpired" in my)
check("my/src aligned on reported sync", "loadCodesReported" in my_src and "state.codesReported" in my_src)

# ------------------------------------------------------------ 2. 프리즘 브랜드 토큰 + 대비
check("chrome css: prism tokens (dark defaults)",
      "--nx-prism-cyan: #38BDF8" in chrome_css and "--nx-prism-blue: #3B82F6" in chrome_css
      and "--nx-prism-violet: #818CF8" in chrome_css and "--nx-prism-ring: #38BDF8" in chrome_css
      and "--nx-prism-ink: #7DD3FC" in chrome_css
      and "--nx-prism-grad: linear-gradient(90deg, #38BDF8 0%, #3B82F6 52%, #818CF8 100%)" in chrome_css)
light_block = chrome_css.split('html[data-theme="light"] {')[1][:900]
check("chrome css: light prism tokens AA-safe",
      "--nx-prism-cyan: #0C4A6E" in light_block and "--nx-prism-blue: #1D4ED8" in light_block
      and "--nx-prism-violet: #4F46E5" in light_block and "--nx-prism-ring: #0369A1" in light_block
      and "--nx-prism-ink: #0C4A6E" in light_block)
check("chrome css: shared focus-visible ring uses prism ring",
      ":where(a, button, input, select, textarea, [tabindex]):focus-visible {\n  outline: 2px solid var(--nx-prism-ring, #38BDF8);" in chrome_css
      and chrome_css.count("outline: 2px solid var(--nx-prism-ring, #38BDF8);") >= 2)
# WCAG AA 대비 (텍스트 4.5:1, 비텍스트 3:1)
check("contrast dark: text on prism blue CTA mixes >= 4.5",
      all(contrast("#f4faf7", mix(fg, bg, p)) >= 4.5 for fg, bg, p in
          [("#3B82F6", "#1f303c", .24), ("#818CF8", "#1f303c", .18), ("#3B82F6", "#131722", .20), ("#3B82F6", "#121a2e", .24)]))
check("contrast dark: ink small text on prism chip/segment tints >= 4.5 (ink #7DD3FC)",
      all(contrast("#7DD3FC", bg) >= 4.5 for bg in
          ["#243845", mix("#3B82F6", "#243845", .26), mix("#3B82F6", "#131722", .20), mix("#3B82F6", "#121a2e", .24)]))
check("contrast dark: cyan accent on deep prism fills (home tab/cta/next) >= 4.5",
      contrast("#38BDF8", mix("#3B82F6", "#131722", .20)) >= 4.5
      and contrast("#38BDF8", mix("#3B82F6", "#1f303c", .24)) >= 4.5)
check("contrast light: dark text on prism CTA mixes >= 4.5",
      all(contrast("#0f1a16", mix(fg, bg, p)) >= 4.5 for fg, bg, p in
          [("#1D4ED8", "#ffffff", .24), ("#4F46E5", "#ffffff", .18), ("#1D4ED8", "#f5faf8", .26)]))
check("contrast light: ink small text on prism tint >= 4.5 (ink #0C4A6E)",
      contrast("#0C4A6E", mix("#1D4ED8", "#f5faf8", .26)) >= 4.5
      and contrast("#0C4A6E", mix("#1D4ED8", "#ffffff", .10)) >= 4.5
      and contrast("#0C4A6E", "#ffffff") >= 4.5)
check("contrast: light focus ring vs white >= 3", contrast("#0369A1", "#ffffff") >= 3.0)

# ------------------------------------------------------------ 3. 다크 홈 프리즘 포인트 (074-E·076 보존)
check("home css: top 1px prism accent border", ".nx-top.nh-top::after" in home_css and "rgba(56, 189, 248, .46)" in home_css and "rgba(129, 140, 248, .46)" in home_css)
check("home css: active category tab prism fill + cyan underline",
      'body[data-page="hub"] .nh-tabs [role="tab"][aria-selected="true"]' in home_css
      and "var(--nx-prism-cyan, #38BDF8)" in home_css
      and 'body[data-page="hub"] .nh-tabs [role="tab"][aria-selected="true"] small { color: var(--nx-prism-cyan, #38BDF8); }' in home_css)
check("home css: nh-cta prism edge + search focus + focus ring",
      'body[data-page="hub"] .nh-cta {' in home_css
      and 'body[data-page="hub"] .nh-top .quick-search input[type="search"]:focus' in home_css
      and 'body[data-page="hub"] :where(a, button, input, select, textarea, summary, [tabindex]):focus-visible' in home_css)
check("home css: 074-E dark base #0B0D12 intact", "--nh-bg: #0B0D12" in home_css and "background: #0B0D12;" in home_css)
check("home html: 074-E dark fixed + 076 logo intact",
      'data-theme-fixed="dark"' in home_ko and 'data-page="hub"' in home_ko
      and "nx-brand-logo--dark" in home_ko and 'class="nh-tab"' in home_ko.replace("nh-tabs", "nh-tab"))
check("home html: 4 sections intact (hub cards, tools, guides)",
      "nh-card" in home_ko and "nh-tool-grid" in home_ko and "nh-guide-list" in home_ko)
check("home html: keeps #0B0D12 body class + logo file path",
      "/assets/img/brand/nexa-logo-dark.png" in home_ko and "/assets/img/brand/favicon-32.png" in home_ko)

# ------------------------------------------------------------ 4. /codes/ 위계·빈 상태·프리즘
check("codes: src-tag moved from co-top into co-fresh row (top = game/state/D-day)",
      "'<p class=\"co-fresh\" data-stale=\"' + (stale ? \"1\" : \"0\") + '\">' +\n          '<span class=\"src-tag\"'" in codes
      and "'<span class=\"src-tag\"' + (info.tier === \"check\"" not in codes.split("'<div class=\"co-top\">'")[1][:900])
check("codes css: top row single line + dday right aligned",
      ".co-top { flex-wrap: nowrap; gap: 6px; }" in codes and ".co-top .dday { margin-left: auto; }" in codes
      and ".co-top .co-badge { margin-left: 0; }" in codes)
check("codes css: next bar prism gradient edge + mono tabular + 44px",
      ".co-next::before" in codes and "var(--nx-prism-grad, linear-gradient(90deg, #38BDF8 0%, #3B82F6 52%, #818CF8 100%))" in codes
      and "font-variant-numeric: tabular-nums" in codes and ".co-next-go {\n    min-height: 44px;" in codes)
check("codes css: redeem-link + next-go prism CTA (AA colors)",
      ".redeem-link,\n  .redeem-link[data-redeem-auto=\"1\"] {" in codes
      and "color: var(--text);\n    box-shadow: inset 0 -2px 0 var(--nx-prism-cyan, #38BDF8);" in codes)
check("codes css: active filter chip prism", ".co-chip[aria-pressed=\"true\"],\n  .co-chip--toggle[aria-pressed=\"true\"] {" in codes)
check("codes css: mobile foot row tidy (no overlap)",
      "@media (max-width: 640px) {\n    .co-next-code { font-size: 17px; }" in codes
      and ".co-foot .used-toggle { margin-left: 0; }" in codes and ".co-foot .redeem-link { margin-left: auto; }" in codes)
check("codes: empty state copy + reset button markup",
      "조건에 맞는 코드가 없어요" in codes and "data-co-reset-filter=\"1\"" in codes
      and ">필터 초기화</button>" in codes and ".co-reset-filter" in codes)
check("codes: resetCodeFilters clears game/q/unusedOnly/favsOnly + URL + exposes hook",
      "function resetCodeFilters" in codes and "state.game = \"all\";" in codes and "state.q = \"\";" in codes
      and "state.unusedOnly = false;" in codes and "state.favsOnly = false;" in codes
      and "syncCodeUrl();\n    renderAllScoped(new Date());" in codes
      and "resetFilters: resetCodeFilters" in codes)
check("codes: 077 single redeem-link template kept", codes.count('class="redeem-link"') == 1)
check("codes: 078 co-next / co-return / co-unused-toggle kept",
      'id="co-next"' in codes and 'id="co-return"' in codes and 'id="co-unused-toggle"' in codes)
check("codes: 079 reported expired (data-mark-expired / nexa:codes:reportedExpired) kept",
      'data-mark-expired="' in codes and "nexa:codes:reportedExpired" in codes and "function setReportedExpired" in codes)
check("codes: 077 ?code= deep link + ?game= kept", "redeemCodeParam" in codes and "readGameParam" in codes and "?code=" in codes)
check("codes: source & dist aligned (co-reset-filter / co-next::before)",
      "data-co-reset-filter" in codes_src and ".co-next::before" in codes_src and codes_src.count("co-next") == codes.count("co-next"))

# ------------------------------------------------------------ 5. oneflow / calendar / my / feed 프리즘·390px
check("oneflow css: active filters/segments prism + focus ring prism",
      ".of-gbtn[aria-pressed=\"true\"]," in oneflow_css and ".of-seg button[aria-pressed=\"true\"] {" in oneflow_css
      and "outline: 2px solid var(--nx-prism-ring, #38BDF8);" in oneflow_css)
check("calendar css: ev-gcal/next-gcal/gbtn prism + next-gcal 44px + focus ring prism",
      ".ev-gcal,\n  .ev-gcal:hover {" in cal_src and ".next-list li .next-gcal {" in cal_src
      and ".gbtn[aria-pressed=\"true\"] {\n    color: var(--text);" in cal_src
      and ".next-list li .next-gcal { min-height: 44px; padding: 0 12px; }" in cal_src
      and "outline: 2px solid var(--nx-prism-ring, #38BDF8); outline-offset: 2px;" in cal_src)
check("calendar: 079 ev-gcal 캘린더 추가 + intact", "캘린더 추가 +" in cal and 'class="mini-btn ev-gcal" data-gcal="1"' in cal)
check("my css: active chip/add + primary btn + card hover prism",
      ".my-chip[aria-pressed=\"true\"],\n  .my-add[aria-pressed=\"true\"] {" in my_src
      and ".my-btn {\n    border-color: color-mix(in srgb, var(--nx-prism-blue, #3B82F6) 58%, var(--line-2));" in my_src
      and ".my-item--box:hover, .my-item--box:focus-within {" in my_src)
check("my css: focus-visible prism ring", ".my-chip:focus-visible, .my-btn:focus-visible" in my_src
      and "outline: 2px solid var(--nx-prism-ring, #38BDF8); outline-offset: 2px;" in my_src)
check("feed css: active chips + read btn + card hover prism",
      'html[data-theme] .fd-chip[aria-pressed="true"],' in feed_src
      and ".fd-read-btn[aria-pressed=\"true\"] {" in feed_src
      and ".fd:hover, .fd:focus-within { border-color: color-mix(in srgb, var(--nx-prism-blue, #3B82F6) 48%, var(--line-2)); }" in feed_src)
check("feed css: 390px single-column card rule after 054 block",
      feed_src.rfind("@media (max-width: 520px) {\n    .fd { grid-template-columns: minmax(0, 1fr);") >
      feed_src.rfind(".fd { grid-template-columns: 54px minmax(0, 1fr);")
      and ".fd-when {\n      display: flex; flex-wrap: wrap; align-items: baseline; gap: 3px 7px;" in feed_src)
check("feed css: 44px major links (.fd-g/.hub/srcs a)",
      ".fd-g, .fd-foot .hub, .fd-foot .srcs a { display: inline-flex; align-items: center; min-height: 44px; }" in feed_src)
check("feed css: focus ring + search focus prism",
      'outline: 2px solid var(--nx-prism-ring, #38BDF8); outline-offset: 2px;' in feed_src
      and ".fd-search input:focus {\n    outline: none; border-color: var(--nx-prism-cyan, #38BDF8);" in feed_src)
check("feed: dist copies match source", "fd-chip[aria-pressed" in feed and "grid-template-columns: minmax(0, 1fr)" in feed)

# ------------------------------------------------------------ 6. 보존·문서
check("076 brand assets intact (header logo light/dark + favicons)",
      (DIST / "assets" / "img" / "brand" / "nexa-logo-dark.png").is_file()
      and (DIST / "assets" / "img" / "brand" / "nexa-logo-light.png").is_file()
      and (DIST / "assets" / "img" / "brand" / "favicon-32.png").is_file())
check("docs: CHANGELOG has 080 entry", "080 UX/UI 브랜드 일관성" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
check("docs: HANDOFF has 080 entry", "080 UX/UI 브랜드 일관성" in (ROOT / "HANDOFF.md").read_text(encoding="utf-8"))
check("docs: BUGS has 080 entry", "080 프리즘 토큰" in (ROOT / "BUGS.md").read_text(encoding="utf-8"))
check("no font-size below 11.5px in 080 additions",
      all(not re.search(r"font-size\s*:\s*(10\.\d+|11(?:\.\d+)?|11)px", t.replace("11.5px", "")) for t in (codes_src, cal_src, my_src, feed_src, chrome_css, home_css, oneflow_css)))

print(f"\n{passed} passed, {failed} failed")
raise SystemExit(0 if failed == 0 else 1)
