#!/usr/bin/env python3
"""업무 034-D Playwright 실측 — MY(/my/) 게임 비서의 날짜만 있는 일정 당일 유지.

    python3 tests/034d/e2e_advisor_date_only.py [dist 경로] [--shots 출력폴더]

선행: python3 scripts/build.py --clean (로컬 dist 빌드; 커밋 전 git restore dist/)
Playwright Chromium 필요(로컬 검증용 — CI의 Build and test에는 포함되지 않음).

고정 시각(브라우저 Date 주입) × 뷰포트(390×844 · 1280×800):
  A. 날짜만 있는 일정(EVENTS t-patch, start "2026-12-16")은 당일 00:01·13:00·23:59 KST에
     일반 일정 목록(#events-list)과 게임 비서 일정 목록(#adv-events)에 모두 보인다.
  B. 같은 일정은 익일 00:00:00 KST에는 두 목록 모두에서 빠진다.
  C. 시각 지정 일정(EVENTS g-maint, start "2026-12-16T07:00")은 비서에서 06:59:59까지 보이고
     07:00:01에는 빠진다(기존 정확 시각 기준 유지).
  D. 날짜만 있는 출시 일정(EVENTS a-release, start "2027-01-15")도 당일 00:01 비서에 보인다.
  + 모든 화면 가로 넘침 0px, 콘솔/페이지 오류 0.
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DIST = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else ROOT / "dist"
SHOTS = None
if "--shots" in sys.argv:
    SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1])
    SHOTS.mkdir(parents=True, exist_ok=True)
PORT = 8797
BASE = f"http://127.0.0.1:{PORT}"
VIEWPORTS = [(390, 844), (1280, 800)]
KST = timezone(timedelta(hours=9))

DATE_ONLY_TITLE = "롤토체스 19.2 패치 적용"
TIMED_TITLE = "원신 7.3 「그녀가 사랑한 세상」 업데이트 점검"
RELEASE_TITLE = "무한대(ANANTA) 전 세계 동시 출시 예정"

problems: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if not cond:
        problems.append(f"{name}: {detail}")


def kst_ms(y: int, mo: int, d: int, h: int, mi: int, s: int = 0, ms: int = 0) -> int:
    return int(datetime(y, mo, d, h, mi, s, ms * 1000, tzinfo=KST).timestamp() * 1000)


def wait_server() -> None:
    for _ in range(120):
        try:
            urllib.request.urlopen(f"{BASE}/ko/")
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("server not ready")


# 브라우저 시계를 고정 시각으로 고정합니다(페이지 스크립트 실행 전 주입).
FAKE_DATE_JS = """
(function () {
  var FIXED = __FIXED__;
  var RealDate = Date;
  function FakeDate(a, b, c, d, e, f, g) {
    if (!(this instanceof FakeDate)) return new RealDate(FIXED).toString();
    if (arguments.length === 0) return new RealDate(FIXED);
    if (arguments.length === 1) return new RealDate(a);
    var args = [a, b];
    for (var i = 2; i < arguments.length; i++) args.push(arguments[i]);
    return new (Function.prototype.bind.apply(RealDate, [null].concat(args)))();
  }
  FakeDate.prototype = RealDate.prototype;
  FakeDate.now = function () { return FIXED; };
  FakeDate.UTC = RealDate.UTC;
  FakeDate.parse = RealDate.parse;
  window.Date = FakeDate;
})();
"""


def attach_errors(pg, bucket: list) -> None:
    def on_console(m):
        if m.type == "error":
            txt = m.text
            loc = (m.location or {}).get("url", "") if isinstance(m.location, dict) else ""
            blob = txt + " " + loc
            if any(x in blob for x in ["giscus", "googlesyndication", "adsbygoogle", "doubleclick", "google-analytics"]):
                return
            bucket.append("console: " + txt + " @ " + loc)
    pg.on("console", on_console)
    pg.on("pageerror", lambda e: bucket.append("pageerror: " + str(e)))


def my_snap(pg) -> dict:
    return pg.evaluate("""() => {
      function txt(id) { const e = document.getElementById(id); return e ? (e.innerText || e.textContent || '').trim() : ''; }
      function rows(id) { const e = document.getElementById(id); return e ? Array.from(e.querySelectorAll(':scope > li')).map(li => (li.innerText || '').replace(/\\s+/g, ' ').trim()) : []; }
      return {
        generalRows: rows('events-list'),
        advisorRows: rows('adv-events'),
        advisorEmptyHidden: (() => { const e = document.getElementById('adv-events-empty'); return e ? !!e.hidden : null; })(),
        advisorHeadline: txt('adv-headline'),
        advisorTabCount: txt('tab-n-advisor'),
        eventsCount: txt('events-count'),
        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        title: document.title
      };
    }""")


def shot(pg, tag: str) -> None:
    if SHOTS:
        pg.screenshot(path=str(SHOTS / f"{tag}.jpg"), type="jpeg", quality=70)


def has_title(rows: list, title: str) -> bool:
    return any(title in r for r in rows)


def open_my(browser, vw: int, vh: int, now_ms: int, errors: list):
    ctx = browser.new_context(viewport={"width": vw, "height": vh}, locale="ko-KR", timezone_id="Asia/Seoul")
    ctx.add_init_script(FAKE_DATE_JS.replace("__FIXED__", str(now_ms)))
    pg = ctx.new_page()
    attach_errors(pg, errors)
    pg.goto(f"{BASE}/my/", wait_until="networkidle")
    return ctx, pg


def run_viewport(browser, vw: int, vh: int) -> None:
    tag = f"{vw}x{vh}"
    errs: list = []

    # ---------------- A. 날짜만 있는 일정: 당일 00:01 · 13:00 · 23:59
    for label, ms in [
        ("00:01", kst_ms(2026, 12, 16, 0, 1)),
        ("13:00", kst_ms(2026, 12, 16, 13, 0)),
        ("23:59", kst_ms(2026, 12, 16, 23, 59)),
    ]:
        ctx, pg = open_my(browser, vw, vh, ms, errs)
        s = my_snap(pg)
        check(f"{tag} A[{label}]: 일반 목록에 날짜만 일정", has_title(s["generalRows"], DATE_ONLY_TITLE), str(s["generalRows"][:4]))
        check(f"{tag} A[{label}]: 비서 목록에 날짜만 일정", has_title(s["advisorRows"], DATE_ONLY_TITLE), str(s["advisorRows"]))
        check(f"{tag} A[{label}]: 비서 빈 안내 숨김", s["advisorEmptyHidden"] is True, str(s["advisorEmptyHidden"]))
        check(f"{tag} A[{label}]: 넘침 0", s["overflow"] == 0, str(s["overflow"]))
        if label == "00:01":
            # 비서 탭을 실제로 눌러도 같은 결과인지 확인.
            pg.locator("#tab-advisor").click()
            pg.wait_for_timeout(120)
            s2 = my_snap(pg)
            check(f"{tag} A[00:01 탭 클릭]: 비서 목록에 날짜만 일정", has_title(s2["advisorRows"], DATE_ONLY_TITLE), str(s2["advisorRows"]))
            check(f"{tag} A[00:01 탭 클릭]: 비서 탭 선택", pg.locator("#tab-advisor").get_attribute("aria-selected") == "true", "")
            shot(pg, f"{tag}-advisor-0001")
        ctx.close()

    # ---------------- B. 익일 00:00:00 — 두 목록 모두에서 제외
    ctx, pg = open_my(browser, vw, vh, kst_ms(2026, 12, 17, 0, 0), errs)
    s = my_snap(pg)
    check(f"{tag} B[익일 00:00]: 일반 목록에서 제외", not has_title(s["generalRows"], DATE_ONLY_TITLE), str(s["generalRows"][:4]))
    check(f"{tag} B[익일 00:00]: 비서 목록에서 제외", not has_title(s["advisorRows"], DATE_ONLY_TITLE), str(s["advisorRows"]))
    check(f"{tag} B[익일 00:00]: 넘침 0", s["overflow"] == 0, str(s["overflow"]))
    ctx.close()

    # ---------------- C. 시각 지정 일정: 06:59:59 포함 / 07:00:01 제외
    ctx, pg = open_my(browser, vw, vh, kst_ms(2026, 12, 16, 6, 59, 59), errs)
    s = my_snap(pg)
    check(f"{tag} C[06:59:59]: 비서에 시각 지정 일정", has_title(s["advisorRows"], TIMED_TITLE), str(s["advisorRows"]))
    ctx.close()

    ctx, pg = open_my(browser, vw, vh, kst_ms(2026, 12, 16, 7, 0, 1), errs)
    s = my_snap(pg)
    check(f"{tag} C[07:00:01]: 비서에서 시각 지정 일정 제외", not has_title(s["advisorRows"], TIMED_TITLE), str(s["advisorRows"]))
    check(f"{tag} C[07:00:01]: 날짜만 일정은 그대로", has_title(s["advisorRows"], DATE_ONLY_TITLE), str(s["advisorRows"]))
    ctx.close()

    # ---------------- D. 날짜만 있는 출시 일정: 당일 00:01
    ctx, pg = open_my(browser, vw, vh, kst_ms(2027, 1, 15, 0, 1), errs)
    s = my_snap(pg)
    check(f"{tag} D[당일 00:01]: 일반 목록에 출시 일정", has_title(s["generalRows"], RELEASE_TITLE), str(s["generalRows"][:4]))
    check(f"{tag} D[당일 00:01]: 비서 목록에 출시 일정", has_title(s["advisorRows"], RELEASE_TITLE), str(s["advisorRows"]))
    shot(pg, f"{tag}-advisor-release-day")
    ctx.close()

    check(f"{tag} 콘솔/페이지 오류 0", len(errs) == 0, str(errs[:5]))


def main() -> int:
    if not (DIST / "my" / "index.html").exists():
        print("dist/my/index.html 이 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
        return 2
    proc = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
                            cwd=str(DIST), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_server()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for vw, vh in VIEWPORTS:
                run_viewport(browser, vw, vh)
            browser.close()
    finally:
        proc.terminate()
    if problems:
        print(f"[034-D E2E] 실패 {len(problems)}건")
        for p in problems:
            print("  -", p)
        return 1
    print("[034-D E2E] 모두 통과 — 날짜만 있는 일정 당일 00:01·13:00·23:59 유지, 익일 00:00 제외, 시각 지정 07:00:01 제외 · 390×844 · 1280×800 · 넘침 0px · 오류 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
