#!/usr/bin/env python3
"""080 UX/UI 브랜드 일관성·동기화 개선 — Playwright E2E (로컬 dist, 1280×800 · 390×844).

    python3 tests/080/e2e_uxui_brand_080.py [--dist dist] [--shots 폴더]

검증 항목
- /my/ ↔ /codes/ ‘만료됨’ 제보 동기화: /codes/에서 만료됨 클릭 → 다른 탭의 /my/ 미사용 수치·요약·오늘 요약이
  즉시 같은 값으로 감소, 새로고침 유지, 되돌리기 시 복귀
- 프리즘 브랜드 토큰: 다크 홈(/ko·/en·/zh-hant/)의 1px 상단 보더·활성 탭·CTA·검색 포커스,
  라이트 도구 페이지(/codes·/calendar·/my·/feed/)의 활성 필터·프리즘 CTA (AA 대비 토큰)
- /codes/: 상단 1줄(게임·상태·D-day), 하단 액션 줄 390px 정렬(겹침 0), 다음 미사용 바 프리즘 엣지·모노·44px,
  0건 빈 상태 ‘조건에 맞는 코드가 없어요’ + ‘필터 초기화’ 1클릭(게임/검색어/미사용만/즐겨찾기 초기화)
- /feed/: 390px 한 열 카드(날짜·배지 겹침 0), 주요 링크/필터 44px, 오버플로 0·깨진 이미지 0·JS 오류 0
- 보존: 074-E 다크 홈 #0B0D12·4섹션, 076 로고, 077 ?code=, 078/079 기능
"""
from __future__ import annotations

import argparse
import functools
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]

passed = failed = 0


def has_color(s: str, r: int, g: int, b: int, tol: float = 0.02) -> bool:
    """CSS computed 색(rgb/rgba 또는 color(srgb …))에 해당 RGB가 있는지 검사."""
    if not s:
        return False
    for pat in (f"rgb({r}, {g}, {b}", f"rgba({r}, {g}, {b}"):
        if pat in s:
            return True
    for m in re.finditer(r"color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)", s):
        if all(abs(float(m.group(i + 1)) - v / 255) <= tol for i, v in enumerate((r, g, b))):
            return True
    return False


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def start_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def make_route(base: str):
    def route_handler(route):
        url = route.request.url
        if url.startswith(base) or url.startswith("data:") or url.startswith("blob:"):
            route.continue_()
            return
        path = url.split("?", 1)[0].lower()
        if path.endswith(".js"):
            route.fulfill(status=200, content_type="application/javascript", body="")
        elif path.endswith(".css"):
            route.fulfill(status=200, content_type="text/css", body="")
        elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
            route.fulfill(status=200, content_type="image/gif", body=b"")
        else:
            route.fulfill(status=200, content_type="text/html",
                          body="<html><body>external-stub</body></html>")
    return route_handler


def page_health(page) -> dict:
    return page.evaluate("""() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length
    })""")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    ap.add_argument("--shots", default="")
    args = ap.parse_args()
    dist = Path(args.dist).resolve()
    shots = Path(args.shots).resolve() if args.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    server, base = start_server(dist)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            route_handler = make_route(base)

            # ================================================================
            # A. 브랜드 토큰 · 다크 홈 프리즘 포인트
            # ================================================================
            print("\n=== A. brand tokens + dark home ===")
            for vname, vp in VIEWPORTS:
                for lang in ("ko", "en", "zh-hant"):
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.goto(f"{base}/{lang}/", wait_until="domcontentloaded")
                    page.wait_for_selector(".nh-tabs [role='tab']", timeout=10000)
                    page.wait_for_timeout(300)
                    st = page.evaluate("""() => {
                      const root = getComputedStyle(document.documentElement);
                      const tab = document.querySelector('.nh-tabs [role="tab"][aria-selected="true"]');
                      const top = document.querySelector('.nx-top.nh-top');
                      const cta = document.querySelector('.nh-cta');
                      const after = getComputedStyle(top, '::after');
                      const tabs = document.getElementById('genre-tabs') || document.querySelector('.nh-tabs');
                      const tabEls = [...tabs.querySelectorAll('[role="tab"]')];
                      return {
                        cyan: root.getPropertyValue('--nx-prism-cyan').trim(),
                        bg: getComputedStyle(document.body).backgroundColor,
                        fixed: document.documentElement.getAttribute('data-theme-fixed'),
                        logo: !!document.querySelector('.nx-brand-logo'),
                        tabShadow: tab ? getComputedStyle(tab).boxShadow : '',
                        tabBg: tab ? getComputedStyle(tab).backgroundImage : '',
                        topAfter: after.backgroundImage,
                        ctaBg: cta ? getComputedStyle(cta).backgroundImage : '',
                        ctaShadow: cta ? getComputedStyle(cta).boxShadow : '',
                        tabFit: tabEls.length ? Math.round((tabEls[tabEls.length - 1].getBoundingClientRect().right -
                                  tabs.getBoundingClientRect().right) * 10) / 10 : 0,
                        tabScroll: tabs ? tabs.scrollWidth - tabs.clientWidth : 0
                      };
                    }""")
                    check(f"A [{vname}] /{lang}/ keeps 074-E dark fixed (#0B0D12) + 076 logo",
                          st["fixed"] == "dark" and st["bg"] == "rgb(11, 13, 18)" and st["logo"])
                    check(f"A [{vname}] /{lang}/ prism token is dark #38BDF8", st["cyan"] == "#38BDF8")
                    check(f"A [{vname}] /{lang}/ top 1px prism accent border",
                          "linear-gradient" in st["topAfter"] and "56, 189, 248" in st["topAfter"])
                    check(f"A [{vname}] /{lang}/ active category tab uses prism fill + cyan underline",
                          "linear-gradient" in st["tabBg"] and "56, 189, 248" in st["tabShadow"])
                    check(f"A [{vname}] /{lang}/ main CTA uses prism edge",
                          "linear-gradient" in st["ctaBg"] and has_color(st["ctaShadow"], 56, 189, 248))
                    health = page_health(page)
                    check(f"A [{vname}] /{lang}/ overflow 0 / broken 0 / errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    if vname == "390x844":
                        check(f"A [390] /{lang}/ category tabs fit one line",
                              st["tabFit"] <= 1 and st["tabScroll"] <= 0 and st["tabFit"] is not None)
                    if vname == "1280x800" and lang == "ko":
                        page.evaluate("() => document.querySelector('.nh-top input[type=search]').focus()")
                        page.wait_for_timeout(320)
                        focus = page.evaluate("""() => { const i = document.querySelector('.nh-top input[type=search]');
                          const cs = getComputedStyle(i); return { border: cs.borderColor, shadow: cs.boxShadow }; }""")
                        check("A [1280] /ko/ search focus ring is prism cyan",
                              focus["border"] == "rgb(56, 189, 248)" and has_color(focus["shadow"], 56, 189, 248))
                    if shots and vname == "390x844" and lang == "ko":
                        page.screenshot(path=str(shots / "local-ko-390x844.jpg"), type="jpeg", quality=90)
                    ctx.close()

            # ================================================================
            # B. /codes/ — 위계 · 빈 상태 · 프리즘 CTA
            # ================================================================
            print("\n=== B. /codes/ hierarchy + empty reset ===")
            for vname, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(350)
                m = page.evaluate("""() => {
                  const root = getComputedStyle(document.documentElement);
                  const card = document.querySelector('#co-list li.co');
                  const top = card.querySelector('.co-top');
                  const gtag = top.querySelector('.gtag');
                  const badge = top.querySelector('.co-badge');
                  const dday = top.querySelector('.dday');
                  const cr = card.getBoundingClientRect();
                  const cy = el => { const r = el.getBoundingClientRect(); return Math.round((r.top + r.bottom) / 2 * 10) / 10; };
                  const foot = card.querySelector('.co-foot');
                  const fUsed = foot.querySelector('.used-toggle');
                  const fExp = foot.querySelector('.co-expired-btn');
                  const fRed = foot.querySelector('.redeem-link');
                  const next = document.getElementById('co-next');
                  const nextCode = next.querySelector('.co-next-code');
                  const nextGo = next.querySelector('.co-next-go');
                  const after = getComputedStyle(next, '::before');
                  const chip = document.querySelector('#chips-active [data-game="all"]');
                  const codeBtn = card.querySelector('.code-btn .mono');
                  return {
                    cyan: root.getPropertyValue('--nx-prism-cyan').trim(),
                    ring: root.getPropertyValue('--nx-prism-ring').trim(),
                    topH: Math.round(top.getBoundingClientRect().height),
                    topCY: [cy(gtag), cy(badge), cy(dday)],
                    ddayRightHalf: dday.getBoundingClientRect().left > cr.left + cr.width / 2,
                    footCY: fUsed && fExp && fRed ? [cy(fUsed), cy(fExp), cy(fRed)] : null,
                    overlap1: fUsed && fExp ? fUsed.getBoundingClientRect().right - fExp.getBoundingClientRect().left : null,
                    overlap2: fExp && fRed ? fExp.getBoundingClientRect().right - fRed.getBoundingClientRect().left : null,
                    nextEdge: after.backgroundImage,
                    nextCodeFont: getComputedStyle(nextCode).fontVariantNumeric,
                    nextCodeFamily: getComputedStyle(nextCode).fontFamily,
                    nextGoH: nextGo ? Math.round(nextGo.getBoundingClientRect().height * 10) / 10 : 0,
                    chipShadow: chip ? getComputedStyle(chip).boxShadow : '',
                    chipBg: chip ? getComputedStyle(chip).backgroundImage : '',
                    codeBtnFont: getComputedStyle(codeBtn).fontVariantNumeric,
                    srcInFresh: !!card.querySelector('.co-fresh .src-tag'),
                    srcInTop: !!top.querySelector('.src-tag')
                  };
                }""")
                check(f"B [{vname}] codes light prism tokens (#0C4A6E / #0369A1)",
                      m["cyan"] == "#0C4A6E" and m["ring"] == "#0369A1")
                check(f"B [{vname}] card top row = game · state · D-day on one line (right D-day)",
                      m["topH"] <= 30 and max(m["topCY"]) - min(m["topCY"]) <= 2 and m["ddayRightHalf"])
                check(f"B [{vname}] expiry meta moved to fresh row (not in top)",
                      m["srcInFresh"] and not m["srcInTop"])
                if vp["width"] <= 480:
                    check("B [390] card foot actions on one tidy row (no overlap)",
                          m["footCY"] is not None and max(m["footCY"]) - min(m["footCY"]) <= 2
                          and m["overlap1"] <= 1 and m["overlap2"] <= 1)
                check(f"B [{vname}] next bar has prism gradient edge",
                      "linear-gradient" in m["nextEdge"]
                      and (has_color(m["nextEdge"], 2, 132, 199) or has_color(m["nextEdge"], 56, 189, 248)))
                check(f"B [{vname}] next code tabular mono + 44px action",
                      "tabular-nums" in m["nextCodeFont"] and ("mono" in m["nextCodeFamily"].lower() or "Menlo" in m["nextCodeFamily"])
                      and m["nextGoH"] >= 44)
                check(f"B [{vname}] active filter chip uses prism fill + cyan underline",
                      "linear-gradient" in m["chipBg"] and "12, 74, 110" in m["chipShadow"])
                check(f"B [{vname}] code text uses tabular-nums", "tabular-nums" in m["codeBtnFont"])

                # 빈 상태 → 필터 초기화 1클릭
                page.fill("#co-q", "zzzznotacode")
                page.wait_for_timeout(300)
                empty = page.evaluate("""() => { const e = document.getElementById('co-empty'); const btn = document.getElementById('co-reset-filter');
                  const r = btn ? btn.getBoundingClientRect() : null;
                  return { hidden: e.hidden, text: e.textContent.trim(), btn: btn ? btn.textContent.trim() : '',
                           btnH: r ? Math.round(r.height * 10) / 10 : 0, cards: document.querySelectorAll('#co-list li.co').length }; }""")
                check(f"B [{vname}] empty state shows 조건에 맞는 코드가 없어요 + 필터 초기화",
                      (not empty["hidden"]) and "조건에 맞는 코드가 없어요" in empty["text"] and empty["btn"] == "필터 초기화"
                      and empty["cards"] == 0)
                check(f"B [{vname}] 필터 초기화 button >= 44px" if vp["width"] <= 480 else f"B [{vname}] 필터 초기화 button >= 40px",
                      empty["btnH"] >= (44 if vp["width"] <= 480 else 40))
                page.locator("#co-reset-filter").click()
                page.wait_for_timeout(300)
                reset = page.evaluate("""() => ({ q: document.getElementById('co-q').value, cards: document.querySelectorAll('#co-list li.co').length,
                  emptyHidden: document.getElementById('co-empty').hidden, toast: document.getElementById('toast').textContent,
                  pressed: document.querySelector('#chips-active [data-game="all"]').getAttribute('aria-pressed'),
                  unusedPressed: document.getElementById('co-unused-toggle').getAttribute('aria-pressed') })""")
                check(f"B [{vname}] 필터 초기화 restores list + clears query/filters",
                      reset["q"] == "" and reset["cards"] > 0 and reset["emptyHidden"]
                      and reset["pressed"] == "true" and reset["unusedPressed"] == "false" and "초기화" in reset["toast"])
                # 게임 필터 + 검색어 0건 → 초기화가 게임 칩과 ?game= 도 되돌림
                page.goto(f"{base}/codes/?game=genshin", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(250)
                page.fill("#co-q", "zzzznotacode")
                page.wait_for_timeout(250)
                page.locator("#co-reset-filter").click()
                page.wait_for_timeout(300)
                reset2 = page.evaluate("""() => ({ search: location.search, game: document.querySelector('#chips-active [data-game="all"]').getAttribute('aria-pressed'),
                  q: document.getElementById('co-q').value, cards: document.querySelectorAll('#co-list li.co').length })""")
                check(f"B [{vname}] 필터 초기화 also resets game chip + ?game= URL",
                      reset2["search"] == "" and reset2["game"] == "true" and reset2["q"] == "" and reset2["cards"] == 40)

                health = page_health(page)
                check(f"B [{vname}] /codes/ overflow 0 / broken 0 / errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                ctx.close()

            # ================================================================
            # C. /my/ ↔ /codes/ ‘만료됨’ 제보 동기화
            # ================================================================
            print("\n=== C. /my/ <-> /codes/ reportedExpired sync ===")
            for vname, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page_codes = ctx.new_page()
                errs_c: list[str] = []
                page_codes.on("pageerror", lambda e: errs_c.append(str(e)))
                page_codes.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page_codes.wait_for_selector("#co-list li.co", timeout=10000)
                page_codes.wait_for_timeout(350)
                page_my = ctx.new_page()
                errs_m: list[str] = []
                page_my.on("pageerror", lambda e: errs_m.append(str(e)))
                page_my.goto(f"{base}/my/", wait_until="domcontentloaded")
                page_my.wait_for_timeout(800)

                before = page_my.evaluate("""() => ({ kpi: document.getElementById('kpi-codes').textContent,
                  tab: document.getElementById('tab-n-codes').textContent,
                  unused: window.__NEXAMY__.unusedCodesCount(), eligible: window.__NEXAMY__.codeSummary().eligible,
                  today: document.getElementById('my-today-line').textContent.trim() })""")
                codes_before = page_codes.evaluate("() => ({ kpi: document.getElementById('kpi-unused').textContent.trim(), next: document.querySelector('#co-next .co-next-code').textContent.trim(), id: document.querySelector('#co-next .co-next-go').dataset.redeemId })")
                check(f"C [{vname}] /my/ and /codes/ start with same unused count",
                      before["kpi"] == codes_before["kpi"] and before["unused"] == before["eligible"]
                      and f"안 쓴 코드 {before['unused']}" in before["today"])

                page_codes.locator(f'#co-list li.co[data-id="{codes_before["id"]}"] [data-mark-expired]').click()
                page_codes.wait_for_timeout(450)
                codes_after = page_codes.evaluate("""() => ({ kpi: document.getElementById('kpi-unused').textContent.trim(),
                  stored: Object.keys(JSON.parse(localStorage.getItem('nexa:codes:reportedExpired') || '{}')) })""")
                check(f"C [{vname}] /codes/ 만료됨 decrements unused and saves reported key",
                      codes_after["kpi"] != codes_before["kpi"] and codes_before["id"] in codes_after["stored"])
                page_my.wait_for_timeout(600)
                live = page_my.evaluate("""(id) => ({ kpi: document.getElementById('kpi-codes').textContent,
                  tab: document.getElementById('tab-n-codes').textContent,
                  unused: window.__NEXAMY__.unusedCodesCount(), eligible: window.__NEXAMY__.codeSummary().eligible,
                  today: document.getElementById('my-today-line').textContent.trim(),
                  reported: Object.keys(window.__NEXAMY__.getCodesReported()),
                  codeInList: !!document.querySelector('#codes-list [data-copy="' + id.split(':')[1] + '"]') })""", codes_before["id"])
                check(f"C [{vname}] /my/ live-updates to same count via storage event",
                      live["kpi"] == codes_after["kpi"] and live["tab"] == codes_after["kpi"]
                      and live["unused"] == before["unused"] - 1 and live["eligible"] == before["unused"] - 1
                      and f"안 쓴 코드 {before['unused'] - 1}" in live["today"]
                      and codes_before["id"] in live["reported"])
                # 새로고침 후에도 유지 + 코드 탭 목록에서 제외
                page_my.reload(wait_until="domcontentloaded")
                page_my.wait_for_timeout(800)
                page_my.evaluate("() => window.setTab('codes', true)")
                page_my.wait_for_timeout(300)
                reloaded = page_my.evaluate("""(id) => ({ kpi: document.getElementById('kpi-codes').textContent,
                  unused: window.__NEXAMY__.unusedCodesCount(),
                  codeInList: !!document.querySelector('#codes-list [data-copy="' + id.split(':')[1] + '"]'),
                  emptish: document.getElementById('codes-list').textContent.includes(id.split(':')[1]) })""", codes_before["id"])
                check(f"C [{vname}] /my/ keeps reported expiry after reload and excludes the code card",
                      reloaded["kpi"] == codes_after["kpi"] and reloaded["unused"] == before["unused"] - 1
                      and not reloaded["codeInList"])
                # 되돌리기 → /my/ 원복
                page_codes.evaluate("(id) => window.__NEXACODES__.setReportedExpired(id, false)", codes_before["id"])
                page_codes.wait_for_timeout(300)
                page_my.wait_for_timeout(600)
                reverted = page_my.evaluate("() => ({ kpi: document.getElementById('kpi-codes').textContent, unused: window.__NEXAMY__.unusedCodesCount() })")
                check(f"C [{vname}] restoring reported expiry brings /my/ back to previous count",
                      reverted["kpi"] == before["kpi"] and reverted["unused"] == before["unused"])
                check(f"C [{vname}] no JS errors in sync flow", len(errs_c) == 0 and len(errs_m) == 0)
                ctx.close()

            # ================================================================
            # D. /feed/ · /calendar/ · /my/ — 프리즘 + 390px 마감
            # ================================================================
            print("\n=== D. /feed/ /calendar/ /my/ prism + 390px ===")
            for vname, vp in VIEWPORTS:
                # ---- /feed/
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/feed/", wait_until="domcontentloaded")
                page.wait_for_selector("article.fd", timeout=10000)
                page.wait_for_timeout(400)
                fd = page.evaluate("""() => {
                  const root = getComputedStyle(document.documentElement);
                  const card = document.querySelector('article.fd');
                  const when = card.querySelector('.fd-when');
                  const main = card.querySelector('.fd-main');
                  const top = card.querySelector('.fd-top');
                  const title = card.querySelector('.fd-title');
                  const chip = document.querySelector('#chips-game .fd-chip[aria-pressed="true"]');
                  const seg = document.querySelector('#of-scope .of-scope-btn[aria-pressed="true"]');
                  const btn = document.querySelector('.fd-read-btn');
                  const g = document.querySelector('article.fd .fd-g');
                  const hub = document.querySelector('article.fd .fd-foot .hub');
                  return {
                    cyan: root.getPropertyValue('--nx-prism-cyan').trim(),
                    whenB: when.getBoundingClientRect().bottom, mainT: main.getBoundingClientRect().top,
                    whenR: when.getBoundingClientRect().right, mainL: main.getBoundingClientRect().left,
                    topH: Math.round(top.getBoundingClientRect().height),
                    titleTop: title.getBoundingClientRect().top, topBottom: top.getBoundingClientRect().bottom,
                    cardOverflow: card.scrollWidth - card.clientWidth,
                    chipShadow: chip ? getComputedStyle(chip).boxShadow : '',
                    chipBg: chip ? getComputedStyle(chip).backgroundImage : '',
                    segShadow: seg ? getComputedStyle(seg).boxShadow : '',
                    readBg: btn ? getComputedStyle(btn).backgroundImage : '',
                    gH: g ? Math.round(g.getBoundingClientRect().height * 10) / 10 : 0,
                    hubH: hub ? Math.round(hub.getBoundingClientRect().height * 10) / 10 : 0,
                    srcH: (() => { const a = document.querySelector('article.fd .fd-foot .srcs a'); return a ? Math.round(a.getBoundingClientRect().height * 10) / 10 : 0; })(),
                    chipH: (() => { const c = document.querySelector('#chips-game .fd-chip'); return c ? Math.round(c.getBoundingClientRect().height * 10) / 10 : 0; })(),
                    qH: Math.round(document.getElementById('feed-q').getBoundingClientRect().height * 10) / 10,
                    readH: btn ? Math.round(btn.getBoundingClientRect().height * 10) / 10 : 0
                  };
                }""")
                check(f"D [{vname}] /feed/ light prism token #0C4A6E", fd["cyan"] == "#0C4A6E")
                if vp["width"] <= 480:
                    check("D [390] /feed/ card stacks date above content (no overlap)", fd["whenB"] <= fd["mainT"] + 1)
                    check("D [390] /feed/ badges row tidy + no card overflow",
                          fd["topH"] <= 96 and fd["titleTop"] >= fd["topBottom"] - 1 and fd["cardOverflow"] <= 0)
                    check("D [390] /feed/ major links + filters >= 44px",
                          all(v >= 44 for v in (fd["gH"], fd["hubH"], fd["srcH"], fd["chipH"], fd["qH"], fd["readH"])))
                else:
                    check("D [1280] /feed/ keeps two-column card (date left of content)", fd["whenR"] <= fd["mainL"] + 1)
                check(f"D [{vname}] /feed/ active filter + oneflow segment prism",
                      "linear-gradient" in fd["chipBg"] and "12, 74, 110" in fd["chipShadow"]
                      and "12, 74, 110" in fd["segShadow"])
                health = page_health(page)
                check(f"D [{vname}] /feed/ overflow 0 / broken 0 / errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                if shots and vname == "390x844":
                    page.screenshot(path=str(shots / "local-feed-390x844.jpg"), type="jpeg", quality=90)
                ctx.close()

                # ---- /calendar/
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/calendar/", wait_until="domcontentloaded")
                page.wait_for_selector("#next-list li", timeout=10000)
                page.wait_for_timeout(400)
                cal = page.evaluate("""() => {
                  const gcal = document.querySelector('#next-list .next-gcal');
                  const evg = document.querySelector('.ev-gcal, .mini-btn.ev-gcal, a.ev-gcal');
                  const gbtn = document.querySelector('#filter-list .gbtn[aria-pressed="true"]');
                  const seg = document.querySelector('#cal-range [aria-pressed="true"]');
                  return {
                    nextH: gcal ? Math.round(gcal.getBoundingClientRect().height * 10) / 10 : 0,
                    nextShadow: gcal ? getComputedStyle(gcal).boxShadow : '',
                    evShadow: evg ? getComputedStyle(evg).boxShadow : '',
                    evBg: evg ? getComputedStyle(evg).backgroundImage : '',
                    gbtnShadow: gbtn ? getComputedStyle(gbtn).boxShadow : '',
                    gbtnBg: gbtn ? getComputedStyle(gbtn).backgroundImage : '',
                    segShadow: seg ? getComputedStyle(seg).boxShadow : ''
                  };
                }""")
                if vp["width"] <= 480:
                    check("D [390] /calendar/ next-gcal >= 44px", cal["nextH"] >= 44)
                check(f"D [{vname}] /calendar/ 캘린더 추가 + CTA prism edge (077/079 kept)",
                      "linear-gradient" in cal["evBg"] and has_color(cal["evShadow"], 12, 74, 110))
                check(f"D [{vname}] /calendar/ active game filter + range segment prism",
                      "linear-gradient" in cal["gbtnBg"] and has_color(cal["gbtnShadow"], 12, 74, 110)
                      and has_color(cal["segShadow"], 12, 74, 110))
                health = page_health(page)
                check(f"D [{vname}] /calendar/ overflow 0 / broken 0 / errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                ctx.close()

                # ---- /my/
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(f"{base}/my/", wait_until="domcontentloaded")
                page.wait_for_timeout(800)
                my_st = page.evaluate("""() => {
                  const root = getComputedStyle(document.documentElement);
                  const seg = document.querySelector('#of-scope .of-scope-btn[aria-pressed="true"]');
                  window.setTab('codes', true);
                  const chip = document.querySelector('#codes-games .my-chip[aria-pressed="true"]');
                  const btn = document.querySelector('.my-btn:not(.my-btn--quiet)');
                  return { cyan: root.getPropertyValue('--nx-prism-cyan').trim(),
                    segShadow: seg ? getComputedStyle(seg).boxShadow : '',
                    chipShadow: chip ? getComputedStyle(chip).boxShadow : '',
                    chipBg: chip ? getComputedStyle(chip).backgroundImage : '',
                    btnShadow: btn ? getComputedStyle(btn).boxShadow : '',
                    btnBg: btn ? getComputedStyle(btn).backgroundImage : '' };
                }""")
                check(f"D [{vname}] /my/ prism token + active filter + primary btn prism",
                      my_st["cyan"] == "#0C4A6E" and "12, 74, 110" in my_st["segShadow"]
                      and "linear-gradient" in my_st["chipBg"] and "12, 74, 110" in my_st["chipShadow"]
                      and "linear-gradient" in my_st["btnBg"] and "12, 74, 110" in my_st["btnShadow"])
                health = page_health(page)
                check(f"D [{vname}] /my/ overflow 0 / broken 0 / errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                if shots and vname == "390x844":
                    page.evaluate("() => { window.scrollTo(0, 0); }")
                    page.screenshot(path=str(shots / "local-my-390x844.jpg"), type="jpeg", quality=90)
                ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
