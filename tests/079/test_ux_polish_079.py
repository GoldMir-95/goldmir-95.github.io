#!/usr/bin/env python3
"""079 UX 2차 개선 + 만료 제보·만료 확정 데이터 — 정적 검증 (빌드 후 실행).

- /codes/: ?game=<id> 딥링크·주소 동기화, 게임 칩 실시간 미사용 뱃지, 복사 시각 피드백(✓ 복사됨 1.5초)
- /codes/: ‘사용 완료(내가 씀)’ vs ‘만료됨(코드 자체가 죽음)’ 분리 — 로컬 nexa:codes:reportedExpired,
  활성 목록·다음 미사용 바·미사용 집계 제외, 만료탭 하단 ‘만료됨 · 내가 제보’ + 되돌리기,
  토스트 GitHub 이슈 제보 링크(제목·본문 코드명 자동 채움), 복귀 배너 만료됨 버튼
- 공용 데이터: 원신 AZHGG7H2ZQZS·2BJ64QRZ7RT8 만료 확정(EXPIRED 이동, 활성 목록에서 제거),
  reportedMap 을 받는 splitCodes/summarize/getEligibleCodes/usedList API
- /calendar/: 구글 캘린더 1클릭 추가 URL 형식(action=TEMPLATE&text&dates&details&location&ctz),
  남은 일정 카드 ‘캘린더 추가 +’·다음 일정 레일 ‘캘린더 +’, 지난 일정 카드는 제외
- PC 키보드 단축키: chrome.js(도구 페이지) / 포커스 · Esc 지우기/해제, search.js Esc 2단계 preventDefault
- 모바일 390px: /en/ 카테고리 탭 한 줄 맞춤(≤420px), /my/ 런처·링크형 nx-reset·브랜드 44px 터치 타깃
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


codes = (DIST / "codes" / "index.html").read_text(encoding="utf-8")
codes_src = (SITE / "extra" / "codes" / "index.html").read_text(encoding="utf-8")
cal = (DIST / "calendar" / "index.html").read_text(encoding="utf-8")
cal_src = (SITE / "extra" / "calendar" / "index.html").read_text(encoding="utf-8")
my_src = (SITE / "extra" / "my" / "index.html").read_text(encoding="utf-8")
shared_src = (SITE / "static" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
shared_dist = (DIST / "assets" / "js" / "nexa-shared-data.js").read_text(encoding="utf-8")
chrome_src = (SITE / "static" / "js" / "chrome.js").read_text(encoding="utf-8")
search_src = (SITE / "static" / "js" / "search.js").read_text(encoding="utf-8")
home_css = (SITE / "static" / "css" / "nexa-home-dark.css").read_text(encoding="utf-8")
chrome_css = (SITE / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
genshin = (DIST / "genshin" / "index.html").read_text(encoding="utf-8")
genshin_src = (SITE / "extra" / "genshin" / "index.html").read_text(encoding="utf-8")

# ------------------------------------------------------------ /codes/ 1. ?game=
check("codes: game param alias + normalize + read", "GAME_PARAM_ALIAS" in codes and "normalizeGameParam" in codes and "readGameParam" in codes)
check("codes: ?game= URL sync via history.replaceState", "function syncCodeUrl" in codes and "searchParams.set(\"game\"" in codes and "searchParams.delete(\"game\"" in codes)
check("codes: chip click calls syncCodeUrl", "syncCodeUrl();" in codes and "syncCodeUrl" in codes.split("function bindChips")[1])
check("codes: initial url game overrides saved filter", "var urlGame = readGameParam();" in codes and "state.game = urlGame;" in codes)
check("codes: setTab preserves ?game= query", "window.setTab = function" in codes and "url.search + url.hash" in codes)
check("codes: 079 helpers exposed for tests", "readGameParam: readGameParam" in codes and "syncUrl: syncCodeUrl" in codes)

# ------------------------------------------------------------ /codes/ 2. chip 미사용 뱃지
check("codes: chip unused badge markup + data-unused", "co-chip-unused" in codes and "data-unused=" in codes and "미사용 " in codes)
check("codes: chipRow keeps active <small> + separate unused badge", "unusedBadge(\"all\")" in codes and "unusedBadge(g)" in codes)
check("codes: live chip update from setUsedState", "function updateChipsLive" in codes and "updateChipsLive(now);" in codes.split("function setUsedState")[1][:800])
# 141-B: 전부 미사용이어도 배지를 보이고 '미사용 0' 일 때만 숨긴다(079 의 hasUsed 규칙을 141-B 가 대체).
check("codes: unused badge hidden only when unused is 0 (141-B)", "unused > 0 ? '' : ' hidden'" in codes
      and 'if (unused > 0) badge.removeAttribute("hidden")' in codes)
check("codes: unused badge touch/style rule", ".co-chip-unused" in codes and "font-size: 11.5px" in codes.split(".co-chip-unused {")[1][:200])

# ------------------------------------------------------------ /codes/ 3. copy feedback
check("codes: copy flash helper + ✓ 복사됨 + 1.5s", "function flashCopied" in codes and "✓ 복사됨" in codes and "}, 1500);" in codes and "is-copied" in codes)
check("codes: card body click copies code (excluding interactive)", "isInteractiveClick" in codes and "closest(\"li.co\")" in codes and "flashCopied(btn)" in codes)
check("codes: copied button CSS feedback", ".code-btn.is-copied" in codes)

# ------------------------------------------------------------ /codes/ 4. reported expired (079 긴급)
check("codes: reportedExpired localStorage key", "nexa:codes:reportedExpired" in codes and "LS_REPORTED_EXPIRED" in codes)
check("codes: reportedExpired state + shared map passed", "reportedExpired: {}, reportedRev: 0" in codes and "splitCodes(t, state.reportedExpired)" in codes and "summarize(state.used, now, g, state.reportedExpired)" in codes)
check("codes: reportedExpired excluded from next bar & soon rail", "getEligibleCodes(state.used, now || new Date(), state.reportedExpired)" in codes and "getEligibleCodes(state.used, now, state.reportedExpired)" in codes)
check("codes: active card 만료됨 button (distinct from 사용 완료)", "data-mark-expired=\"" in codes and "class=\"co-expired-btn\"" in codes and ">만료됨</button>" in codes)
check("codes: 사용 완료 label explains personal record", "내 계정에서 이미 썼다는 개인 기록" in codes)
check("codes: expired reported card 만료됨 · 내가 제보 + 되돌리기 + GitHub 제보", "만료됨 · 내가 제보" in codes and "data-restore-expired=\"" in codes and "co-report-link" in codes)
check("codes: reported group opens + sorted bottom", "var hasReported = rows.some" in codes and "' open' : ''" in codes and "if (ra !== rb) return ra - rb;" in codes)
check("codes: toast undo + GitHub issue link prefilled", "data-toast-undo-expired" in codes and "data-toast-issue=\"1\"" in codes and "issues/new?title=" in codes and "encodeURIComponent(title)" in codes and "encodeURIComponent(body)" in codes)
check("codes: expiryIssueUrl prefills code + game + date", "function expiryIssueUrl" in codes and "[만료 제보] " in codes and "사용자 실측 — 교환 시 만료됨 표시" in codes)
check("codes: redeem toast has 만료됨 action", "data-toast-expired=\"" in codes and "toast-act--expired" in codes)
check("codes: return banner has 만료됨 button + handler", 'id="co-return-expired"' in codes and "returnExpiredBtn" in codes and "setReportedExpired(p.id, true);" in codes)
check("codes: reported expired toggles renderAllScoped + emits sync", "function setReportedExpired" in codes and "renderAllScoped(new Date());" in codes)
# 265-A 기준선 정합: 문구가 다듬어져 저장 키를 이 문단 안에 직접 쓰지 않는다(키는 페이지 JS 의 LS_REPORTED_EXPIRED 로 존재).
# 의미(사용 완료 = 개인 기록 · 만료됨 = 코드 자체가 죽음 · 만료됨·내가 제보)를 문단에서 확인하고, 저장 키는 페이지 전체에서 확인한다.
_details_seg = codes.split('‘사용 완료’와 ‘만료됨’의 차이')[1][:900]
check("codes: details text distinguishes 사용 완료 vs 만료됨", "내 계정에서 이미 썼다는 개인 기록" in _details_seg and "코드 자체가 죽어" in _details_seg and "만료됨 · 내가 제보" in _details_seg and "nexa:codes:reportedExpired" in codes)
check("codes: cross-tab storage listener for reported key", 'window.addEventListener("storage"' in codes and "e.key !== LS_REPORTED_EXPIRED" in codes)
check("codes: 079 exposes reported helpers", "reportedKey: LS_REPORTED_EXPIRED" in codes and "setReportedExpired: setReportedExpired" in codes and "expiryIssueUrl: expiryIssueUrl" in codes)
check("codes: src & dist aligned (unused/unused-loaded feature present)", "co-chip-unused" in codes_src and "data-mark-expired" in codes_src and "readGameParam" in codes_src)

# ------------------------------------------------------------ shared data: 2 expired codes + reported map API
active_block = shared_src.split("var ACTIVE = [")[1].split("];")[0]
expired_block = shared_src.split("var EXPIRED = [")[1].split("];")[0]
check("shared: AZHGG7H2ZQZS moved to EXPIRED", '"code": "AZHGG7H2ZQZS"' not in active_block and '"code": "AZHGG7H2ZQZS"' in expired_block)
check("shared: 2BJ64QRZ7RT8 moved to EXPIRED", '"code": "2BJ64QRZ7RT8"' not in active_block and '"code": "2BJ64QRZ7RT8"' in expired_block)
check("shared: both marked s=dead with 2026-12-22 사용자 실측", all(('"code": "%s"' % c) in expired_block and '사용자 실측 만료 확인' in expired_block.split('"code": "%s"' % c)[1][:600] for c in ("AZHGG7H2ZQZS", "2BJ64QRZ7RT8")))
check("shared: both dead entries use s dead", all('"s": "dead"' in expired_block.split('"code": "%s"' % c)[1][:200] for c in ("AZHGG7H2ZQZS", "2BJ64QRZ7RT8")))
# 12-23 정합: GENSHINGIFT 는 2026-05-20 사용 한도 도달로 만료가 확인돼 EXPIRED 로 이동(13 → 12 종).
# 261-A(2027-01-01 재점검): QYJWFB784MFL·QYJW92K1DS3X·QYJW21ZVV5Z8·QYJWQVRI39BE·KHTQ9H12ZRJO 5종이 만료 확정으로 EXPIRED 이동 → 남은 7종.
KEEP_ACTIVE_12 = ("GS73XIABBB", "GS73XDGELU", "YSUQJBOHAYII", "GS73XANLRT", "GS73XANALH",
                  "QIZSPTZEZGVG", "IVYY6F3FI6ZM")
check("shared: 12 keep-active codes not marked dead", all(('"code": "%s"' % c) in active_block for c in KEEP_ACTIVE_12))
check("shared: GENSHINGIFT moved to EXPIRED (2026-05-20 사용 한도 도달)", '"code": "GENSHINGIFT"' not in active_block
      and '"code": "GENSHINGIFT"' in expired_block and '"s": "dead"' in expired_block.split('"code": "GENSHINGIFT"')[1][:200])
check("shared: reported key + load/save exported", 'var REPORTED_KEY = "nexa:codes:reportedExpired"' in shared_src and "function loadReportedExpired" in shared_src and "function saveReportedExpired" in shared_src and "reportedKey: REPORTED_KEY" in shared_src)
check("shared: splitCodes/summarize/getEligibleCodes take reportedMap", "function splitCodes(nowDate, reportedMap)" in shared_src and "function summarize(usedMap, nowDate, gameFilter, reportedMap)" in shared_src and "function getEligibleCodes(usedMap, nowDate, reportedMap)" in shared_src)
check("shared: reported status coerced to expired in summarize", 'if (reportedMap && reportedMap[c.g + ":" + c.code] && st !== "expired") st = "expired";' in shared_src)
check("shared: dist copy matches reported API", "nexa:codes:reportedExpired" in shared_dist and "function loadReportedExpired" in shared_dist)

# ------------------------------------------------------------ genshin hub: SSOT 직접 렌더(252-B)
check("genshin hub: 로컬 코드 목록 없음 · SSOT 직접 렌더", "var CODES_OK" not in genshin_src and "splitCodes" in genshin_src and "classifyCodeStatus" in genshin_src)
check("genshin hub: FAQ says AZHGG7H2ZQZS 만료 확인", "AZHGG7H2ZQZS는 2026년 12월 22일 사용자 실측으로 만료가 확인됐습니다" in genshin_src)
check("genshin hub: 만료 코드는 SSOT EXPIRED 에만", all(('\"code\": \"%s\"' % c) in expired_block for c in ("AZHGG7H2ZQZS", "2BJ64QRZ7RT8", "GENSHINGIFT")))

# ------------------------------------------------------------ /calendar/ Google Calendar
check("calendar: googleLink TEMPLATE URL order action/text/dates/details", "params.push(\"action=TEMPLATE\")" in cal and "params.push(\"text=\" + encodeURIComponent(\"[게임] \" + ev.title))" in cal and "params.push(\"dates=\" + compactDT(startD)" in cal and "params.push(\"details=\" + encodeURIComponent(" in cal)
check("calendar: timed uses ctz=Asia/Seoul, all-day uses date range + multi-day end", "if (timed) params.push(\"ctz=\" + encodeURIComponent(TZ))" in cal and "var endBase = ev.end ? toDate(ev.end) : startD;" in cal)
check("calendar: upcoming card label 캘린더 추가 + with data-gcal", 'class="mini-btn ev-gcal" data-gcal="1"' in cal and ">캘린더 추가 +</a>" in cal)
check("calendar: past cards omit google link", "(past ? '' : '<a class=\"mini-btn ev-gcal\"" in cal)
check("calendar: next-list rail has compact 캘린더 + link", 'class="next-gcal" data-gcal="1"' in cal and ">캘린더 +</a>" in cal and ".next-list li .next-gcal" in cal)
check("calendar: googleLink exposed for tests", "window.__nexaGoogleLink = googleLink" in cal and "window.__nexaGoogleLink = googleLink" in cal_src)

# ------------------------------------------------------------ shortcuts
check("chrome.js: slash focuses visible search input on extra pages", "function quickSearchInput" in chrome_src and 'event.key === "/" && !isTyping(event.target)' in chrome_src and "input.focus()" in chrome_src)
check("chrome.js: only extra pages (body without data-page)", 'document.body.hasAttribute("data-page")' in chrome_src)
check("chrome.js: Escape clears search input + dispatches input", 'el.type !== "search"' in chrome_src and 'el.dispatchEvent(new Event("input", { bubbles: true }))' in chrome_src)
check("chrome.js: ignores modifiers + composing/IME", "event.ctrlKey || event.metaKey || event.altKey" in chrome_src and "event.isComposing" in chrome_src)
check("search.js: Escape closes panel with preventDefault (no reopen)", 'event.preventDefault();\n          setExpanded(false);' in search_src)
check("search.js: document Escape closes any open panel (focus outside input)", "closePanel: function () { setExpanded(false); }" in search_src and "b.closePanel()" in search_src)

# ------------------------------------------------------------ mobile polish CSS
check("home css: ≤420px tab padding/gap fits /en/ tabs", re.search(r"@media \(max-width: 420px\)\s*\{[^}]*\.nh-tabs \{ gap: 2px; \}[^}]*\.nh-tabs \[role=\"tab\"\] \{ padding: 0 5px; gap: 3px;", home_css) is not None)
check("chrome css: mobile a.nx-brand/a.nx-reset 44px", "a.nx-brand, a.nx-reset { display: inline-flex; align-items: center; min-height: 44px; }" in chrome_css)
check("my css: mobile launcher links + link nx-reset 44px", ".my-launch-list a { min-height: 44px; padding: 8px 12px; }" in my_src and "a.nx-reset { min-height: 44px; display: inline-flex; align-items: center; }" in my_src)
check("no new font-size below 11.5px in 079 additions", all("font-size: 10.5px" not in t and "font-size: 11px" not in t for t in (codes_src, cal_src, home_css, chrome_css, my_src)))

# ------------------------------------------------------------ docs
changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
handoff = (ROOT / "HANDOFF.md").read_text(encoding="utf-8")
check("docs: CHANGELOG has 079 entry", "079 UX 2차" in changelog)
check("docs: HANDOFF has 079 entry", "079 UX 2차" in handoff)

# 265-A: 스크립트형 테스트를 pytest 가 수집해도 INTERNALERROR(SystemExit) 없이 실행되도록
#   결과 출력·종료 코드는 __main__ 에서만 내고, pytest 진입점은 서브프로세스로 본 스크립트를 돌린다(064f 방식).
if __name__ == "__main__":
    print(f"\n{passed} passed, {failed} failed")
    raise SystemExit(0 if failed == 0 else 1)


def test_ux_polish_079() -> None:
    import subprocess
    import sys
    res = subprocess.run([sys.executable, str(Path(__file__).resolve())], capture_output=True, text=True)
    assert res.returncode == 0, (res.stdout[-2000:] + res.stderr[-500:])
    assert "failed" in res.stdout and " 0 failed" in res.stdout, res.stdout[-500:]
