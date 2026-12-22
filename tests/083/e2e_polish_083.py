#!/usr/bin/env python3
"""083 404 헤더 언어 · 검색 오버레이 키보드 · /codes/ 맨 위로 · 공략 코드 복사 — Playwright E2E.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu python3 tests/083/e2e_polish_083.py

검증 항목
- 404 (/ko/no-such-page-083/, /zh-hant/..., /en/..., /404.html) 1280·390:
  헤더 메뉴·브랜드 타이틀·검색 placeholder·힌트·skip link·푸터 핵심 안내·맨 위로 라벨이
  해당 언어(ko·zh-Hant)로 즉시 전환, /en/·/404.html 은 영문 유지 · 검색 동작 · 넘침 0 · 오류 0
- 검색 오버레이 390 (light·dark): ArrowUp/ArrowDown 활성 행 프리즘 엣지(--nx-prism-ring) ·
  최근 검색 삭제 ×·핀·칩 44px · 긴 검색어 줄바꿈 · 패널/문서 가로 넘침 0 · 빈 결과 추천 칩 44px
- /codes/ 390·1280: 480px 이상 스크롤 시 #co-top 노출(44×44·프리즘) · chrome.js 중복 주입 0 ·
  토스트(#toast) 표시 중·복귀 배너(#co-return) 표시 중 겹침 0 · 클릭 시 최상단 복귀
- 가이드 상세 390: .prose pre 1클릭 복사 버튼(복사→✓ 복사됨→복사, clipboard 일치, aria-label,
  코드와 겹침 0, 44px) · 정적 HTML pre·동적 추가 pre 모두 · 하단 목록/관련 허브/출처/목차 44px
  · en 가이드 Copy 라벨
"""
from __future__ import annotations

import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]

PRISM_RING = {"light": "rgb(3, 105, 161)", "dark": "rgb(56, 189, 248)"}

passed = failed = 0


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

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        dist_404 = DIST / "404.html"
        if code == 404 and dist_404.is_file():
            body = dist_404.read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().send_error(code, message, explain)


def start_server():
    handler = functools.partial(QuietHandler, directory=str(DIST))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{port}"


def make_route(base: str, modified: dict[str, str] | None = None):
    def route_handler(route):
        url = route.request.url
        if modified:
            for path, html in modified.items():
                if url == base + path:
                    route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
                    return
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


NOTFOUND = [
    {
        "path": "/ko/no-such-page-083/",
        "lang": "ko",
        "title": "게임 허브",
        "nav": ["리딤 코드", "캘린더", "MY NEXA"],
        "placeholder": "게임·공략·코드 검색",
        "hint": "입력 즉시 좁혀집니다",
        "skip": "본문으로 건너뛰기",
        "disc": "비공식 팬 사이트입니다.",
        "policy_href": "/ko/guides/",
        "policy_text": "가이드",
        "back_top": "맨 위로 이동",
        "overlay_ph": "게임·페이지 검색",
        "h1": "페이지를 찾을 수 없습니다",
        "block": "ko",
    },
    {
        "path": "/zh-hant/no-such-page-083/",
        "lang": "zh-Hant",
        "title": "遊戲中心",
        "nav": ["兌換碼", "行事曆", "MY NEXA"],
        "placeholder": "搜尋遊戲、攻略、代碼",
        "hint": "輸入即篩選",
        "skip": "跳至主要內容",
        "disc": "非官方粉絲網站",
        "policy_href": "/zh-hant/guides/",
        "policy_text": "指南",
        "back_top": "回到頂部",
        "overlay_ph": "搜尋遊戲與頁面",
        "h1": "找不到頁面",
        "block": "zh-Hant",
    },
]
ENGLISH = [
    {"path": "/en/no-such-page-083/", "block": "en", "h1": "Page not found"},
    {"path": "/404.html", "block": "en", "h1": "Page not found"},
]


def main() -> int:
    server, base = start_server()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            # ============================================================
            # A. 404 헤더 언어 전환
            # ============================================================
            print("\n=== A. 404 header language ===")
            for vname, vp in VIEWPORTS:
                for spec in NOTFOUND:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", make_route(base))
                    page = ctx.new_page()
                    errs: list[str] = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    resp = page.goto(base + spec["path"], wait_until="domcontentloaded")
                    page.wait_for_timeout(450)
                    health = page_health(page)
                    st = page.evaluate("""() => {
                      const q = s => document.querySelector(s);
                      const vis = [...document.querySelectorAll('[data-notfound-lang]')].filter(b => !b.hidden);
                      const policy = [...document.querySelectorAll('.footer-policy-links a')].map(a => ({
                        href: a.getAttribute('href'), text: a.textContent.trim()
                      }));
                      const brand = q('.nx-brand');
                      const logo = brand ? brand.querySelector('.nx-brand-logo--dark') : null;
                      return {
                        lang: document.documentElement.lang,
                        bodyLang: document.body.getAttribute('data-lang'),
                        title: q('.nx-brand-title') ? q('.nx-brand-title').textContent.trim() : '',
                        nav: [...document.querySelectorAll('.nh-nav-t')].map(e => e.textContent.trim()),
                        placeholder: q('.nh-top [data-search-input]') ? q('.nh-top [data-search-input]').getAttribute('placeholder') : '',
                        hint: q('.nh-top .quick-search-hint') ? q('.nh-top .quick-search-hint').textContent.trim() : '',
                        skip: q('a.nx-skip') ? q('a.nx-skip').textContent.trim() : '',
                        disc: q('.footer-disclaimer') ? q('.footer-disclaimer').textContent.trim() : '',
                        policyHref: policy[0] ? policy[0].href : '',
                        policyText: policy[0] ? policy[0].text : '',
                        backTop: q('button.nx-back-top') ? q('button.nx-back-top').getAttribute('aria-label') : '',
                        overlayPh: q('.search-overlay [data-search-input]') ? q('.search-overlay [data-search-input]').getAttribute('placeholder') : '',
                        labelRecent: q('.nh-top [data-search-box]') ? q('.nh-top [data-search-box]').getAttribute('data-label-recent') : '',
                        blocks: vis.map(b => b.getAttribute('data-notfound-lang')),
                        h1: q('h1') ? q('h1').textContent.trim() : '',
                        h1Visible: q('h1') ? q('h1').getBoundingClientRect().height > 0 : false,
                        logoLoaded: !!(logo && logo.complete && logo.naturalWidth > 0),
                        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                      };
                    }""")
                    check(f"A [{vname}] {spec['path']} status 404 · overflow 0 · broken 0 · errors 0",
                          resp is not None and resp.status == 404
                          and health["overflow"] == 0 and health["broken"] == 0 and len(errs) == 0)
                    check(f"A [{vname}] {spec['path']} html lang/body data-lang = {spec['lang']}",
                          st["lang"] == spec["lang"] and st["bodyLang"] == spec["lang"])
                    check(f"A [{vname}] {spec['path']} 헤더 브랜드 '{spec['title']}' · 메뉴 {spec['nav']}",
                          st["title"] == spec["title"] and st["nav"] == spec["nav"])
                    check(f"A [{vname}] {spec['path']} 검색창 placeholder '{spec['placeholder']}' · 힌트 언어",
                          st["placeholder"] == spec["placeholder"] and spec["hint"] in st["hint"])
                    check(f"A [{vname}] {spec['path']} skip '{spec['skip']}' · 푸터 안내 언어",
                          st["skip"] == spec["skip"] and st["disc"].startswith(spec["disc"]))
                    check(f"A [{vname}] {spec['path']} 푸터 정책 링크 {spec['policy_href']} '{spec['policy_text']}'",
                          st["policyHref"] == spec["policy_href"] and st["policyText"] == spec["policy_text"])
                    check(f"A [{vname}] {spec['path']} 검색 오버레이 placeholder '{spec['overlay_ph']}' · 최근 검색 라벨 언어",
                          st["overlayPh"] == spec["overlay_ph"] and bool(st["labelRecent"])
                          and st["labelRecent"] != "Recent searches")
                    check(f"A [{vname}] {spec['path']} 맨 위로 라벨 '{spec['back_top']}' · 로고 로드",
                          st["backTop"] == spec["back_top"] and st["logoLoaded"])
                    check(f"A [{vname}] {spec['path']} 본문 블록 {spec['block']} 하나 · h1 '{spec['h1']}'",
                          st["blocks"] == [spec["block"]] and st["h1"] == spec["h1"] and st["h1Visible"])
                    if vname == "390x844" and spec["lang"] == "ko":
                        inp = page.locator(".nh-top [data-search-input]")
                        inp.click()
                        inp.fill("원신")
                        page.wait_for_timeout(800)
                        sres = page.evaluate("""() => {
                          const f = document.querySelector('.nh-top [data-search-box]');
                          const l = f.querySelector('[data-search-results]');
                          return {open: !f.querySelector('[data-search-panel]').hidden,
                            n: l.querySelectorAll('.quick-result').length,
                            titles: [...l.querySelectorAll('.quick-result-title')].slice(0, 3).map(e => e.textContent)};
                        }""")
                        check("A [390] /ko/ 404 헤더 검색창 검색 동작(원신 결과·활성 행)",
                              sres["open"] and sres["n"] >= 1 and "원신" in sres["titles"]
                              and page.locator(".nh-top .quick-result.is-active").count() == 1)
                        check("A [390] /ko/ 404 검색 패널 열림 뒤 overflow 0",
                              page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0)
                    ctx.close()

                for spec in ENGLISH:
                    ctx = browser.new_context(viewport=vp)
                    ctx.route("**/*", make_route(base))
                    page = ctx.new_page()
                    errs = []
                    page.on("pageerror", lambda e: errs.append(str(e)))
                    resp = page.goto(base + spec["path"], wait_until="domcontentloaded")
                    page.wait_for_timeout(350)
                    health = page_health(page)
                    st = page.evaluate("""() => {
                      const q = s => document.querySelector(s);
                      const vis = [...document.querySelectorAll('[data-notfound-lang]')].filter(b => !b.hidden);
                      return {
                        lang: document.documentElement.lang,
                        bodyLang: document.body.getAttribute('data-lang'),
                        title: q('.nx-brand-title') ? q('.nx-brand-title').textContent.trim() : '',
                        nav: [...document.querySelectorAll('.nh-nav-t')].map(e => e.textContent.trim()),
                        placeholder: q('.nh-top [data-search-input]') ? q('.nh-top [data-search-input]').getAttribute('placeholder') : '',
                        skip: q('a.nx-skip') ? q('a.nx-skip').textContent.trim() : '',
                        disc: q('.footer-disclaimer') ? q('.footer-disclaimer').textContent.trim() : '',
                        backTop: q('button.nx-back-top') ? q('button.nx-back-top').getAttribute('aria-label') : '',
                        blocks: vis.map(b => b.getAttribute('data-notfound-lang')),
                        h1: q('h1') ? q('h1').textContent.trim() : '',
                        overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                      };
                    }""")
                    check(f"A [{vname}] {spec['path']} 영문 유지 — lang en · Game hub · Redeem codes · placeholder · Skip",
                          resp is not None and resp.status in (200, 404)
                          and st["lang"] == "en" and st["bodyLang"] == "en"
                          and st["title"] == "Game hub" and st["nav"] == ["Redeem codes", "Calendar", "MY NEXA"]
                          and st["placeholder"] == "Search games & guides"
                          and st["skip"] == "Skip to content"
                          and st["disc"].startswith("Unofficial fan site")
                          and st["backTop"] == "Back to top")
                    check(f"A [{vname}] {spec['path']} en 블록 · h1 '{spec['h1']}' · overflow 0 · errors 0",
                          st["blocks"] == [spec["block"]] and st["h1"] == spec["h1"]
                          and health["overflow"] == 0 and st["overflow"] == 0 and len(errs) == 0)
                    ctx.close()

            # ============================================================
            # B. 검색 오버레이 키보드 하이라이트 + 390px 마감
            # ============================================================
            print("\n=== B. search overlay keyboard + 390 chips ===")
            LONG_TERM = "긴 검색어 테스트 문장이 아주 길게 들어간 경우입니다 계속 길게 길게 길게"
            for vname, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", make_route(base))
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script(
                    "try{localStorage.setItem('nexa:recent-search:v1', JSON.stringify(['원신','로스트아크',"
                    + repr(LONG_TERM).replace("'", '"')
                    + "]));}catch(e){}")
                page.goto(base + "/ko/guides/ananta-beginner-guide/", wait_until="load")
                page.wait_for_timeout(500)
                page.click("[data-search-open]")
                page.wait_for_timeout(750)
                ov = page.evaluate("""() => {
                  const o = document.querySelector('[data-search-overlay]');
                  const panel = o.querySelector('.search-overlay-panel');
                  const pr = panel.getBoundingClientRect();
                  const rr = e => { const r = e.getBoundingClientRect(); return {
                    w: Math.round(r.width), h: Math.round(r.height), left: r.left, right: r.right, top: r.top, bottom: r.bottom }; };
                  const chips = [...o.querySelectorAll('[data-search-chips] .quick-chip')].map(rr);
                  const removes = [...o.querySelectorAll('.quick-chip-remove')].map(rr);
                  const pins = [...o.querySelectorAll('.quick-chip-pin')].map(rr);
                  return {
                    hidden: o.hidden,
                    panelSW: panel.scrollWidth, panelCW: panel.clientWidth,
                    panelRight: pr.right, panelLeft: pr.left,
                    chips, removes, pins,
                    docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                  };
                }""")
                check(f"B [{vname}] 오버레이 열림 · 문서 overflow 0",
                      ov["hidden"] is False and ov["docOverflow"] == 0)
                if vname == "390x844":
                    check(f"B [{vname}] 최근 검색 삭제 × 버튼 {len(ov['removes'])}개 모두 44×44 이상",
                          len(ov["removes"]) >= 2
                          and all(x["w"] >= 44 and x["h"] >= 44 for x in ov["removes"]))
                    check(f"B [{vname}] 고정 핀 버튼 {len(ov['pins'])}개 모두 44×44 이상",
                          len(ov["pins"]) >= 2
                          and all(x["w"] >= 44 and x["h"] >= 44 for x in ov["pins"]))
                    check(f"B [{vname}] 최근·인기 검색 칩 {len(ov['chips'])}개 높이 44px 이상 · 긴 검색어 줄바꿈",
                          len(ov["chips"]) >= 4
                          and all(x["h"] >= 44 for x in ov["chips"])
                          and any(x["h"] > 48 for x in ov["chips"]))
                else:
                    check(f"B [{vname}] 최근 검색 삭제 ×·핀·칩이 패널 안에 표시(데스크톱은 컴팩트)",
                          len(ov["removes"]) >= 2 and len(ov["pins"]) >= 2 and len(ov["chips"]) >= 4)
                check(f"B [{vname}] 칩·삭제·핀 모두 패널 안 · 패널 가로 넘침 0",
                      ov["panelSW"] <= ov["panelCW"] + 1
                      and all(x["left"] >= ov["panelLeft"] - 1 and x["right"] <= ov["panelRight"] + 1
                              for x in ov["chips"] + ov["removes"] + ov["pins"]))
                if vname == "390x844":
                    page.fill("#q-overlay", "zzzzqqqq 없음")
                    page.wait_for_timeout(800)
                    empty = page.evaluate("""() => {
                      const o = document.querySelector('[data-search-overlay]');
                      const e = o.querySelector('[data-search-empty]');
                      const chipsEl = o.querySelector('[data-search-chips]');
                      const chips = [...chipsEl.querySelectorAll('.quick-chip')].map(c => {
                        const r = c.getBoundingClientRect(); return { w: Math.round(r.width), h: Math.round(r.height) }; });
                      const panel = o.querySelector('.search-overlay-panel');
                      return { hidden: e.hidden, large: chipsEl.classList.contains('is-large'), n: chips.length, chips,
                        panelSW: panel.scrollWidth, panelCW: panel.clientWidth,
                        docOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
                    }""")
                    check("B [390] 빈 결과 추천 칩 큰 모드(is-large) 44px 이상 · 넘침 0",
                          empty["hidden"] is False and empty["large"] and empty["n"] >= 1
                          and all(c["h"] >= 44 and c["w"] >= 44 for c in empty["chips"])
                          and empty["panelSW"] <= empty["panelCW"] + 1 and empty["docOverflow"] == 0)
                page.fill("#q-overlay", "원신")
                page.wait_for_timeout(900)
                res = page.evaluate("""() => {
                  const o = document.querySelector('[data-search-overlay]');
                  const rows = [...o.querySelectorAll('.quick-result')];
                  const act = rows.filter(r => r.classList.contains('is-active'));
                  const c = act[0] ? getComputedStyle(act[0]) : null;
                  return { n: rows.length, activeCount: act.length,
                    title: act[0] ? act[0].querySelector('.quick-result-title').textContent : '',
                    allTitles: rows.slice(0, 4).map(r => r.querySelector('.quick-result-title').textContent),
                    border: c ? c.borderColor : '', shadow: c ? c.boxShadow : '', bg: c ? c.backgroundColor : '',
                    liSel: o.querySelectorAll('li[role="option"].is-active').length };
                }""")
                check(f"B [{vname}] 결과 {res['n']}개 · 활성 행 1개(첫 행 '{res['allTitles'][0] if res['allTitles'] else ''}')",
                      res["n"] >= 2 and res["activeCount"] == 1 and res["liSel"] == 1)
                check(f"B [{vname}] 활성 행 프리즘 엣지(라이트 {PRISM_RING['light']}) — border·box-shadow",
                      res["border"] == PRISM_RING["light"]
                      and PRISM_RING["light"] in res["shadow"] and "inset" in res["shadow"])
                page.press("#q-overlay", "ArrowDown")
                page.wait_for_timeout(300)
                down = page.evaluate("""() => {
                  const o = document.querySelector('[data-search-overlay]');
                  const rows = [...o.querySelectorAll('.quick-result')];
                  const act = rows.filter(r => r.classList.contains('is-active'));
                  const c = act[0] ? getComputedStyle(act[0]) : null;
                  return { activeCount: act.length,
                    title: act[0] ? act[0].querySelector('.quick-result-title').textContent : '',
                    border: c ? c.borderColor : '', shadow: c ? c.boxShadow : '',
                    index: rows.indexOf(act[0]) };
                }""")
                check(f"B [{vname}] ArrowDown → 다음 행 활성(인덱스 {down['index']}) · 이전 행 비활성",
                      down["activeCount"] == 1 and down["index"] == 1
                      and down["title"] == res["allTitles"][1]
                      and down["border"] == PRISM_RING["light"] and PRISM_RING["light"] in down["shadow"])
                page.press("#q-overlay", "ArrowUp")
                page.wait_for_timeout(300)
                up = page.evaluate("""() => {
                  const o = document.querySelector('[data-search-overlay]');
                  const rows = [...o.querySelectorAll('.quick-result')];
                  const act = rows.filter(r => r.classList.contains('is-active'));
                  return { activeCount: act.length, index: rows.indexOf(act[0]),
                    title: act[0] ? act[0].querySelector('.quick-result-title').textContent : '' };
                }""")
                check(f"B [{vname}] ArrowUp → 첫 행 복귀 · 활성 1개",
                      up["activeCount"] == 1 and up["index"] == 0 and up["title"] == res["allTitles"][0])
                check(f"B [{vname}] 오버레이 조작 중 JS 오류 0", len(errs) == 0)
                ctx.close()

            # 다크(허브 홈) 오버레이에서도 프리즘 하이라이트 — Ctrl+K 로 오버레이 열기
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", make_route(base))
            page = ctx.new_page()
            page.goto(base + "/ko/", wait_until="load")
            page.wait_for_timeout(450)
            page.keyboard.press("Control+k")
            page.wait_for_timeout(450)
            page.fill("#q-overlay", "원신")
            page.wait_for_timeout(800)
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(300)
            dark = page.evaluate("""() => {
              const o = document.querySelector('[data-search-overlay]');
              const a = o.querySelector('.quick-result.is-active');
              const c = a ? getComputedStyle(a) : null;
              return { open: !o.hidden, active: !!a, border: c ? c.borderColor : '',
                shadow: c ? c.boxShadow : '', bg: c ? c.backgroundColor : '' };
            }""")
            check("B [390 dark /ko/] 오버레이 ArrowDown 활성 행 프리즘 엣지(다크 #38BDF8)",
                  dark["open"] and dark["active"] and dark["border"] == PRISM_RING["dark"]
                  and PRISM_RING["dark"] in dark["shadow"] and dark["bg"] != "rgb(29, 35, 52)")
            ctx.close()

            # ============================================================
            # C. /codes/ 맨 위로 ↑ — 480px 이상 · 44×44 · 토스트/복귀 배너 비겹침
            # ============================================================
            print("\n=== C. /codes/ back to top ===")
            for vname, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp)
                ctx.route("**/*", make_route(base))
                page = ctx.new_page()
                errs = []
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.add_init_script(
                    "try{sessionStorage.setItem('nexa:codes:pending', JSON.stringify({id:'x:TESTCODE',code:'TESTCODE',at:Date.now()}));}catch(e){}")
                page.goto(base + "/codes/", wait_until="load")
                page.wait_for_timeout(500)
                before = page.evaluate("""() => {
                  const e = document.getElementById('co-top');
                  const r = e.getBoundingClientRect();
                  return { n: document.querySelectorAll('.nx-back-top').length, hidden: e.hidden,
                    w: r.width, h: r.height, cls: e.className };
                }""")
                check(f"C [{vname}] 스크롤 전 숨김 · 페이지에 맨 위로 버튼 1개(중복 주입 0)",
                      before["n"] == 1 and before["hidden"] is True and "codes-top" in before["cls"])
                page.evaluate("window.scrollTo(0, 300)")
                page.wait_for_timeout(250)
                check(f"C [{vname}] 300px 에서는 아직 숨김(임계 480px)",
                      page.evaluate("document.getElementById('co-top').hidden") is True)
                page.evaluate("window.scrollTo(0, 600)")
                page.wait_for_timeout(300)
                shown = page.evaluate("""() => {
                  const e = document.getElementById('co-top');
                  const r = e.getBoundingClientRect();
                  const c = getComputedStyle(e);
                  return { hidden: e.hidden, w: r.width, h: r.height, top: r.top, bottom: r.bottom,
                    left: r.left, right: r.right, pos: c.position, radius: c.borderRadius,
                    rightPx: r.right, vw: window.innerWidth };
                }""")
                check(f"C [{vname}] 600px 스크롤 → 노출 · 44×44 · fixed · 프리즘 라운드(14px)",
                      shown["hidden"] is False and shown["w"] == 44 and shown["h"] == 44
                      and shown["pos"] == "fixed" and shown["radius"] == "14px"
                      and shown["right"] <= shown["vw"] and shown["right"] >= shown["vw"] - 20)
                # 복귀 배너(세션 대기 코드) + 토스트(복사 클릭) 동시 표시 중 겹침 확인
                page.evaluate("document.querySelector('[data-copy]').click()")
                page.wait_for_timeout(200)
                overlap = page.evaluate("""() => {
                  const b = document.getElementById('co-top').getBoundingClientRect();
                  const t = document.getElementById('toast');
                  const tr = t.getBoundingClientRect();
                  const ret = document.getElementById('co-return');
                  const rr = ret.getBoundingClientRect();
                  const hit = (a, c) => !(a.right <= c.left || a.left >= c.right || a.bottom <= c.top || a.top >= c.bottom);
                  return { toastOn: t.classList.contains('is-on'), returnOn: ret.classList.contains('is-on'),
                    hitToast: hit(b, tr), hitReturn: hit(b, rr),
                    btn: { top: b.top, bottom: b.bottom, left: b.left, right: b.right },
                    toast: { top: tr.top, bottom: tr.bottom, left: tr.left, right: tr.right },
                    ret: { top: rr.top, bottom: rr.bottom, left: rr.left, right: rr.right } };
                }""")
                check(f"C [{vname}] 토스트·복귀 배너 표시 중 맨 위로 버튼과 겹침 0",
                      overlap["toastOn"] and overlap["returnOn"] and not overlap["hitToast"]
                      and not overlap["hitReturn"])
                page.click("#co-top")
                page.wait_for_timeout(1000)
                after = page.evaluate("""() => ({
                  y: window.scrollY,
                  hidden: document.getElementById('co-top').hidden,
                  active: document.activeElement ? document.activeElement.id : ''
                })""")
                check(f"C [{vname}] 클릭 → 최상단 복귀(scrollY=0) · 버튼 다시 숨김 · #main 포커스",
                      after["y"] == 0 and after["hidden"] is True and after["active"] == "main")
                check(f"C [{vname}] JS 오류 0", len(errs) == 0)
                ctx.close()

            # ============================================================
            # D. 가이드 상세 코드 블록 복사 + 하단 44px
            # ============================================================
            print("\n=== D. guide code copy + bottom links ===")
            guide_path = "/ko/guides/ananta-beginner-guide/index.html"
            guide_html = (DIST / "ko/guides/ananta-beginner-guide/index.html").read_text(encoding="utf-8")
            marker = '<div class="guide-body prose">'
            pre_html = ('<div class="guide-body prose">'
                        '<pre id="static-pre"><code>const a = 1;\nconsole.log(a);</code></pre>')
            assert marker in guide_html
            modified_ko = guide_html.replace(marker, pre_html, 1)

            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            ctx.route("**/*", make_route(base, {"/ko/guides/ananta-beginner-guide/": modified_ko}))
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(base + "/ko/guides/ananta-beginner-guide/", wait_until="load")
            page.wait_for_timeout(500)
            copy = page.evaluate("""() => {
              const pre = document.getElementById('static-pre');
              const wrap = pre ? pre.closest('.code-copy-wrap') : null;
              const btn = wrap ? wrap.querySelector('.code-copy-btn') : null;
              if (!btn) return { ok: false };
              const br = btn.getBoundingClientRect();
              const pr = pre.getBoundingClientRect();
              const cs = getComputedStyle(pre);
              const padTop = parseFloat(cs.paddingTop) || 0;
              const contentTop = pr.top + (parseFloat(cs.borderTopWidth) || 0) + padTop;
              return { ok: true, text: btn.textContent.trim(), aria: btn.getAttribute('aria-label'),
                w: br.width, h: br.height, btnBottom: br.bottom, contentTop,
                insideX: br.left >= pr.left && br.right <= pr.right,
                wrapTag: wrap.tagName, preWrapped: pre.parentElement === wrap,
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                btnBg: getComputedStyle(btn).backgroundColor, btnBorder: getComputedStyle(btn).borderColor,
                btnColor: getComputedStyle(btn).color };
            }""")
            check("D [390 ko] pre 우상단에 .code-copy-btn 주입 · 라벨 '복사' · aria-label '코드 복사'",
                  copy.get("ok") and copy["text"] == "복사" and copy["aria"] == "코드 복사"
                  and copy["preWrapped"])
            check("D [390 ko] 복사 버튼 44×44 이상 · 코드 첫 줄과 겹침 0(padding-top 여백)",
                  copy["h"] >= 44 and copy["w"] >= 44
                  and copy["btnBottom"] <= copy["contentTop"] + 1 and copy["insideX"])
            check("D [390 ko] 버튼 프리즘 잉크 글자(--nx-prism-ink) · 페이지 overflow 0",
                  copy.get("btnColor") == "rgb(12, 74, 110)" and copy["overflow"] == 0)
            page.click("#static-pre ~ .code-copy-btn")
            page.wait_for_timeout(150)
            clicked = page.evaluate("""async () => {
              const btn = document.querySelector('.code-copy-btn');
              let clip = '';
              try { clip = await navigator.clipboard.readText(); } catch (e) { clip = 'ERR:' + e.message; }
              return { text: btn.textContent.trim(), cls: btn.className, clip };
            }""")
            check("D [390 ko] 클릭 → '✓ 복사됨' + is-copied · 클립보드에 코드 복사",
                  clicked["text"] == "✓ 복사됨" and "is-copied" in clicked["cls"]
                  and clicked["clip"].strip() == "const a = 1;\nconsole.log(a);")
            page.wait_for_timeout(1600)
            restored = page.evaluate("""() => {
              const btn = document.querySelector('.code-copy-btn');
              return { text: btn.textContent.trim(), copied: btn.classList.contains('is-copied') };
            }""")
            check("D [390 ko] 1.5초 뒤 '복사'로 복원 · is-copied 해제",
                  restored["text"] == "복사" and restored["copied"] is False)

            # 같은 페이지에 나중에 추가된 코드 블록도 MutationObserver 로 처리
            page.evaluate("""() => {
              const d = document.createElement('pre');
              d.id = 'dynamic-pre';
              d.textContent = 'echo dynamic';
              document.querySelector('.guide-body.prose').appendChild(d);
            }""")
            page.wait_for_timeout(350)
            dyn = page.evaluate("""() => {
              const d = document.getElementById('dynamic-pre');
              const w = d ? d.closest('.code-copy-wrap') : null;
              const b = w ? w.querySelector('.code-copy-btn') : null;
              return { wrapped: !!w, btn: b ? b.textContent.trim() : '', n: document.querySelectorAll('.code-copy-btn').length };
            }""")
            check("D [390 ko] 동적으로 추가한 pre 도 복사 버튼 주입(중복 0)",
                  dyn["wrapped"] and dyn["btn"] == "복사" and dyn["n"] == 2)
            check("D [390 ko] JS 오류 0", len(errs) == 0)
            ctx.close()

            # 하단 목록·관련 허브·출처·목차 44px + 정렬 (실제 가이드 페이지)
            for path in ("/ko/guides/ananta-beginner-guide/", "/ko/guides/silver-palace-beginner-progression-guide/"):
                ctx = browser.new_context(viewport={"width": 390, "height": 844})
                ctx.route("**/*", make_route(base))
                page = ctx.new_page()
                page.goto(base + path, wait_until="load")
                page.wait_for_timeout(450)
                bottom = page.evaluate("""() => {
                  const stat = [...document.querySelectorAll('.guide-stats a')].map(a => {
                    const r = a.getBoundingClientRect(); return { t: a.textContent.trim(), w: r.width, h: r.height, top: r.top, left: r.left, right: r.right }; });
                  const cards = [...document.querySelectorAll('.guide-card')].map(a => {
                    const r = a.getBoundingClientRect(); return { h: r.height, w: r.width }; });
                  const src = [...document.querySelectorAll('.guide-sources .src-link')].map(a => a.getBoundingClientRect().height);
                  const toc = [...document.querySelectorAll('.guide-toc a')].map(a => a.getBoundingClientRect().height);
                  const overlap = stat.some((a, i) => stat.some((b, j) => j > i &&
                    !(a.right <= b.left || a.left >= b.right || a.top >= b.bottom || a.bottom <= b.top)));
                  return { stats: stat, cards, srcMin: Math.min(...src), tocMin: Math.min(...toc),
                    overlap, n: stat.length,
                    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth };
                }""")
                check(f"D [390] {path} 관련 허브 링크 {bottom['n']}개 44px 이상 · 서로 겹침 0",
                      bottom["n"] >= 1 and all(s["h"] >= 44 and s["w"] >= 44 for s in bottom["stats"])
                      and not bottom["overlap"])
                check(f"D [390] {path} 이어 읽을 가이드 카드 44px+ · 출처/목차 링크 44px",
                      all(c["h"] >= 44 and c["w"] >= 44 for c in bottom["cards"])
                      and bottom["srcMin"] >= 44 and bottom["tocMin"] >= 44)
                check(f"D [390] {path} overflow 0", bottom["overflow"] == 0)
                ctx.close()

            # en 가이드 — 'Copy' / '✓ Copied' 라벨
            en_path = "/en/guides/gta-6-release-map-characters-guide/index.html"
            en_html = (DIST / "en/guides/gta-6-release-map-characters-guide/index.html").read_text(encoding="utf-8")
            assert marker in en_html
            modified_en = en_html.replace(marker, pre_html, 1)
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            ctx.route("**/*", make_route(base, {"/en/guides/gta-6-release-map-characters-guide/": modified_en}))
            page = ctx.new_page()
            page.goto(base + "/en/guides/gta-6-release-map-characters-guide/", wait_until="load")
            page.wait_for_timeout(450)
            en_copy = page.evaluate("""() => {
              const b = document.querySelector('.code-copy-btn');
              return b ? { text: b.textContent.trim(), aria: b.getAttribute('aria-label') } : null;
            }""")
            check("D [390 en] en 가이드 복사 버튼 'Copy' · aria 'Copy code'",
                  en_copy is not None and en_copy["text"] == "Copy" and en_copy["aria"] == "Copy code")
            page.click(".code-copy-btn")
            page.wait_for_timeout(200)
            check("D [390 en] 클릭 → '✓ Copied'",
                  page.evaluate("document.querySelector('.code-copy-btn').textContent.trim()") == "✓ Copied")
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
