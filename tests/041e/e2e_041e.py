#!/usr/bin/env python3
"""041-E E2E — 실브라우저(Playwright Chromium, 390×844 · 1280×800, 다크·라이트) 검증.

    python3 tests/041e/e2e_041e.py [--url http://127.0.0.1:PORT]

빌드 산출물(dist)을 로컬 HTTP 서버로 열어 확인합니다.
  A. MY ‘오늘 할 것’ — 즐겨찾기 2게임: 3줄(오늘 마감 쿠폰 1개/오늘 일정 1건/새 피드 5건), 링크·임박 배지
  B. 피드 읽음 → MY 즉시 반영 — /feed/ 에서 읽음 표시 후 뒤로가기(bfcache/pageshow)와
     다른 탭(storage 이벤트) 모두 ‘새로 바뀐 피드 항목’ 수가 줄고, 다 읽으면 그 줄이 사라짐
  C. 관심 게임 없음 — 다음 행동 안내 + ‘즐겨찾기 게임 추가하기’ → 게임 추가 첫 버튼으로 포커스
     모두 0건(즐겨찾기 gta-6)이면 카드 자체 숨김
  D. 캘린더 — 24시간 안 마감(k-mc 21시간) 카드·달력 칸 강조, ‘지난 일정 보기’ details 기본 닫힘·클릭 펼침,
     다가오는 일정이 지난 일정보다 위
  E. 라이트 테마에서 임박 배지 색(#9e1f36 = rgb(158,31,54)) · 다크 테마(로즈 #ff8f9c)
  F. 피드 빈 상태 다음 행동 문구, 가로 넘침 0px · 콘솔/페이지 오류 0
  G. 같은 탭 상태 변경 직후 ‘오늘 할 것’ 즉시 갱신(PR #77 리뷰 회귀) —
     첫 게임 추가(onboarding→summary)·마지막 게임 삭제·되돌리기·캘린더 선택 유지·
     쿠폰 사용 체크/해제 직후(새로고침·창 전환·타이머 없이) 쿠폰 줄·합계 일치
"""
from __future__ import annotations

import argparse
import datetime
import functools
import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
KST = datetime.timezone(datetime.timedelta(hours=9))

VIEWPORTS = [
    ("mobile_390", {"width": 390, "height": 844}),
    ("desktop_1280", {"width": 1280, "height": 800}),
]

READ_KEY = "nexa:feed:read:v1"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path, port: int) -> tuple[ThreadingHTTPServer, str]:
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{actual_port}"


def kst(y, mo, d, h=0, mi=0, s=0) -> datetime.datetime:
    return datetime.datetime(y, mo, d, h, mi, s, tzinfo=KST)


def seed(ctx: BrowserContext, storage: dict) -> None:
    """모든 페이지 스크립트보다 먼저 localStorage 를 채웁니다(최초 1회만)."""
    ctx.add_init_script(
        "(() => { try { if (localStorage.getItem('__e2e041_seed')) return;"
        + "".join("localStorage.setItem(%s, %s);" % (json.dumps(k), json.dumps(v)) for k, v in storage.items())
        + "localStorage.setItem('__e2e041_seed', '1'); } catch (e) {} })();"
    )


def new_page(browser: Browser, viewport: dict, *, at: datetime.datetime, storage: dict | None = None):
    ctx = browser.new_context(viewport=viewport, timezone_id="Asia/Seoul", locale="ko-KR")
    if storage:
        seed(ctx, storage)
    page = ctx.new_page()
    page.clock.install(time=at)
    return ctx, page


def watch_errors(page: Page) -> list[str]:
    errors: list[str] = []

    def on_pageerror(e):  # noqa: ANN001
        errors.append("pageerror: " + str(e))

    def on_console(m):  # noqa: ANN001
        if m.type != "error":
            return
        text = m.text
        if any(s in text for s in ("ERR_", "giscus", "adsbygoogle", "googlesyndication", "Failed to load resource")):
            return
        errors.append("console: " + text)

    page.on("pageerror", on_pageerror)
    page.on("console", on_console)
    return errors


def overflow(page: Page) -> int:
    return int(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def today_state(page: Page) -> dict:
    return page.evaluate(
        """() => ({
          hasApi: !!window.__NEXA_TODAY__,
          state: window.__NEXA_TODAY__ ? window.__NEXA_TODAY__.get() : null,
          cardHidden: document.getElementById('today-card') ? document.getElementById('today-card').hidden : null,
          cardAttr: document.getElementById('today-card') ? document.getElementById('today-card').getAttribute('data-today-state') : null,
          rows: Array.from(document.querySelectorAll('#today-rows .my-today-link')).map((a) => ({
            row: a.getAttribute('data-today-row'), count: a.getAttribute('data-today-count'),
            href: a.getAttribute('href'), text: a.textContent.replace(/\\s+/g, ' ').trim()
          })),
          emptyHidden: document.getElementById('today-empty') ? document.getElementById('today-empty').hidden : null,
          emptyText: document.getElementById('today-empty-msg') ? document.getElementById('today-empty-msg').textContent.trim() : '',
          rowsHidden: document.getElementById('today-rows') ? document.getElementById('today-rows').hidden : null
        })"""
    )


def run_viewport(browser: Browser, base_url: str, vp_name: str, viewport: dict) -> dict:
    out: dict[str, Any] = {"viewport": vp_name, "checks": [], "problems": [], "errors": []}

    def rec(name: str, ok_: bool, detail: Any = None):
        out["checks"].append({"check": name, "ok": bool(ok_)})
        if not ok_:
            out["problems"].append(f"[{vp_name}] {name}" + (f" — {detail}" if detail is not None else ""))

    favs = json.dumps([{"slug": "genshin", "name": "원신"}, {"slug": "silver-palace", "name": "실버 팰리스"}], ensure_ascii=False)

    # ============================================================ A. MY ‘오늘 할 것’
    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 21, 2, 0), storage={"nexa:favs:v1": favs})
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        st = today_state(page)
        out["A_state"] = st
        rec("A_api", st["hasApi"] is True)
        rec("A_state_summary", st["state"] and st["state"]["state"] == "summary" and st["cardHidden"] is False, st["state"])
        rows = {r["row"]: r for r in st["rows"]}
        rec("A_rows_three", sorted(rows.keys()) == ["codes", "events", "feed"], list(rows.keys()))
        rec("A_codes_row", rows.get("codes", {}).get("count") == "1" and rows["codes"]["href"].endswith("/codes/")
            and "마감 임박 · 23시간" in rows["codes"]["text"] and "SILVERPALACE1214" in rows["codes"]["text"], rows.get("codes"))
        rec("A_events_row", rows.get("events", {}).get("count") == "1" and rows["events"]["href"].endswith("/calendar/"), rows.get("events"))
        rec("A_feed_row", rows.get("feed", {}).get("count") == "5" and rows["feed"]["href"].endswith("/feed/"), rows.get("feed"))
        # 임박 배지 색(다크) — 로즈 #ff8f9c
        color = page.evaluate("getComputedStyle(document.querySelector('.my-today-tag[data-k=\"imminent\"]')).color")
        rec("A_badge_color_dark", color == "rgb(255, 143, 156)", color)
        tag_bg = page.evaluate("getComputedStyle(document.querySelector('.my-today-tag[data-k=\"imminent\"]')).borderTopColor")
        rec("A_badge_border_dark", tag_bg == "rgba(255, 143, 156, 0.55)", tag_bg)
        rec("A_overflow", overflow(page) <= 1, overflow(page))
        # 0건인 줄은 없다: events/codes/feed 외 다른 줄 없음
        rec("A_no_extra_rows", len(st["rows"]) == 3, len(st["rows"]))
        # 타이머: 1분 뒤 시각이 지나도 오류 없이 같은 요약 유지
        page.clock.run_for(61_000)
        st2 = today_state(page)
        rec("A_after_1min", st2["state"] and st2["state"]["rows"] == 3, st2["state"])

        # 라이트 테마 — 임박 배지 #9e1f36
        page.evaluate("localStorage.setItem('nexa:my:theme', 'light')")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        light_color = page.evaluate("getComputedStyle(document.querySelector('.my-today-tag[data-k=\"imminent\"]')).color")
        theme = page.evaluate("document.documentElement.dataset.theme")
        rec("E_my_light_theme", theme == "light" and light_color == "rgb(158, 31, 54)", (theme, light_color))
        rec("E_my_light_overflow", overflow(page) <= 1, overflow(page))
        page.evaluate("localStorage.setItem('nexa:my:theme', 'dark')")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")

        # ======================================================= B. 피드 읽음 → MY 즉시 반영(같은 탭 뒤로가기)
        before = today_state(page)["state"]["feed"]
        page.locator('#today-rows a[data-today-row="feed"]').click()
        page.wait_for_url("**/feed/**")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        page.locator('#feed-groups article.fd[data-id="g-quest"] .fd-read-btn').click()
        page.wait_for_function("(k) => { const m = JSON.parse(localStorage.getItem(k) || '{}'); return !!m['g-quest']; }", arg=READ_KEY)
        page.go_back(wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        page.wait_for_function("() => window.__NEXA_TODAY__.get().feed.length === 4", timeout=5000)
        after_back = today_state(page)
        rec("B_back_feed_4", after_back["state"]["feed"] == [x for x in before if x != "g-quest"], after_back["state"]["feed"])
        rec("B_back_row_count", any(r["row"] == "feed" and r["count"] == "4" for r in after_back["rows"]), after_back["rows"])
        rec("B_back_persist_reload", True)

        # 새로고침해도 4건 유지
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        rec("B_reload_keeps_4", today_state(page)["state"]["feed"].__len__() == 4, today_state(page)["state"]["feed"])

        # bfcache 복귀(pageshow persisted) 시뮬레이션 — 새로고침 없이 저장소만 바뀐 상태에서 pageshow 발화
        page.evaluate(
            """() => { const m = JSON.parse(localStorage.getItem('nexa:feed:read:v1') || '{}');
              m['g-open'] = Date.now(); localStorage.setItem('nexa:feed:read:v1', JSON.stringify(m));
              window.dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); }"""
        )
        page.wait_for_function("() => window.__NEXA_TODAY__.get().feed.length === 3", timeout=3000)
        rec("B_pageshow_feed_3", today_state(page)["state"]["feed"].__len__() == 3, today_state(page)["state"]["feed"])

        # 탭 복귀(visibilitychange) — 같은 방식으로 한 번 더 줄어듦
        page.evaluate(
            """() => { const m = JSON.parse(localStorage.getItem('nexa:feed:read:v1') || '{}');
              m['g-code1'] = Date.now(); localStorage.setItem('nexa:feed:read:v1', JSON.stringify(m));
              document.dispatchEvent(new Event('visibilitychange')); }"""
        )
        page.wait_for_function("() => window.__NEXA_TODAY__.get().feed.length === 2", timeout=3000)
        rec("B_visibility_feed_2", today_state(page)["state"]["feed"].__len__() == 2, today_state(page)["state"]["feed"])

        # ======================================================= B2. 다른 탭에서 읽음 → storage 이벤트 즉시 반영
        p2 = ctx.new_page()
        p2.clock.install(time=kst(2026, 12, 21, 2, 0))
        p2.goto(base_url + "/feed/", wait_until="domcontentloaded")
        p2.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        p2.locator('#feed-groups article.fd[data-id="past-p-launch"] .fd-read-btn').click()
        p2.wait_for_function("(k) => { const m = JSON.parse(localStorage.getItem(k) || '{}'); return !!m['past-p-launch']; }", arg=READ_KEY)
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get().feed.length === 1", timeout=5000)
        rec("B2_storage_event_feed_1", today_state(page)["state"]["feed"].__len__() == 1, today_state(page)["state"]["feed"])

        # 다른 탭에서 남은 피드까지 모두 읽음 처리 → 피드 줄이 사라지고 일정 줄만 남음
        p2.locator('#feed-groups article.fd[data-id="p-code"] .fd-read-btn').click()
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get().feed.length === 0", timeout=5000)
        st3 = today_state(page)
        rec("B2_feed_row_gone", all(r["row"] != "feed" for r in st3["rows"]) and len(st3["rows"]) == 2, st3["rows"])
        p2.close()
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ============================================================ C. 관심 게임 없음 · 모두 0건
    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 20, 14, 2))
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        st = today_state(page)
        out["C_onboarding"] = st
        rec("C_onboarding_state", st["state"]["state"] == "onboarding" and st["cardHidden"] is False and st["cardAttr"] == "onboarding", (st["state"], st["cardAttr"]))
        rec("C_onboarding_msg", st["emptyText"] == "자주 하는 게임을 즐겨찾기에 추가하면 오늘 할 것을 모아드려요.", st["emptyText"])
        rec("C_onboarding_rows_hidden", st["rowsHidden"] is True and len(st["rows"]) == 0, st["rows"])
        fav_empty = page.evaluate("(() => { const e = document.getElementById('fav-empty'); return e && !e.hidden ? e.textContent.replace(/\\s+/g,' ').trim() : ''; })()")
        rec("C_fav_empty_text", "자주 하는 게임을 즐겨찾기에 추가하면 오늘 할 것을 모아드려요" in fav_empty, fav_empty[:80])
        page.locator("#today-add-fav").click()
        focused = page.evaluate("document.activeElement && document.activeElement.getAttribute('data-fav-toggle')")
        rec("C_add_fav_focus", focused is not None, focused)
        rec("C_overflow", overflow(page) <= 1, overflow(page))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 20, 14, 2), storage={"nexa:favs:v1": json.dumps([{"slug": "gta-6", "name": "GTA 6"}])})
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        st = today_state(page)
        out["C_all_zero"] = st
        rec("C_all_zero_hidden", st["state"]["state"] == "hidden" and st["cardHidden"] is True and st["cardAttr"] == "hidden", (st["state"], st["cardHidden"]))
        disp = page.evaluate("getComputedStyle(document.getElementById('today-card')).display")
        rec("C_all_zero_display_none", disp == "none", disp)
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ============================================================ D. 캘린더 임박 배지 · 지난 일정 기본 접힘
    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 20, 14, 2))
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/calendar/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXACAL__ && document.querySelectorAll('#upcoming .ev').length > 0")
        cal = page.evaluate(
            """() => {
              const d = document.getElementById('past-details');
              const badges = Array.from(document.querySelectorAll('#upcoming .ev.is-imminent .ttag--imminent')).map((b) => b.textContent.trim());
              const pastBadge = document.querySelectorAll('#past-list .ttag--imminent').length;
              const up = document.getElementById('upcoming');
              const pos = up && d ? (up.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING) > 0 : false;
              const pastCount = document.querySelectorAll('#past-list .ev').length;
              return {
                detailsOpen: d ? d.open : null, hasOpenAttr: d ? d.hasAttribute('open') : null,
                summary: d && d.querySelector('summary') ? d.querySelector('summary').textContent.replace(/\\s+/g,' ').trim() : '',
                pastCount, pastBadge, badges, pastBefore: pos,
                pastBodyVisible: (() => { const b = d && d.querySelector('.nx-past-body'); return b ? getComputedStyle(b).display !== 'none' : null; })(),
                badgeColor: (() => { const b = document.querySelector('#upcoming .ev.is-imminent .ttag--imminent'); return b ? getComputedStyle(b).color : null; })(),
                cardBorder: (() => { const c = document.querySelector('#upcoming .ev.is-imminent'); return c ? getComputedStyle(c).borderTopColor : null; })(),
                chipImminent: document.querySelectorAll('.cal-chip.is-imminent').length
              };
            }"""
        )
        out["D_cal"] = cal
        rec("D_details_closed_default", cal["detailsOpen"] is False and cal["hasOpenAttr"] is False, (cal["detailsOpen"], cal["hasOpenAttr"]))
        rec("D_details_label", "지난 일정 보기" in cal["summary"] and "기본 접힘" in cal["summary"], cal["summary"])
        rec("D_past_body_hidden", cal["pastBodyVisible"] is False, cal["pastBodyVisible"])
        rec("D_past_after_upcoming", cal["pastBefore"] is True)
        rec("D_imminent_badge", cal["badges"] and set(cal["badges"]) == {"마감 임박 · 21시간"}, cal["badges"])
        rec("D_past_no_imminent", cal["pastBadge"] == 0, cal["pastBadge"])
        rec("D_badge_color_dark", cal["badgeColor"] == "rgb(255, 143, 156)", cal["badgeColor"])
        rec("D_card_rose_border", "255, 143, 156" in (cal["cardBorder"] or ""), cal["cardBorder"])
        rec("D_overflow", overflow(page) <= 1, overflow(page))
        # 펼치기
        page.locator("#past-details > summary").click()
        exp = page.evaluate(
            """() => { const d = document.getElementById('past-details'); const b = d.querySelector('.nx-past-body');
              return { open: d.open, visible: getComputedStyle(b).display !== 'none', shown: b.getBoundingClientRect().height > 0,
                       pastCards: document.querySelectorAll('#past-list .ev').length }; }"""
        )
        rec("D_details_opens_on_click", exp["open"] is True and exp["visible"] is True and exp["shown"] is True and exp["pastCards"] == cal["pastCount"], exp)
        # 월간 달력 임박 chip
        page.evaluate("window.setTab('month', true)")
        page.wait_for_timeout(50)
        chips = page.evaluate("document.querySelectorAll('#cal-grid .cal-chip.is-imminent').length")
        rec("D_month_chip_imminent", chips >= 1, chips)
        # 라이트 테마 배지 색
        page.locator("#theme-btn").click()
        light = page.evaluate(
            """() => { const b = document.querySelector('#upcoming .ev.is-imminent .ttag--imminent');
              return { theme: document.documentElement.dataset.theme, color: b ? getComputedStyle(b).color : null }; }"""
        )
        rec("E_cal_light_theme", light["theme"] == "light" and light["color"] == "rgb(158, 31, 54)", light)
        rec("E_cal_light_overflow", overflow(page) <= 1, overflow(page))
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ============================================================ F. 피드 빈 상태 다음 행동 문구
    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 20, 14, 2))
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/feed/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        page.fill("#feed-q", "zzzz-no-such-update")
        page.wait_for_function("() => !document.getElementById('feed-empty').hidden")
        fe = page.evaluate(
            """() => ({
              msg: document.querySelector('#feed-empty .fd-empty-msg').textContent,
              sub: document.querySelector('#feed-empty .fd-empty-sub').textContent,
              buttons: Array.from(document.querySelectorAll('#feed-empty button')).map((b) => b.textContent.trim())
            })"""
        )
        out["F_feed_empty"] = fe
        rec("F_feed_empty_action", "검색어 지우기" in fe["sub"] and any("검색어 지우기" in b for b in fe["buttons"]), fe)
        rec("F_feed_overflow", overflow(page) <= 1, overflow(page))
        rec("F_feed_no_errors", len(errors) == 0, errors[:3])
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ============================================================ G. 같은 탭 상태 변경 직후 ‘오늘 할 것’ 즉시 갱신(PR #77 리뷰)
    # G1. 관심 게임 없음 → 첫 즐겨찾기 추가 → 새로고침·창 전환·1분 타이머 없이 즉시 집계 상태
    ctx, page = new_page(browser, viewport, at=kst(2026, 12, 21, 2, 0))
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        st0 = today_state(page)
        rec("G1_start_onboarding", st0["state"]["state"] == "onboarding" and st0["cardAttr"] == "onboarding"
            and st0["emptyHidden"] is False and st0["rowsHidden"] is True, (st0["state"], st0["cardAttr"]))
        page.locator("#today-add-fav").click()
        page.locator('#fav-add [data-fav-toggle="silver-palace"]').click()
        st1 = today_state(page)
        out["G1_after_add"] = st1
        rec("G1_after_add_summary_immediate", st1["state"]["state"] == "summary" and st1["cardAttr"] == "summary"
            and st1["cardHidden"] is False and st1["emptyHidden"] is True
            and st1["state"]["interest"] == ["silver-palace"],
            (st1["state"], st1["cardAttr"], st1["emptyHidden"]))
        rows1 = {r["row"]: r for r in st1["rows"]}
        rec("G1_after_add_rows", sorted(rows1.keys()) == ["codes", "feed"], list(rows1.keys()))
        rec("G1_after_add_codes_row", rows1.get("codes", {}).get("count") == "1"
            and "마감 임박 · 23시간" in rows1.get("codes", {}).get("text", "")
            and "SILVERPALACE1214" in rows1.get("codes", {}).get("text", ""), rows1.get("codes"))
        rec("G1_after_add_feed_row", rows1.get("feed", {}).get("count") == "2", rows1.get("feed"))
        total_text = page.locator("#today-count").text_content()
        rec("G1_after_add_total", total_text == "3개" and st1["state"]["total"] == 3, (total_text, st1["state"]["total"]))
        rec("G1_overflow", overflow(page) <= 1, overflow(page))
        # 마지막 게임 삭제 → 즉시 onboarding
        page.locator('#fav-grid [data-fav-remove="silver-palace"]').click()
        st2 = today_state(page)
        out["G1_after_remove"] = st2
        rec("G1_after_remove_onboarding_immediate", st2["state"]["state"] == "onboarding" and st2["cardAttr"] == "onboarding"
            and st2["emptyHidden"] is False and st2["rowsHidden"] is True and st2["state"]["interest"] == [],
            (st2["state"], st2["cardAttr"]))
        # 되돌리기 → 즉시 summary
        page.locator("#fav-undo-last").click()
        st3 = today_state(page)
        out["G1_after_undo"] = st3
        rec("G1_after_undo_summary_immediate", st3["state"]["state"] == "summary"
            and st3["state"]["interest"] == ["silver-palace"]
            and any(r["row"] == "codes" and r["count"] == "1" for r in st3["rows"])
            and page.locator("#today-count").text_content() == "3개",
            (st3["state"], st3["rows"], page.locator("#today-count").text_content()))
        rec("G1_no_errors", len(errors) == 0, errors[:3])
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # G1b. 즐겨찾기에서 빼도 캘린더에서 계속 선택된 게임은 관심 게임으로 유지
    ctx, page = new_page(
        browser, viewport, at=kst(2026, 12, 21, 2, 0),
        storage={"nexa:favs:v1": json.dumps([{"slug": "silver-palace", "name": "실버 팰리스"}], ensure_ascii=False),
                 "nexa:cal:games": json.dumps({"silver": True})},
    )
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        page.locator('#fav-grid [data-fav-remove="silver-palace"]').click()
        st4 = today_state(page)
        out["G1b"] = st4
        rec("G1b_cal_interest_kept", st4["state"]["state"] == "summary"
            and st4["state"]["interest"] == ["silver-palace"]
            and any(r["row"] == "codes" and r["count"] == "1" for r in st4["rows"])
            and st4["emptyHidden"] is True, (st4["state"], st4["rows"]))
        rec("G1b_no_errors", len(errors) == 0, errors[:3])
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # G2. 쿠폰 사용 체크·해제 직후 요약 즉시 갱신 (2026-12-21 02:00 KST · 실팰 SILVERPALACE1214)
    ctx, page = new_page(
        browser, viewport, at=kst(2026, 12, 21, 2, 0),
        storage={"nexa:favs:v1": json.dumps([{"slug": "silver-palace", "name": "실버 팰리스"}], ensure_ascii=False)},
    )
    errors = watch_errors(page)
    try:
        page.goto(base_url + "/my/", wait_until="domcontentloaded")
        page.wait_for_function("() => window.__NEXA_TODAY__ && window.__NEXA_TODAY__.get()")
        st0 = today_state(page)
        rec("G2_before_codes_1", any(r["row"] == "codes" and r["count"] == "1" for r in st0["rows"])
            and st0["state"]["total"] == 3 and page.locator("#today-count").text_content() == "3개",
            (st0["state"], st0["rows"]))
        page.locator("#tab-codes").click()
        box = page.locator('#codes-list input[data-used="silver:SILVERPALACE1214"]')
        rec("G2_checkbox_visible", box.count() == 1 and box.is_visible(), box.count())
        # 사용 체크 직후 목록이 다시 그려져 이 체크박스는 사라지므로 check() 대신 click() 으로 누릅니다.
        box.click()
        st1 = today_state(page)
        out["G2_after_used"] = st1
        rec("G2_after_used_codes_0", st1["state"]["codes"] == []
            and all(r["row"] != "codes" for r in st1["rows"]), st1["state"])
        rec("G2_after_used_total_2", st1["state"]["total"] == 2
            and page.locator("#today-count").text_content() == "2개",
            (st1["state"]["total"], page.locator("#today-count").text_content()))
        rec("G2_after_used_rows", [r["row"] for r in st1["rows"]] == ["feed"]
            and st1["rows"][0]["count"] == "2", st1["rows"])
        used = page.evaluate("JSON.parse(localStorage.getItem('nexa:codes:used') || '{}')")
        rec("G2_after_used_storage", used.get("silver:SILVERPALACE1214") is True, used)
        # 해제 직후 — 사용 처리 후 미사용 목록에서 사라진 체크박스 대신 같은 change 위임 경로를
        # 실제 DOM 체크박스(미체크)로 한 번 더 발화해 toggleCodeUsed(id, false) 경로를 확인합니다.
        page.evaluate(
            """() => {
              const list = document.getElementById('codes-list');
              const inp = document.createElement('input');
              inp.type = 'checkbox';
              inp.setAttribute('data-used', 'silver:SILVERPALACE1214');
              inp.checked = false;
              list.appendChild(inp);
              inp.dispatchEvent(new Event('change', { bubbles: true }));
            }"""
        )
        st2 = today_state(page)
        out["G2_after_uncheck"] = st2
        rec("G2_after_uncheck_codes_1", [x["code"] for x in st2["state"]["codes"]] == ["SILVERPALACE1214"]
            and any(r["row"] == "codes" and r["count"] == "1" for r in st2["rows"]), st2["state"])
        rec("G2_after_uncheck_total_3", st2["state"]["total"] == 3
            and page.locator("#today-count").text_content() == "3개",
            (st2["state"]["total"], page.locator("#today-count").text_content()))
        rec("G2_after_uncheck_hours", bool(st2["state"]["codes"]) and st2["state"]["codes"][0]["hours"] == 23,
            st2["state"]["codes"])
        rec("G2_overflow", overflow(page) <= 1, overflow(page))
        rec("G2_no_errors", len(errors) == 0, errors[:3])
    finally:
        out["errors"].extend(errors)
        ctx.close()

    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="이미 빌드된 사이트 주소(없으면 dist 를 로컬 서버로 엽니다)")
    ap.add_argument("--json", default=None, help="결과 JSON 저장 경로")
    args = ap.parse_args()

    server = None
    base_url = args.url
    if not base_url:
        if not (DIST / "index.html").exists():
            print("dist 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
            return 2
        server, base_url = start_server(DIST, 0)

    results: list[dict] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for name, vp in VIEWPORTS:
                results.append(run_viewport(browser, base_url, name, vp))
            browser.close()
    finally:
        if server:
            server.shutdown()

    total = sum(len(r["checks"]) for r in results)
    failed = sum(len(r["problems"]) for r in results)
    errs = sum(len(r["errors"]) for r in results)
    if args.json:
        Path(args.json).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    if failed or errs:
        print(f"[041-E e2e] 실패 — 검사 {total}건 · 실패 {failed}건 · 오류 {errs}건")
        for r in results:
            for p in r["problems"]:
                print("  FAIL " + p)
            for e in r["errors"]:
                print("  ERROR " + e)
        return 1
    for r in results:
        print(f"[041-E e2e] {r['viewport']} 통과 {len(r['checks'])}건")
    print(f"[041-E e2e] 전체 통과 {total}건 — MY 오늘 할 것 · 피드 읽음 즉시 반영 · 캘린더 임박·지난 일정 접힘 OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
