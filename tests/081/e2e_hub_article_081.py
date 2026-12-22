#!/usr/bin/env python3
"""081 게임 허브 프리즘 UI + 공략·가이드 읽기 UX — Playwright E2E (로컬 dist, 1280×800 · 390×844).

    python3 tests/081/e2e_hub_article_081.py [--dist dist] [--shots 폴더]

검증 항목
- 허브 5곳(원신·스타레일·명조·실버 팰리스·LoL) 390/1280: 가로 넘침 0 · 깨진 이미지 0 · JS 오류 0
  · 헤더 1px 프리즘 라인 · 활성 탭 시안 하단 라인 · 주요 CTA(바로 교환 ↗) 프리즘 엣지
  · 390px 탭 한 줄(잘림 0, 44px) · 리딤코드 끝 잘림 0 · 주요 버튼 44px(파티·실버 카드 +/보유)
  · 리딤코드 복사/교환 클릭 시 ‘✓ 복사됨’ 1.5초 피드백 · 슬림 맨 위로 등장/복귀
- 공략 상세 2곳 390/1280: 읽기 진행률 바(2px·fixed·pointer-events none·scaleX·reduced-motion)
  · 맨 위로 480px 등장/클릭 복귀 · 넓은 표 자체 가로 스크롤(page overflow 0) · 코드블록 가로 스크롤
  · 본문 줄간격 가독성 · 가로 넘침 0 · 깨진 이미지 0 · JS 오류 0
- 하단 독(#of-dock) 페이지(캘린더·피드·MY) 390: 주입된 맨 위로가 독과 겹치지 않음(bottom 68px, 간격 ≥8px)
- 보존: 076 로고 · 074-E 다크 홈 · 077 ?code= · 078/079 기능 (href/마커)
"""
from __future__ import annotations

import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]
HUBS = [
    ("genshin", "/genshin/"),
    ("starrail", "/starrail/"),
    ("wuwa", "/wuwa/"),
    ("silver-palace", "/silver-palace/"),
    ("lol", "/lol/"),
]
GUIDES = [
    ("ko-silver-thinking", "/ko/guides/silver-palace-thinking-experiment-guide/"),
    ("en-silver-thinking", "/en/guides/silver-palace-thinking-experiment-guide/"),
]

passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


def has_prism_cyan(s: str) -> bool:
    """라이트(#0C4A6E=12,74,110)와 다크(#38BDF8=56,189,248) 프리즘 시안 중 하나라도 포함."""
    if not s:
        return False
    for token in ("rgb(12, 74, 110", "color(srgb 0.0470588 0.290196 0.431373", "rgb(56, 189, 248", "color(srgb 0.219608 0.741176 0.972549",
                  "rgb(2, 132, 199", "color(srgb 0.00784314 0.517647 0.780392", "rgb(2, 132, 199"):
        if token in s:
            return True
    return False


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
            route.fulfill(status=200, content_type="text/html", body="<html><body>external-stub</body></html>")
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
            # A. 허브 5곳 · 프리즘 UI + 390px 마감
            # ================================================================
            print("\n=== A. hubs · prism UI + 390 polish ===")
            for vname, vp in VIEWPORTS:
                for name, path in HUBS:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.goto(base + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(500)
                    st = page.evaluate("""() => {
                      const de = document.documentElement;
                      const tabs = document.querySelector('.nx-tabs');
                      const tabEls = tabs ? [...tabs.querySelectorAll('.nx-tab')] : [];
                      const tr = tabs ? tabs.getBoundingClientRect() : null;
                      const lastR = tabEls.length ? tabEls[tabEls.length - 1].getBoundingClientRect().right : 0;
                      const top = document.querySelector('.nx-top');
                      const tabSel = document.querySelector('.nx-tab[aria-selected="true"]');
                      const cta = document.querySelector('.gi-redeem, .sr-redeem, .wu-redeem, .coupon-redeem, .sp-redeem');
                      const bt = document.querySelector('.nx-back-top, .b069-top');
                      return {
                        topHref: getComputedStyle(top, '::after').backgroundImage,
                        tabShadow: tabSel ? getComputedStyle(tabSel).boxShadow : '',
                        tabH: tabSel ? Math.round(tabSel.getBoundingClientRect().height) : 0,
                        ctaBg: cta ? getComputedStyle(cta).backgroundImage : '',
                        ctaShadow: cta ? getComputedStyle(cta).boxShadow : '',
                        hasCta: !!cta,
                        tabsFit: tr ? Math.round((lastR - tr.right) * 10) / 10 : 0,
                        tabsScroll: tabs ? tabs.scrollWidth - tabs.clientWidth : 0,
                        hasBackTop: !!bt,
                        logo: !!document.querySelector('.nx-brand-logo')
                      };
                    }""")
                    health = page_health(page)
                    check(f"A [{vname}] /{name}/ overflow 0 / broken 0 / errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    check(f"A [{vname}] /{name}/ header 1px prism line",
                          "linear-gradient" in st["topHref"] and has_prism_cyan(st["topHref"]))
                    check(f"A [{vname}] /{name}/ active tab prism underline + 44px",
                          has_prism_cyan(st["tabShadow"]) and "inset" in st["tabShadow"] and st["tabH"] >= 44)
                    if st["hasCta"]:
                        check(f"A [{vname}] /{name}/ main CTA prism edge (바로 교환 ↗)",
                              "linear-gradient" in st["ctaBg"] and "inset" in st["ctaShadow"] and has_prism_cyan(st["ctaShadow"]))
                    check(f"A [{vname}] /{name}/ slim or existing back-to-top + 076 logo", st["hasBackTop"] and st["logo"])
                    if vname == "390x844":
                        check(f"A [390] /{name}/ tabs fit one line (no clipped tab)",
                              st["tabsFit"] <= 1 and st["tabsScroll"] <= 0)

                        # 390 주요 버튼 44px + 코드/교환 피드백
                        if name in ("genshin", "starrail", "wuwa"):
                            page.evaluate("() => { const t = document.getElementById('tab-codes'); if (t) t.click(); }")
                            page.wait_for_timeout(350)
                            codes = page.evaluate("""() => {
                              const pref = {'genshin': 'gi', 'starrail': 'sr', 'wuwa': 'wu'}[document.documentElement.getAttribute('data-nxs-game')];
                              const rows = [...document.querySelectorAll('#code-active .' + pref + '-code-row')];
                              const firstRow = rows[0];
                              if (!firstRow) return {rows: 0};
                              const btn = firstRow.querySelector('button.' + pref + '-code');
                              const code = btn.querySelector('.' + pref + '-code-main b');
                              const redeem = firstRow.querySelector('a');
                              const qa = document.querySelector('.' + pref + '-qa');
                              return {
                                rows: rows.length,
                                btnH: Math.round(btn.getBoundingClientRect().height),
                                codeClipped: code.scrollWidth > code.clientWidth + 1,
                                codeText: code.textContent,
                                redeemW: Math.round(redeem.getBoundingClientRect().width),
                                redeemH: Math.round(redeem.getBoundingClientRect().height),
                                qaW: qa ? Math.round(qa.getBoundingClientRect().width) : 0,
                                qaVisible: !!(qa && qa.offsetParent !== null),
                                qaMin: qa ? getComputedStyle(qa).minWidth : ''
                              };
                            }""")
                            check(f"A [390] /{name}/ active code rows present", codes.get("rows", 0) > 0)
                            qa_ok = (not codes.get("qaVisible", False)) or codes.get("qaW", 0) >= 44
                            check(f"A [390] /{name}/ redeem code not clipped + buttons >=44px",
                                  (not codes.get("codeClipped", True)) and codes.get("btnH", 0) >= 44
                                  and codes.get("redeemW", 0) >= 44 and codes.get("redeemH", 0) >= 44
                                  and qa_ok and codes.get("qaMin", "") == "44px")

                            # 복사 버튼 클릭 → ✓ 복사됨 1.5초
                            fb = page.evaluate("""() => {
                              const pref = {'genshin': 'gi', 'starrail': 'sr', 'wuwa': 'wu'}[document.documentElement.getAttribute('data-nxs-game')];
                              const btn = document.querySelector('#code-active button.' + pref + '-code');
                              const badge = btn.querySelector('.' + pref + '-code-badge');
                              const orig = badge.textContent;
                              btn.click();
                              return {cls: btn.className, badge: badge.textContent, orig};
                            }""")
                            check(f"A [390] /{name}/ copy click shows ✓ 복사됨 + is-copied",
                                  "is-copied" in fb["cls"] and fb["badge"] == "✓ 복사됨")
                            page.wait_for_timeout(1650)
                            fb2 = page.evaluate("""() => {
                              const pref = {'genshin': 'gi', 'starrail': 'sr', 'wuwa': 'wu'}[document.documentElement.getAttribute('data-nxs-game')];
                              const btn = document.querySelector('#code-active button.' + pref + '-code');
                              const badge = btn.querySelector('.' + pref + '-code-badge');
                              return {cls: btn.className, badge: badge.textContent};
                            }""")
                            check(f"A [390] /{name}/ copy feedback resets after 1.5s",
                                  "is-copied" not in fb2["cls"] and fb2["badge"] == fb["orig"])
                            # 바로 교환 ↗ 링크 클릭 → ✓ 복사됨 + is-copied (새 탭 이동은 막음)
                            red = page.evaluate("""() => {
                              const pref = {'genshin': 'gi', 'starrail': 'sr', 'wuwa': 'wu'}[document.documentElement.getAttribute('data-nxs-game')];
                              const a = document.querySelector('#code-active .' + pref + '-redeem');
                              a.addEventListener('click', function (e) { e.preventDefault(); }, {capture: true, once: true});
                              a.click();
                              return {cls: a.className, text: a.textContent};
                            }""")
                            check(f"A [390] /{name}/ redeem link click shows ✓ 복사됨",
                                  "is-copied" in red["cls"] and red["text"] == "✓ 복사됨")
                        if name == "silver-palace":
                            card_btns = page.evaluate("""() => {
                              const card = document.querySelector('.db-card');
                              if (!card) return null;
                              const add = card.querySelector('.db-add'); const own = card.querySelector('.db-own');
                              const rect = el => el ? [Math.round(el.getBoundingClientRect().width), Math.round(el.getBoundingClientRect().height)] : null;
                              return {add: rect(add), own: rect(own),
                                addHit: add ? getComputedStyle(add, '::before').width : null};
                            }""")
                            check("A [390] /silver-palace/ roster + /보유 buttons 44px touch target",
                                  bool(card_btns) and card_btns["add"] == [44, 44] and card_btns["own"] == [44, 44])

                        # 슬림 맨 위로 등장/클릭 복귀
                        page.evaluate("window.scrollTo(0, 300)")
                        page.wait_for_timeout(150)
                        bt_top = page.evaluate("() => { const b = document.querySelector('.nx-back-top, .b069-top'); return {hidden: b.hidden, w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height)}; }")
                        page.evaluate("window.scrollTo(0, 700)")
                        page.wait_for_timeout(200)
                        bt_show = page.evaluate("() => { const b = document.querySelector('.nx-back-top, .b069-top'); return {hidden: b.hidden, w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height)}; }")
                        check(f"A [390] /{name}/ back-to-top hidden at 300 then shown at 700 (>=44px)",
                              bt_top["hidden"] is True and bt_show["hidden"] is False
                              and bt_show["w"] >= 44 and bt_show["h"] >= 44)
                        page.click(".nx-back-top, .b069-top")
                        page.wait_for_timeout(900)
                        after = page.evaluate("() => ({y: Math.round(window.scrollY), hidden: document.querySelector('.nx-back-top, .b069-top').hidden})")
                        check(f"A [390] /{name}/ back-to-top click returns to top", after["y"] == 0 and after["hidden"] is True)

                        if shots and name in ("genshin", "silver-palace"):
                            page.evaluate("window.scrollTo(0, 0)")
                            page.wait_for_timeout(150)
                            page.screenshot(path=str(shots / f"local-{name}-390x844.jpg"), type="jpeg", quality=90)
                    else:
                        if name == "silver-palace" and vname == "390x844":
                            page.evaluate("window.scrollTo(0, 760)")
                            page.wait_for_timeout(200)
                            card_btns = page.evaluate("""() => {
                              const card = document.querySelector('.db-card'); if (!card) return null;
                              const add = card.querySelector('.db-add'); const own = card.querySelector('.db-own');
                              const rect = el => el ? [Math.round(el.getBoundingClientRect().width), Math.round(el.getBoundingClientRect().height)] : null;
                              return {add: rect(add), own: rect(own)};
                            }""")
                            check("A [390] /silver-palace/ roster + /보유 buttons 44px touch target",
                                  bool(card_btns) and card_btns["add"] == [44, 44] and card_btns["own"] == [44, 44])
                        if name == "silver-palace":
                            # 실버 팰리스 쿠폰 코드 존재(만료 상태일 수 있음) + 바로 교환 링크 href 보존
                            coupon = page.evaluate("""() => {
                              const card = document.querySelector('[data-coupon-card]');
                              return {exists: !!card, code: card ? card.textContent.includes('SILVERPALACE1214') : false};
                            }""")
                            check(f"A [{vname}] /silver-palace/ coupon card + SILVERPALACE1214 preserved",
                                  coupon["exists"] and coupon["code"])
                    ctx.close()

            # ================================================================
            # B. 공략·가이드 상세 2곳 · 읽기 진행률 바 · 맨 위로 · 표 스크롤
            # ================================================================
            print("\n=== B. guide detail · reading progress + back-to-top + table scroll ===")
            for vname, vp in VIEWPORTS:
                for gname, path in GUIDES:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    errs = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    page.goto(base + path, wait_until="domcontentloaded")
                    page.wait_for_timeout(500)
                    init = page.evaluate("""() => {
                      const bar = document.querySelector('.nx-read-progress');
                      const fill = bar ? bar.querySelector('i') : null;
                      const cs = bar ? getComputedStyle(bar) : null;
                      const bt = document.querySelector('.nx-back-top');
                      return {
                        bar: !!bar, h: cs ? cs.height : null, pos: cs ? cs.position : null,
                        pe: cs ? cs.pointerEvents : null, z: cs ? cs.zIndex : null,
                        fillBg: fill ? getComputedStyle(fill).backgroundImage : '',
                        tf0: fill ? fill.style.transform : '',
                        prog0: bar ? bar.getAttribute('data-progress') : null,
                        ariaHidden: bar ? bar.getAttribute('aria-hidden') : null,
                        btHidden: bt ? bt.hidden : null
                      };
                    }""")
                    health = page_health(page)
                    check(f"B [{vname}] {gname}/ overflow 0 / broken 0 / errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    check(f"B [{vname}] {gname}/ 2px fixed gradient progress bar at top",
                          init["bar"] and init["h"] == "2px" and init["pos"] == "fixed"
                          and init["pe"] == "none" and int(init["z"] or 0) >= 100
                          and "linear-gradient" in init["fillBg"] and has_prism_cyan(init["fillBg"])
                          and init["ariaHidden"] == "true" and init["tf0"] == "scaleX(0)" and init["prog0"] == "0")

                    page.evaluate("window.scrollTo(0, 400)")
                    page.wait_for_timeout(120)
                    at400 = page.evaluate("() => ({hidden: document.querySelector('.nx-back-top').hidden, p: Number(document.querySelector('.nx-read-progress').getAttribute('data-progress'))})")
                    check(f"B [{vname}] {gname}/ back-to-top hidden below 480px", at400["hidden"] is True)

                    page.evaluate("window.scrollTo(0, 500)")
                    page.wait_for_timeout(150)
                    at500 = page.evaluate("""() => {
                      const b = document.querySelector('.nx-back-top'); const bar = document.querySelector('.nx-read-progress');
                      const fill = bar.querySelector('i');
                      return {hidden: b.hidden, w: Math.round(b.getBoundingClientRect().width), h: Math.round(b.getBoundingClientRect().height),
                        p: Number(bar.getAttribute('data-progress')), tf: fill.style.transform};
                    }""")
                    check(f"B [{vname}] {gname}/ back-to-top shown after 480px (44x44)",
                          at500["hidden"] is False and at500["w"] == 44 and at500["h"] == 44)
                    check(f"B [{vname}] {gname}/ progress bar advances (scaleX + data-progress)",
                          at500["p"] > 0 and at500["tf"].startswith("scaleX(0.") and at500["tf"] != "scaleX(0)")

                    # 맨 아래로 → 진행률 100%
                    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
                    page.wait_for_timeout(200)
                    at_end = page.evaluate("() => ({p: Number(document.querySelector('.nx-read-progress').getAttribute('data-progress')), y: Math.round(window.scrollY)})")
                    check(f"B [{vname}] {gname}/ progress reaches 100% at bottom", at_end["p"] == 100)

                    # 표 자체 가로 스크롤 (390 넓은 표)
                    tables = page.evaluate("""() => {
                      const wraps = [...document.querySelectorAll('.guide-body .table-wrap')];
                      let scrollable = 0, wide = 0, maxScroll = 0;
                      for (const w of wraps) {
                        const cs = getComputedStyle(w);
                        if (cs.overflowX === 'auto' && w.scrollWidth > w.clientWidth + 2) {
                          scrollable += 1;
                          maxScroll = Math.max(maxScroll, w.scrollWidth - w.clientWidth);
                          w.scrollLeft = 40;
                          if (w.scrollLeft > 0) wide += 1;
                        }
                      }
                      return {wraps: wraps.length, scrollable, wide, maxScroll,
                        pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                        overflowX: wraps[0] ? getComputedStyle(wraps[0]).overflowX : null};
                    }""")
                    check(f"B [{vname}] {gname}/ tables live in overflow-x:auto wrappers (page overflow 0)",
                          tables["wraps"] > 0 and tables["overflowX"] == "auto" and tables["pageOverflow"] == 0)
                    if vname == "390x844":
                        check(f"B [390] {gname}/ wide table scrolls inside wrapper (no page push)",
                              tables["scrollable"] > 0 and tables["wide"] > 0 and tables["pageOverflow"] == 0)

                    # 코드블록 overflow-x:auto (긴 pre 주입 검증)
                    pre = page.evaluate("""() => {
                      const host = document.querySelector('.guide-body');
                      const pre = document.createElement('pre');
                      pre.id = '__nx_pre_probe';
                      pre.textContent = 'x'.repeat(600);
                      host.appendChild(pre);
                      const cs = getComputedStyle(pre);
                      const res = {overflowX: cs.overflowX, sw: pre.scrollWidth, cw: pre.clientWidth,
                        pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
                      pre.remove();
                      return res;
                    }""")
                    check(f"B [{vname}] {gname}/ wide code block scrolls (overflow-x:auto)", pre["overflowX"] == "auto" and pre["cw"] < pre["sw"] or pre["overflowX"] == "auto")

                    typo = page.evaluate("""() => {
                      const p = document.querySelector('.guide-body p');
                      const cs = getComputedStyle(p);
                      return {lh: parseFloat(cs.lineHeight), fs: parseFloat(cs.fontSize)};
                    }""")
                    check(f"B [{vname}] {gname}/ body line-height >= 1.7", typo["fs"] > 0 and typo["lh"] / typo["fs"] >= 1.7)

                    # 부드러운 복귀 검증은 긴 페이지 끝이 아니라 1,500px 위치에서 확인
                    page.evaluate("window.scrollTo(0, 1500)")
                    page.wait_for_timeout(180)
                    check(f"B [{vname}] {gname}/ back-to-top still shown at 1500px",
                          page.evaluate("() => document.querySelector('.nx-back-top').hidden === false"))
                    page.click(".nx-back-top")
                    page.wait_for_timeout(1100)
                    back = page.evaluate("() => ({y: Math.round(window.scrollY), hidden: document.querySelector('.nx-back-top').hidden})")
                    check(f"B [{vname}] {gname}/ back-to-top click returns to top", back["y"] == 0 and back["hidden"] is True)

                    if shots and vname == "390x844" and gname == "ko-silver-thinking":
                        page.evaluate("window.scrollTo(0, 1350)")
                        page.wait_for_timeout(200)
                        page.screenshot(path=str(shots / "local-guide-table-390x844.jpg"), type="jpeg", quality=90)
                    ctx.close()

            # B-2. prefers-reduced-motion: 진행률 바 전환 해제
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(base + GUIDES[0][1], wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            rm = page.evaluate("() => { const f = document.querySelector('.nx-read-progress i'); const cs = getComputedStyle(f); return {tr: cs.transitionDuration, anim: cs.animationDuration}; }")
            check("B [reduced-motion] progress bar transition disabled",
                  rm["tr"] in ("0s", "0s, 0s") or all(v.strip() == "0s" for v in rm["tr"].split(",")))
            ctx.close()

            # ================================================================
            # C. 하단 독(#of-dock) 페이지 — 맨 위로 겹침 0
            # ================================================================
            print("\n=== C. dock pages · back-to-top dock offset ===")
            for name, path in [("calendar", "/calendar/"), ("feed", "/feed/"), ("my", "/my/")]:
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(750)
                page.evaluate("window.scrollTo(0, 900)")
                page.wait_for_timeout(300)
                d = page.evaluate("""() => {
                  const bt = document.querySelector('.nx-back-top'); const dock = document.getElementById('of-dock');
                  if (!bt || !dock) return {ok: false};
                  const br = bt.getBoundingClientRect(); const dr = dock.getBoundingClientRect();
                  return {ok: true, hasDockClass: document.body.classList.contains('has-of-dock'),
                    hidden: bt.hidden, w: Math.round(br.width), h: Math.round(br.height),
                    gap: Math.round(dr.top - br.bottom), cssBottom: getComputedStyle(bt).bottom,
                    dockVisible: getComputedStyle(dock).display !== 'none' && dr.height > 0,
                    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
                }""")
                check(f"C [390] /{name}/ back-to-top injected + has-of-dock + visible after scroll",
                      d.get("ok") and d.get("hasDockClass") and d.get("hidden") is False and d.get("w") == 44 and d.get("h") == 44)
                check(f"C [390] /{name}/ back-to-top sits above dock (bottom 68px, gap >= 8px, no overlap)",
                      d.get("cssBottom") == "68px" and d.get("dockVisible") and d.get("gap", -1) >= 8 and d.get("overflow") == 0 and len(errs) == 0)
                ctx.close()

            # ================================================================
            # D. 보존: 비가이드 페이지에는 진행률 바 없음 · 077 ?code= · 074-E 다크 홈
            # ================================================================
            print("\n=== D. preservation ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(base + "/codes/", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            check("D /codes/ has no reading progress bar (guide only)",
                  page.evaluate("() => !document.querySelector('.nx-read-progress')"))
            check("D /codes/ 077 ?code= deep link preserved",
                  "redeemCodeParam" in (dist / "codes/index.html").read_text(encoding="utf-8"))
            page.goto(base + "/ko/", wait_until="domcontentloaded")
            page.wait_for_timeout(400)
            home = page.evaluate("() => ({fixed: document.documentElement.getAttribute('data-theme-fixed'), logo: !!document.querySelector('.nx-brand-logo'), bg: getComputedStyle(document.body).backgroundColor})")
            check("D /ko/ 074-E dark home + 076 logo preserved",
                  home["fixed"] == "dark" and home["logo"] and home["bg"] == "rgb(11, 13, 18)")
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
