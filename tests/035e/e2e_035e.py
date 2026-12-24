#!/usr/bin/env python3
"""035-E E2E — 실브라우저(Playwright Chromium, 390×844 · 1280×800) 검증.

    python3 tests/035e/e2e_035e.py [--url http://127.0.0.1:PORT]

빌드 산출물(dist)을 로컬 HTTP 서버로 열어 세 과제를 실제 브라우저에서 확인합니다.
  A. 쿠폰 만료 자동 강등 — 시계를 2026-12-22 00:58:30 KST 로 고정한 뒤 탭 복귀 없이
     2분 전진 → SILVERPALACE1214 가 활성 목록·개수·탭에서 빠져 만료 목록에 한 번만.
     JSON-LD FAQ·noscript 문구가 화면과 같은 기준인지 확인.
  B. 개인화 기본값 — 피드 미설정(전체 게임 일정·안내) vs 명시적 0개(모두 해제 안내),
     캘린더 미설정(viewMode=unset·7개·전체 일정) vs 명시적 0개(none·0개·전용 안내).
  C. 피드 읽음 상태 — 읽음 버튼 클릭·카드 링크 클릭으로 읽음 표시/저장/새로고침 유지,
     손상 값 백업·원본 보존 안내, 저장 실패 시 화면 유지+실패 안내.
     지난 출시 공지(2026-12-14)의 ‘중요 공지’ 배지가 2026-12-22(8일째)에는 사라지고
     예정 출시(ANANTA)는 유지.
가로 넘침 0px · 콘솔/페이지 오류 0(외부 광고·giscus 네트워크 실패 제외)도 확인합니다.
"""
from __future__ import annotations

# 107-A (2026-12-24): SUPERSEDED — 2026-12-19~22 시점의 UI·데이터 스냅샷입니다.
#   피드 #favs-toggle 구조(066-E 이후 변경), 캘린더 7개 게임(현재 8개), SILVERPALACE1214 12-22 만료 고정,
#   JSON-LD ‘2026-12-21 14:12’ 고정 등이 089·096-A 이후 화면과 맞지 않아 폐기합니다.
#   같은 규칙은 tests/035e/verify_coupon_timer_035e.py · verify_feed_read_035e.py · tests/094a/ ·
#   tests/run_js_tests.py 가 검증합니다. 원본 실행이 필요하면 --legacy-run.
import sys as _sys
if "--legacy-run" not in _sys.argv:
    print("[035-E e2e] SUPERSEDED — 107-A: 2026-12-21 스냅샷 e2e 폐기. "
          "대체: tests/035e/verify_*.py · tests/094a/ · tests/run_js_tests.py (원본 실행: --legacy-run)")
    raise SystemExit(0)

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


def new_page(browser: Browser, viewport: dict, *, at: datetime.datetime) -> tuple[BrowserContext, Page, list[str]]:
    ctx = browser.new_context(viewport=viewport, timezone_id="Asia/Seoul", locale="ko-KR")
    page = ctx.new_page()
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
    page.clock.install(time=at)
    return ctx, page, errors


def overflow(page: Page) -> int:
    return int(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def run_viewport(browser: Browser, base_url: str, vp_name: str, viewport: dict) -> dict:
    out: dict[str, Any] = {"viewport": vp_name, "checks": [], "problems": [], "errors": []}

    def rec(name: str, ok_: bool, detail: Any = None):
        out["checks"].append({"check": name, "ok": bool(ok_)})
        if not ok_:
            out["problems"].append(f"[{vp_name}] {name}" + (f" — {detail}" if detail is not None else ""))

    # ================================================================ A. 코드센터 만료 타이머
    ctx, page, errors = new_page(browser, viewport, at=kst(2026, 12, 22, 0, 58, 30))
    try:
        # setTimeout 을 감싸 만료 타이머가 예약·발화됐는지 기록합니다(탭 복귀 이벤트와 구분).
        page.add_init_script(
            """(function () {
              const orig = window.setTimeout;
              window.__timerLog = { scheduled: [], fired: 0 };
              window.setTimeout = function (fn, delay) {
                const d = Number(delay) || 0;
                const entry = { delay: d, fired: false };
                window.__timerLog.scheduled.push(entry);
                const wrapped = function () { entry.fired = true; window.__timerLog.fired += 1; return fn.apply(this, arguments); };
                return orig.call(window, wrapped, delay);
              };
            })();"""
        )
        page.goto(base_url + "/codes/", wait_until="domcontentloaded")
        page.wait_for_function("() => Boolean(window.NEXA_CODES && document.querySelector('#co-list li'))")
        before = page.evaluate(
            """() => ({
              active: document.querySelectorAll('#co-list .co').length,
              dead: document.querySelectorAll('#co-dead-list .co').length,
              hasLive: !!document.querySelector('#co-list [data-id="silver:SILVERPALACE1214"]'),
              deadHas: document.querySelectorAll('#co-dead-list [data-id="silver:SILVERPALACE1214"]').length,
              kpi: Number(document.getElementById('kpi-active').textContent),
              tabA: Number(document.getElementById('tab-n-active').textContent),
              tabE: Number(document.getElementById('tab-n-expired').textContent),
              chipA: (() => { const m = /data-game="all"[^>]*>[^<]*<small>(\\d+)<\\/small>/.exec(document.getElementById('chips-active').innerHTML); return m ? Number(m[1]) : null; })(),
              chipE: (() => { const m = /data-game="all"[^>]*>[^<]*<small>(\\d+)<\\/small>/.exec(document.getElementById('chips-expired').innerHTML); return m ? Number(m[1]) : null; })(),
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
            })"""
        )
        out["A_before"] = before
        tl0 = page.evaluate("() => window.__timerLog")
        out["A_timer_scheduled"] = tl0
        expiry_timers = [t for t in tl0["scheduled"] if 25000 <= t["delay"] <= 32000]
        rec("A_timer_scheduled_90s", len(expiry_timers) >= 1, tl0)
        rec("A_pre_active_card", before["hasLive"] and before["deadHas"] == 0, before)
        rec("A_pre_counts", before["active"] == before["kpi"] == before["tabA"] == before["chipA"] and before["dead"] == before["tabE"] == before["chipE"], before)
        rec("A_pre_overflow", before["overflow"] <= 1, before["overflow"])

        # 탭 복귀(focus·visibilitychange·pageshow) 없이 시계만 2분 전진 → 타이머가 만료를 반영해야 함.
        # wait_for_function 은 내부 폴링이 pageshow 를 일으켜 탭 복귀 경로를 타므로 쓰지 않습니다.
        page.evaluate(
            """() => {
              window.__expiryEvents = [];
              ['focus', 'pageshow'].forEach((t) => window.addEventListener(t, () => window.__expiryEvents.push(t)));
              document.addEventListener('visibilitychange', () => window.__expiryEvents.push('visibilitychange'));
            }"""
        )
        page.clock.fast_forward(120_000)
        page.wait_for_timeout(150)
        after = page.evaluate(
            """() => ({
              active: document.querySelectorAll('#co-list .co').length,
              dead: document.querySelectorAll('#co-dead-list .co').length,
              hasLive: !!document.querySelector('#co-list [data-id="silver:SILVERPALACE1214"]'),
              deadHas: document.querySelectorAll('#co-dead-list [data-id="silver:SILVERPALACE1214"]').length,
              kpi: Number(document.getElementById('kpi-active').textContent),
              tabA: Number(document.getElementById('tab-n-active').textContent),
              tabE: Number(document.getElementById('tab-n-expired').textContent),
              chipA: (() => { const m = /data-game="all"[^>]*>[^<]*<small>(\\d+)<\\/small>/.exec(document.getElementById('chips-active').innerHTML); return m ? Number(m[1]) : null; })(),
              chipE: (() => { const m = /data-game="all"[^>]*>[^<]*<small>(\\d+)<\\/small>/.exec(document.getElementById('chips-expired').innerHTML); return m ? Number(m[1]) : null; })(),
              events: window.__expiryEvents || [],
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
            })"""
        )
        tl1 = page.evaluate("() => window.__timerLog")
        expiry_fired = [t for t in tl1["scheduled"] if 25000 <= t["delay"] <= 32000 and t["fired"]]
        moved = (after["hasLive"] is False and after["deadHas"] == 1)
        out["A_after"] = {k: v for k, v in after.items() if k != "events"}
        out["A_after_events"] = after["events"]
        out["A_timer_fired"] = {"expiry_timers_fired": len(expiry_fired), "total_fired": tl1["fired"]}
        rec("A_timer_moved_without_visibility", moved, after)
        rec("A_timer_callback_fired", len(expiry_fired) >= 1, tl1)
        rec("A_post_active_minus_one", after["active"] == before["active"] - 1 and after["dead"] == before["dead"] + 1, after)
        rec("A_post_no_dup", after["hasLive"] is False and after["deadHas"] == 1, {"live": after["hasLive"], "deadHas": after["deadHas"]})
        rec("A_post_counts", after["kpi"] == after["tabA"] == after["chipA"] == after["active"] and after["tabE"] == after["chipE"] == after["dead"], after)
        rec("A_post_overflow", after["overflow"] <= 1, after["overflow"])

        # 화면 안내·JSON-LD·noscript 정합성
        texts = page.evaluate(
            """() => {
              const ld = Array.from(document.querySelectorAll('script[type="application/ld+json"]')).map(s => s.textContent).join(' ');
              const nos = document.querySelector('noscript');
              return { body: document.body.innerText, ld: ld, noscript: nos ? nos.textContent : '' };
            }"""
        )
        out["A_texts"] = {"has_timer_note": "기한이 지나는 순간" in texts["body"],
                          "ld_len": len(texts["ld"]), "nos_len": len(texts["noscript"])}
        rec("A_screen_note", "기한이 지나는 순간" in texts["body"] and "타이머" in texts["body"],
            texts["body"][:120])
        faq_active = texts["ld"].split("등입니다")[0].split("등이 있습니다")[0]
        rec("A_jsonld_snapshot", "2026-12-21 14:12" in texts["ld"] and "만료 코드 탭" in texts["ld"], texts["ld"][:120])
        rec("A_jsonld_no_expired_active", "REDVELVETFR1" not in faq_active, faq_active[-160:])
        nos_head = texts["noscript"].split("기한이 지난 코드")[0]
        rec("A_noscript_no_expired_active", "REDVELVETFR1" not in nos_head and "2026HYFXOXO" not in nos_head, nos_head[:160])
        rec("A_noscript_snapshot", "2026-12-21 14:12" in texts["noscript"] and "만료 코드 탭" in texts["noscript"],
            texts["noscript"][:120])

        # 만료 쿠폰 복사 버튼은 현재 동작 유지(결정 필요 항목으로 PR 기재)
        copy_kept = page.evaluate(
            """() => { const el = document.querySelector('#co-dead-list [data-id="silver:SILVERPALACE1214"] [data-copy]'); return !!el; }"""
        )
        out["A_expired_copy_button"] = bool(copy_kept)
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ================================================================ B. 개인화 기본값
    ctx, page, errors = new_page(browser, viewport, at=kst(2026, 12, 19, 22, 0, 0))
    try:
        # 피드 — 미설정
        page.goto(base_url + "/feed/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        f_unset = page.evaluate(
            """() => ({
              sum: window.__NEXAFEED__.interestSummary(),
              cards: document.querySelectorAll('#feed-groups article.fd').length,
              filtered: window.__NEXAFEED__.filtered().length,
              note: document.getElementById('favs-note').textContent,
              noteHtml: document.getElementById('favs-note').innerHTML,
              railCount: document.getElementById('rail-fav-count').textContent,
              railNote: document.getElementById('rail-fav-note').textContent,
              toggleDisabled: document.getElementById('favs-toggle').disabled,
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
            })"""
        )
        out["B_feed_unset"] = {k: f_unset[k] for k in ("cards", "filtered", "note", "railCount", "toggleDisabled")}
        rec("B_feed_unset_flag", f_unset["sum"].get("unset") is True and f_unset["sum"].get("configured") is False, f_unset["sum"])
        rec("B_feed_unset_all_items", f_unset["cards"] == f_unset["filtered"] and f_unset["cards"] > 10, f_unset)
        rec("B_feed_unset_note", "미설정" in f_unset["note"] and "전체 게임" in f_unset["note"] and "/ko/#my-games" in f_unset["noteHtml"], f_unset["note"])
        rec("B_feed_unset_rail", f_unset["railCount"].strip() == "전체" and "전체 게임" in f_unset["railNote"], f_unset["railCount"] + " / " + f_unset["railNote"])
        rec("B_feed_unset_overflow", f_unset["overflow"] <= 1, f_unset["overflow"])

        # 피드 — 명시적 0개 (favs=[])
        page.evaluate("localStorage.setItem('nexa:favs:v1', '[]')")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        f_zero = page.evaluate(
            """() => ({
              sum: window.__NEXAFEED__.interestSummary(),
              note: document.getElementById('favs-note').textContent,
              railCount: document.getElementById('rail-fav-count').textContent,
              railNote: document.getElementById('rail-fav-note').textContent,
              cards: document.querySelectorAll('#feed-groups article.fd').length
            })"""
        )
        out["B_feed_zero"] = {"note": f_zero["note"], "railCount": f_zero["railCount"], "unset": f_zero["sum"].get("unset")}
        rec("B_feed_zero_flag", f_zero["sum"].get("unset") is False and f_zero["sum"].get("configured") is True, f_zero["sum"])
        rec("B_feed_zero_note", "0개" in f_zero["note"] and "모두 해제" in f_zero["note"] and "미설정" not in f_zero["note"], f_zero["note"])
        rec("B_feed_zero_rail", f_zero["railCount"].strip() == "0개" and "모두 해제" in f_zero["railNote"], f_zero["railCount"] + " / " + f_zero["railNote"])

        # 피드 — 미설정 + 저장된 필터 favOnly=true → 전체 일정
        page.evaluate("localStorage.clear(); localStorage.setItem('nexa:feed:filters:v1', JSON.stringify({tab:'all',game:'all',type:'all',q:'',favOnly:true}))")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        f_saved = page.evaluate("() => ({ cards: document.querySelectorAll('#feed-groups article.fd').length, filtered: window.__NEXAFEED__.filtered().length })")
        rec("B_feed_unset_saved_filter_all", f_saved["cards"] == f_saved["filtered"] and f_saved["cards"] > 10, f_saved)

        # 캘린더 — 미설정
        page.evaluate("localStorage.clear()")
        page.goto(base_url + "/calendar/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#game-checks input').length >= 7")
        c_unset = page.evaluate(
            """() => ({
              view: window.__NEXACAL__ ? window.__NEXACAL__.getViewState() : null,
              checked: document.querySelectorAll('#game-checks input:checked').length,
              noteHidden: (() => { const n = document.getElementById('view-state-note'); return n ? n.hidden : null; })(),
              note: (() => { const n = document.getElementById('view-state-note'); return n ? n.textContent : ''; })(),
              groups: document.querySelectorAll('#upcoming .day-group').length,
              listCount: document.getElementById('list-count').textContent,
              viewRaw: localStorage.getItem('nexa:cal:view:v1'),
              calRaw: localStorage.getItem('nexa:cal:games'),
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
            })"""
        )
        out["B_cal_unset"] = {k: c_unset[k] for k in ("checked", "note", "groups", "listCount")}
        rec("B_cal_unset_mode", isinstance(c_unset["view"], dict) and c_unset["view"].get("mode") == "unset" and len(c_unset["view"].get("games", [])) == 7, c_unset["view"])
        rec("B_cal_unset_all_events", c_unset["checked"] == 7 and c_unset["groups"] >= 1 and "7개 게임" in c_unset["listCount"], c_unset)
        rec("B_cal_unset_note", c_unset["noteHidden"] is False and "아직 설정하지 않아 전체 게임" in c_unset["note"], c_unset["note"])
        rec("B_cal_unset_no_write", c_unset["viewRaw"] is None and c_unset["calRaw"] is None, c_unset["viewRaw"])
        rec("B_cal_unset_overflow", c_unset["overflow"] <= 1, c_unset["overflow"])

        # 캘린더 — 명시적 0개 (보기 필터 모두 false)
        cal_zero = json.dumps({k: False for k in ["genshin", "starrail", "wuwa", "silver", "pokemon", "tft", "ananta"]})
        page.evaluate("(raw) => localStorage.setItem('nexa:cal:view:v1', raw)", cal_zero)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#game-checks input').length >= 7")
        c_zero = page.evaluate(
            """() => ({
              view: window.__NEXACAL__ ? window.__NEXACAL__.getViewState() : null,
              checked: document.querySelectorAll('#game-checks input:checked').length,
              noteHidden: (() => { const n = document.getElementById('view-state-note'); return n ? n.hidden : null; })(),
              note: (() => { const n = document.getElementById('view-state-note'); return n ? n.textContent : ''; })(),
              upcoming: document.getElementById('upcoming').textContent,
              listCount: document.getElementById('list-count').textContent
            })"""
        )
        out["B_cal_zero"] = {k: c_zero[k] for k in ("checked", "note", "listCount")}
        rec("B_cal_zero_mode", isinstance(c_zero["view"], dict) and c_zero["view"].get("mode") == "none" and len(c_zero["view"].get("games", [])) == 0, c_zero["view"])
        rec("B_cal_zero_note", c_zero["checked"] == 0 and c_zero["noteHidden"] is False and "모든 게임을 해제한 상태" in c_zero["note"], c_zero["note"])
        rec("B_cal_zero_empty", "모든 게임을 해제한 상태" in c_zero["upcoming"] and "0개 게임" in c_zero["listCount"], c_zero["upcoming"][:100])

        # 전체 보기 → all
        page.locator("button.nx-reset", has_text="전체 보기").click()
        c_reset = page.evaluate("() => { const n = document.getElementById('view-state-note'); return { view: window.__NEXACAL__ ? window.__NEXACAL__.getViewState() : null, checked: document.querySelectorAll('#game-checks input:checked').length, noteHidden: n ? n.hidden : null }; }")
        rec("B_cal_reset_all", isinstance(c_reset["view"], dict) and c_reset["view"].get("mode") == "all" and c_reset["checked"] == 7 and c_reset["noteHidden"] is True, c_reset)
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # ================================================================ C. 피드 읽음 상태 + 중요 배지
    ctx, page, errors = new_page(browser, viewport, at=kst(2026, 12, 19, 22, 0, 0))
    try:
        page.goto(base_url + "/feed/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        has_read_api = page.evaluate("() => typeof window.__NEXAFEED__.getReadState === 'function' && typeof window.__NEXAFEED__.toggleRead === 'function' && typeof window.__NEXAFEED__.markRead === 'function'")
        rec("C_read_api_present", bool(has_read_api), None)
        init = page.evaluate(
            """() => ({
              read: document.querySelectorAll('#feed-groups article.fd.is-read').length,
              stored: localStorage.getItem('nexa:feed:read:v1'),
              buttons: document.querySelectorAll('#feed-groups .fd-read-btn').length,
              overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
            })"""
        )
        if has_read_api:
            rec("C_read_initial_empty", init["read"] == 0 and init["stored"] is None and init["buttons"] > 0, init)
            rec("C_read_initial_overflow", init["overflow"] <= 1, init["overflow"])

            # 읽음 버튼 클릭 → is-read · 읽음 태그 · aria-pressed · 저장
            first = page.locator("#feed-groups article.fd").first
            first_id = first.get_attribute("data-id")
            first.locator(".fd-read-btn").click()
            page.wait_for_function("(id) => document.querySelector('#feed-groups article.fd[data-id=\"' + id + '\"]').classList.contains('is-read')", arg=first_id)
            st1 = page.evaluate(
                """(id) => {
                  const card = document.querySelector('#feed-groups article.fd[data-id="' + id + '"]');
                  const btn = card.querySelector('.fd-read-btn');
                  const tag = card.querySelector('.fd-read-tag');
                  return {
                    cls: card.className, tag: tag ? tag.textContent : '', pressed: btn.getAttribute('aria-pressed'),
                    btnText: btn.textContent,
                    opacity: parseFloat(getComputedStyle(card).opacity),
                    stored: JSON.parse(localStorage.getItem('nexa:feed:read:v1') || '{}')
                  };
                }""",
                first_id,
            )
            out["C_read_after_click"] = {k: st1[k] for k in ("tag", "pressed", "btnText", "opacity")}
            rec("C_read_visual", "is-read" in st1["cls"] and st1["tag"] == "읽음" and st1["pressed"] == "true" and "읽음 취소" in st1["btnText"], st1)
            rec("C_read_opacity_lower", 0 < st1["opacity"] < 1, st1["opacity"])
            rec("C_read_stored", st1["stored"].get(first_id, 0) > 0, st1["stored"])

            # 새로고침 유지
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
            persisted = page.evaluate("(id) => document.querySelector('#feed-groups article.fd[data-id=\"' + id + '\"]').classList.contains('is-read')", first_id)
            rec("C_read_persist_reload", persisted is True, persisted)

            # 카드 안 링크 클릭 = 읽음 (새 탭은 닫음)
            target_id = page.evaluate("() => { const c = document.querySelector('#feed-groups article.fd:not(.is-read)'); return c ? c.getAttribute('data-id') : null; }")
            if target_id:
                link = page.locator(f'#feed-groups article.fd[data-id="{target_id}"] .srcs a').first
                try:
                    with ctx.expect_page(timeout=3000) as popup_info:
                        link.click()
                    popup = popup_info.value
                    popup.close()
                except Exception:
                    # 팝업이 없거나 차단된 환경에서도 클릭 자체는 처리됨
                    pass
                page.wait_for_function("(id) => localStorage.getItem('nexa:feed:read:v1').indexOf(id) > -1", arg=target_id, timeout=3000)
                after_link = page.evaluate(
                    """(id) => {
                      const card = document.querySelector('#feed-groups article.fd[data-id="' + id + '"]');
                      return { cls: card.className, stored: JSON.parse(localStorage.getItem('nexa:feed:read:v1') || '{}') };
                    }""",
                    target_id,
                )
                rec("C_read_link_click_marks_read", "is-read" in after_link["cls"] and after_link["stored"].get(target_id, 0) > 0, after_link)
                rec("C_read_link_no_nav_break", page.locator("#feed-groups article.fd").count() > 0, "cards missing")

            # 토글 해제
            first = page.locator(f'#feed-groups article.fd[data-id="{first_id}"]')
            first.locator(".fd-read-btn").click()
            page.wait_for_function("(id) => !document.querySelector('#feed-groups article.fd[data-id=\"' + id + '\"]').classList.contains('is-read')", arg=first_id)
            unread = page.evaluate("(id) => JSON.parse(localStorage.getItem('nexa:feed:read:v1') || '{}')[id] === undefined", first_id)
            rec("C_read_toggle_off", unread is True, unread)

            # 손상된 읽음 값 → 백업·원본 보존·안내
            page.evaluate("localStorage.setItem('nexa:feed:read:v1', '{broken-read')")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
            corrupt = page.evaluate(
                """() => ({
                  raw: localStorage.getItem('nexa:feed:read:v1'),
                  backup: localStorage.getItem('nexa:feed:read:v1:backup'),
                  noteHidden: document.getElementById('feed-read-note').hidden,
                  note: document.getElementById('feed-read-note').textContent,
                  read: document.querySelectorAll('#feed-groups article.fd.is-read').length
                })"""
            )
            out["C_corrupt"] = corrupt
            rec("C_corrupt_backup", corrupt["backup"] == "{broken-read" and corrupt["raw"] == "{broken-read", corrupt)
            rec("C_corrupt_note", corrupt["noteHidden"] is False and "읽을 수 없어" in corrupt["note"] and corrupt["read"] == 0, corrupt["note"])

            # 저장 실패(예외) → 화면 유지 + 실패 안내
            page.evaluate("localStorage.removeItem('nexa:feed:read:v1'); localStorage.removeItem('nexa:feed:read:v1:backup');")
            page.reload(wait_until="domcontentloaded")
            page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
            page.evaluate(
                """() => {
                  const orig = Storage.prototype.setItem;
                  window.__origSetItem = orig;
                  Storage.prototype.setItem = function (k, v) {
                    if (k === 'nexa:feed:read:v1') throw new Error('quota');
                    return orig.call(this, k, v);
                  };
                }"""
            )
            fail_btn = page.locator("#feed-groups article.fd .fd-read-btn").first
            fail_btn.click()
            page.wait_for_timeout(200)
            failed = page.evaluate(
                """() => ({
                  read: document.querySelectorAll('#feed-groups article.fd.is-read').length,
                  noteHidden: document.getElementById('feed-read-note').hidden,
                  note: document.getElementById('feed-read-note').textContent,
                  stored: localStorage.getItem('nexa:feed:read:v1')
                })"""
            )
            out["C_write_fail"] = failed
            rec("C_write_fail_kept_ui", failed["read"] == 0 and failed["stored"] is None, failed)
            rec("C_write_fail_note", failed["noteHidden"] is False and "저장하지 못했습니다" in failed["note"], failed["note"])
            page.evaluate("() => { if (window.__origSetItem) Storage.prototype.setItem = window.__origSetItem; return true; }")
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # 2026-12-22 (출시 8일째) — 지난 출시 공지의 ‘중요 공지’ 배지 해제
    ctx, page, errors = new_page(browser, viewport, at=kst(2026, 12, 22, 12, 0, 0))
    try:
        page.goto(base_url + "/feed/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        badge = page.evaluate(
            """() => {
              const cards = Array.from(document.querySelectorAll('#feed-groups article.fd'));
              const silver = cards.find((c) => c.getAttribute('data-id') === 'past-p-launch' || c.getAttribute('data-id') === 'silver-10');
              const ananta = cards.find((c) => c.getAttribute('data-id') === 'a-release' || c.getAttribute('data-id') === 'ananta-release');
              return {
                silverId: silver ? silver.getAttribute('data-id') : null,
                silverMajor: silver ? silver.classList.contains('is-major') : null,
                silverText: silver ? silver.textContent : '',
                anantaMajor: ananta ? ananta.classList.contains('is-major') : null,
                anyMajor: document.querySelectorAll('#feed-groups .fd-major').length,
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
              };
            }"""
        )
        out["C_badge_1222"] = badge
        rec("C_past_release_badge_dropped", badge["silverId"] is not None and badge["silverMajor"] is False and "중요 공지" not in badge["silverText"], badge)
        rec("C_future_release_badge_kept", badge["anantaMajor"] is True, badge)
        rec("C_badge_some_soon_major", badge["anyMajor"] >= 1, badge)
        rec("C_badge_overflow", badge["overflow"] <= 1, badge["overflow"])
    finally:
        out["errors"].extend(errors)
        ctx.close()

    # 2026-12-19 (출시 5일째) — 아직 중요 공지
    ctx, page, errors = new_page(browser, viewport, at=kst(2026, 12, 19, 22, 0, 0))
    try:
        page.goto(base_url + "/feed/", wait_until="domcontentloaded")
        page.wait_for_function("() => document.querySelectorAll('#feed-groups article.fd').length > 0")
        badge19 = page.evaluate(
            """() => {
              const cards = Array.from(document.querySelectorAll('#feed-groups article.fd'));
              const silver = cards.find((c) => c.getAttribute('data-id') === 'past-p-launch' || c.getAttribute('data-id') === 'silver-10');
              return { silverMajor: silver ? silver.classList.contains('is-major') : null };
            }"""
        )
        rec("C_release_badge_kept_within_window", badge19["silverMajor"] is True, badge19)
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
        print(f"[035-E e2e] 실패 — 검사 {total}건 · 실패 {failed}건 · 오류 {errs}건")
        for r in results:
            for p in r["problems"]:
                print("  - " + p)
            for e in r["errors"]:
                print("  ! " + e)
        return 1
    print(f"[035-E e2e] 통과 — 2개 뷰포트(390×844 · 1280×800) · 검사 {total}건 · 실패 0 · 콘솔/페이지 오류 0")
    for r in results:
        print(f"  · {r['viewport']}: 검사 {len(r['checks'])}건 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
