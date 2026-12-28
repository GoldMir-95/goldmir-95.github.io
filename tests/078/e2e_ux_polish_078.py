#!/usr/bin/env python3
"""078 UX 종합 개선 — Playwright E2E (로컬 dist, 1280×800 · 390×844).

    python3 tests/078/e2e_ux_polish_078.py [--dist dist] [--shots 폴더]

검증 항목
- /codes/ 상단 ‘다음 미사용’ 액션 바: ?code= 자동입력 href · 클릭 시 클립보드 복사 + 다음 미사용 코드로 이동
- ‘미사용만’ 토글: 사용 완료 카드 숨김 · 사용 완료 카드 목록 하단 정렬
- 복귀 배너: 공식 교환으로 나갔다가 돌아오면 1탭 ‘사용 완료’ / ‘닫기’ 배너
- 미사용 0개면 ‘모두 사용 완료!’ 표시
- 모바일 390px: 필터 칩 가로 스크롤 · 터치 타깃 44px 이상 · 가로 오버플로 0
- 게임 허브(원신·스타레일·명조·실버 팰리스): ‘바로 교환 ↗’(?code=) / ‘복사 후 열기’(쿼리 없음) · 만료 링크 숨김
- /calendar/: nextActionMs 정렬(진행 중 종료가 임박 일정보다 앞서지 않음) · 유형별 카운트다운 · 기간 안내 문구
- /my/: #codes-helper 노출 · 동적 점검 시각(NEXA_CODES.verifiedAt)
- /ko/about/·/en/about/·/zh-hant/about/: 14개 타이틀 기준 최신 문구
- 모든 페이지: 가로 오버플로 0 · 깨진 이미지 0 · JS 오류 0
"""
from __future__ import annotations

import argparse
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import quote

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
VIEWPORTS = [("1280x800", {"width": 1280, "height": 800}), ("390x844", {"width": 390, "height": 844})]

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
            # A. /codes/ — 다음 미사용 바 · 미사용만 토글 · 모바일 칩
            # ================================================================
            for vname, vp in VIEWPORTS:
                print(f"\n=== /codes/ {vname} ===")
                ctx = browser.new_context(viewport=vp)
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                page_errors: list[str] = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(350)

                health = page_health(page)
                check(f"[{vname}] codes overflow 0", health["overflow"] == 0)
                check(f"[{vname}] codes broken images 0", health["broken"] == 0)

                bar = page.evaluate("""() => {
                  const a = document.querySelector('#co-next .co-next-go');
                  const codeEl = document.querySelector('#co-next .co-next-code');
                  if (!a || !codeEl) return null;
                  const game = a.dataset.redeemGame, code = a.dataset.redeemCode;
                  return { game, code, auto: a.dataset.redeemAuto, label: a.textContent.trim(),
                           href: a.getAttribute('href'), barCode: codeEl.textContent.trim(),
                           expected: window.NEXA_CODES.redeemUrl(game, code),
                           beforeIds: [...document.querySelectorAll('#co-list li.co')].map(li => li.dataset.id) };
                }""")
                check(f"[{vname}] next-bar rendered with redeem link", bool(bar) and bar["code"] == bar["barCode"])
                check(f"[{vname}] next-bar href == NEXA_CODES.redeemUrl(game, code)",
                      bool(bar) and bar["href"] == bar["expected"])
                check(f"[{vname}] next-bar uses auto/manual label correctly",
                      bool(bar) and ((bar["auto"] == "1" and bar["label"] == "바로 교환 ↗" and "?code=" in bar["href"])
                                     or (bar["auto"] == "0" and bar["label"] == "게임 내 입력" and "?" not in bar["href"])))

                if vp["width"] <= 480:
                    chip_state = page.evaluate("""() => {
                      const chips = [...document.querySelectorAll('#chips-active .co-chip')];
                      const box = document.getElementById('chips-active');
                      const toggle = document.getElementById('co-unused-toggle');
                      return { heights: chips.map(c => Math.round(c.getBoundingClientRect().height)),
                               toggleH: Math.round(toggle.getBoundingClientRect().height),
                               scrollable: box.scrollWidth > box.clientWidth,
                               overflowX: getComputedStyle(box).overflowX };
                    }""")
                    check(f"[{vname}] filter chips touch targets >= 44px",
                          bool(chip_state["heights"]) and min(chip_state["heights"]) >= 44
                          and chip_state["toggleH"] >= 44)
                    check(f"[{vname}] filter chips horizontal scroll",
                          chip_state["scrollable"] and chip_state["overflowX"] in ("auto", "scroll"))

                # --- 바 클릭: 새 탭 + 클립보드 + 다음 미사용으로 이동 ---
                first_code, first_id, first_href = bar["code"], f'{bar["game"]}:{bar["code"]}', bar["href"]
                with ctx.expect_page(timeout=8000) as pinfo:
                    page.locator("#co-next .co-next-go").click()
                popup = pinfo.value
                popup.wait_for_load_state("domcontentloaded")
                check(f"[{vname}] next-bar click opens redeem URL with code", first_href in popup.url)
                popup.close()
                page.wait_for_timeout(250)
                clip = page.evaluate("() => navigator.clipboard.readText()")
                check(f"[{vname}] next-bar click copies code to clipboard", clip == first_code)
                toast = page.evaluate("""() => { const t = document.getElementById('toast');
                  return { cls: t.className, text: t.textContent, used: !!t.querySelector('[data-toast-used]') }; }""")
                check(f"[{vname}] toast shows 1-click used for opened code",
                      "has-act" in toast["cls"] and toast["used"] and first_code in toast["text"])
                after_code = page.evaluate("() => document.querySelector('#co-next .co-next-code').textContent.trim()")
                check(f"[{vname}] next-bar advances to next unused code", after_code != first_code)

                # --- 토스트 사용 완료 → 하단 정렬 확인(포커스 복귀 시 재정렬) ---
                page.locator("#toast [data-toast-used]").click()
                page.wait_for_timeout(200)
                page.evaluate("() => window.dispatchEvent(new Event('focus'))")
                page.wait_for_timeout(250)
                sort_state = page.evaluate("""(id) => {
                  const usedRaw = localStorage.getItem('nexa:codes:used') || '{}';
                  let used = {}; try { used = JSON.parse(usedRaw); } catch (e) {}
                  const lis = [...document.querySelectorAll('#co-list li.co')];
                  return { stored: used[id] === true, count: lis.length,
                           firstUsed: lis.length ? lis[0].classList.contains('is-used') : null,
                           lastUsed: lis.length ? lis[lis.length - 1].classList.contains('is-used') : null,
                           lastId: lis.length ? lis[lis.length - 1].dataset.id : null,
                           usedCards: lis.filter(li => li.classList.contains('is-used')).length };
                }""", first_id)
                check(f"[{vname}] toast used marks localStorage + is-used", sort_state["stored"] and sort_state["usedCards"] == 1)
                check(f"[{vname}] used card sorted to bottom", sort_state["firstUsed"] is False and sort_state["lastUsed"] is True and sort_state["lastId"] == first_id)

                # --- ‘미사용만’ 토글 ---
                before_n = sort_state["count"]
                page.locator("#co-unused-toggle").click()
                page.wait_for_timeout(200)
                on_state = page.evaluate("""() => ({
                  pressed: document.getElementById('co-unused-toggle').getAttribute('aria-pressed'),
                  cards: document.querySelectorAll('#co-list li.co').length,
                  usedCards: document.querySelectorAll('#co-list li.co.is-used').length })""")
                check(f"[{vname}] unused-only toggle hides used cards",
                      on_state["pressed"] == "true" and on_state["cards"] == before_n - 1 and on_state["usedCards"] == 0)
                page.locator("#co-unused-toggle").click()
                page.wait_for_timeout(200)
                off_state = page.evaluate("""() => ({
                  pressed: document.getElementById('co-unused-toggle').getAttribute('aria-pressed'),
                  cards: document.querySelectorAll('#co-list li.co').length,
                  usedCards: document.querySelectorAll('#co-list li.co.is-used').length })""")
                check(f"[{vname}] unused-only toggle off restores used cards",
                      off_state["pressed"] == "false" and off_state["cards"] == before_n and off_state["usedCards"] == 1)

                check(f"[{vname}] codes page errors 0", len(page_errors) == 0)
                if page_errors:
                    print("page errors:", page_errors[:3])
                if shots and vname == "390x844":
                    page.screenshot(path=str(shots / f"local-codes-{vname}.jpg"), type="jpeg", quality=90)
                ctx.close()

            # ================================================================
            # B. 복귀 배너 — 사용 완료 / 닫기
            # ================================================================
            print("\n=== /codes/ return banner ===")
            for action in ("used", "close"):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                page.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(300)
                bar = page.evaluate("""() => { const a = document.querySelector('#co-next .co-next-go');
                  return { game: a.dataset.redeemGame, code: a.dataset.redeemCode }; }""")
                gid = f'{bar["game"]}:{bar["code"]}'
                with ctx.expect_page(timeout=8000) as pinfo:
                    page.locator("#co-next .co-next-go").click()
                popup = pinfo.value
                popup.wait_for_load_state("domcontentloaded")
                popup.close()
                page.wait_for_timeout(200)
                page.evaluate("() => window.dispatchEvent(new Event('focus'))")
                page.wait_for_timeout(200)
                banner = page.evaluate("""() => { const b = document.getElementById('co-return');
                  return { on: b.classList.contains('is-on'), text: document.getElementById('co-return-text').textContent,
                           pointer: getComputedStyle(b).pointerEvents }; }""")
                check(f"return banner shows after focus ({action})",
                      banner["on"] and banner["pointer"] == "auto"
                      and banner["text"] == f"방금 연 {bar['code']}, 사용 완료할까요?")
                if action == "used":
                    page.locator("#co-return-used").click()
                    page.wait_for_timeout(200)
                    st = page.evaluate("""(id) => {
                      const raw = localStorage.getItem('nexa:codes:used') || '{}';
                      let used = {}; try { used = JSON.parse(raw); } catch (e) {}
                      return { stored: used[id] === true, on: document.getElementById('co-return').classList.contains('is-on'),
                               bar: document.querySelector('#co-next .co-next-code').textContent.trim() };
                    }""", gid)
                    check("return banner 1-tap used saves + hides + advances",
                          st["stored"] and not st["on"] and st["bar"] != bar["code"])
                else:
                    page.locator("#co-return-close").click()
                    page.wait_for_timeout(150)
                    st = page.evaluate("""() => ({
                      on: document.getElementById('co-return').classList.contains('is-on'),
                      pending: sessionStorage.getItem('nexa:codes:pending'),
                      used: localStorage.getItem('nexa:codes:used') })""")
                    check("return banner close hides + clears pending without saving used",
                          (not st["on"]) and not st["pending"] and not st["used"])
                ctx.close()

            # ================================================================
            # C. 모두 사용 완료!
            # ================================================================
            print("\n=== /codes/ all used ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(f"{base}/codes/", wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(250)
            all_used = page.evaluate("""() => { const out = {};
              window.NEXA_CODES.getEligibleCodes({}, new Date()).forEach(x => { out[x.code.g + ':' + x.code.code] = true; });
              return out; }""")
            page.evaluate("(u) => localStorage.setItem('nexa:codes:used', JSON.stringify(u))", all_used)
            page.reload(wait_until="domcontentloaded")
            page.wait_for_selector("#co-list li.co", timeout=10000)
            page.wait_for_timeout(300)
            done = page.evaluate("""() => ({ text: document.getElementById('co-next').textContent,
              link: !!document.querySelector('#co-next .co-next-go') })""")
            check("all-used bar shows 모두 사용 완료!", "모두 사용 완료!" in done["text"] and not done["link"])
            ctx.close()

            # ================================================================
            # D. /calendar/
            # ================================================================
            print("\n=== /calendar/ ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(f"{base}/calendar/", wait_until="domcontentloaded")
            page.wait_for_selector("#next-list li", timeout=10000)
            page.wait_for_timeout(400)
            cal_state = page.evaluate("""() => {
              const up = window.__NEXACAL__.upcoming();
              const rail = document.getElementById('rail-next').textContent.trim();
              const sub = document.getElementById('rail-next-sub').textContent.trim();
              const firstLiText = (document.querySelector('#next-list li') || {}).innerText || '';
              const sorted = up.every((e, i) => i === 0 || up[i-1].nextActionMs <= e.nextActionMs);
              const runningLater = up.some(e => !e.running) && up.some(e => e.running) &&
                (up.find(e => e.running).nextActionMs > up.find(e => !e.running).nextActionMs);
              return { n: up.length, rail, sub, firstLiText, sorted,
                       firstCountdown: up.length ? up[0].countdown : '', firstRunning: up.length ? up[0].running : null,
                       runningLater, hasNoun: up.slice(0, 5).every(e => /(만료|마감|종료|시작) (D[+-]-?\\d+|D-\\d+|D\\+\\d+)|오늘 (만료|마감|종료|시작)|종료 D-|오늘 종료/.test(e.countdown)),
                       listCount: document.getElementById('list-count').textContent };
            }""")
            check("calendar upcoming sorted by nextActionMs", cal_state["n"] > 0 and cal_state["sorted"])
            if cal_state["runningLater"]:
                check("calendar running-late event is not first (next action nearest)",
                      cal_state["firstRunning"] is False)
            check("calendar rail-next == first upcoming countdown",
                  cal_state["rail"] == cal_state["firstCountdown"] and cal_state["firstCountdown"] in cal_state["firstLiText"])
            check("calendar countdowns use type nouns", cal_state["hasNoun"])
            check("calendar list-count uses 남은 일정 wording", "남은 일정" in cal_state["listCount"])
            page.locator('#cal-range [data-cal-range="30"]').click()
            page.wait_for_timeout(200)
            range_note = page.evaluate("() => document.getElementById('cal-range-note').textContent")
            check("calendar 30-day note avoids duplicate 전체 wording",
                  bool(range_note) and "전체" not in range_note
                  and ("모두 있습니다" in range_note or "남은 일정" in range_note))
            health = page_health(page)
            check("calendar overflow 0", health["overflow"] == 0)
            check("calendar broken images 0", health["broken"] == 0)
            check("calendar page errors 0", len(page_errors) == 0)
            ctx.close()

            # ================================================================
            # E. /my/
            # ================================================================
            print("\n=== /my/ ===")
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(f"{base}/my/#tab-codes", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            my_state = page.evaluate("""() => {
              const helper = document.getElementById('codes-helper');
              const hero = document.getElementById('my-verified-at');
              const card = document.getElementById('codes-verified-at');
              const ver = (window.NEXA_CODES && window.NEXA_CODES.verifiedAt) || '';
              return { helperH: helper ? helper.getBoundingClientRect().height : 0,
                       helperText: helper ? helper.textContent : '',
                       hero: hero ? hero.textContent : '', card: card ? card.textContent : '',
                       ver, hasOld: document.body.innerText.includes('2026-12-17 09:20') };
            }""")
            check("my codes-helper visible with criterion", my_state["helperH"] > 0 and "집계 기준" in my_state["helperText"])
            ver_short = my_state["ver"].replace(" KST", "")
            check("my verified timestamp matches NEXA_CODES.verifiedAt",
                  ver_short in my_state["hero"] and my_state["ver"] in my_state["card"] and not my_state["hasOld"])
            health = page_health(page)
            check("my overflow 0", health["overflow"] == 0)
            check("my broken images 0", health["broken"] == 0)
            check("my page errors 0", len(page_errors) == 0)
            ctx.close()

            # ================================================================
            # F. about (3 languages)
            # ================================================================
            print("\n=== about ===")
            for path, needle, old in (
                ("/ko/about/", "게임 14개 타이틀", "지금은 아난타(ANANTA)의 데이터가 채워져 있고"),
                ("/en/about/", "14 game titles", "ANANTA currently has live data"),
                ("/zh-hant/about/", "14 款遊戲", "目前《無限大》已填入資料"),
            ):
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                page_errors = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(200)
                t = page.evaluate("() => document.body.innerText")
                health = page_health(page)
                check(f"about {path} updated 14-title copy", needle in t and old not in t)
                check(f"about {path} overflow 0/broken 0/errors 0",
                      health["overflow"] == 0 and health["broken"] == 0 and len(page_errors) == 0)
                ctx.close()

            # ================================================================
            # G. game hubs
            # ================================================================
            for slug, cls, game_label, auto in (
                ("genshin", "gi-redeem", "genshin", True),
                ("starrail", "sr-redeem", "starrail", True),
                ("wuwa", "wu-redeem", "wuwa", False),
            ):
                print(f"\n=== hub /{slug}/ ===")
                for vname, vp in VIEWPORTS:
                    ctx = browser.new_context(viewport=vp)
                    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
                    ctx.route("**/*", route_handler)
                    page = ctx.new_page()
                    page_errors = []
                    page.on("pageerror", lambda e: page_errors.append(str(e)))
                    page.goto(f"{base}/{slug}/#tab-codes", wait_until="domcontentloaded")
                    page.wait_for_timeout(700)
                    if page.locator(f"#{slug}-codes, #tab-codes").count():
                        try:
                            page.click("#tab-codes")
                        except Exception:
                            pass
                    page.wait_for_timeout(300)
                    hub = page.evaluate("""(cls) => {
                      const links = [...document.querySelectorAll('.' + cls)];
                      const shared = window.NEXA_CODES;
                      return { n: links.length,
                        rows: links.slice(0, 30).map(a => {
                          const game = a.dataset.redeemGame, code = a.dataset.redeemCode;
                          return { game, code, auto: a.dataset.redeemAuto, href: a.getAttribute('href'),
                                   label: a.textContent.trim(),
                                   expected: shared && shared.redeemUrl ? shared.redeemUrl(game, code) : '' };
                        }) };
                    }""", cls)
                    check(f"[{vname}] {slug} hub redeem links exist ({hub['n']})", hub["n"] > 0)
                    if auto:
                        ok = all(r["auto"] == "1" and r["label"] == "바로 교환 ↗" and r["href"] == r["expected"]
                                 and "?code=" in r["href"] and r["expected"].startswith(
                                     "https://genshin.hoyoverse.com/ko/gift?code=" if slug == "genshin" else "https://hsr.hoyoverse.com/gift?code=")
                                 for r in hub["rows"])
                        check(f"[{vname}] {slug} hub links ?code= + 바로 교환 ↗", ok)
                    else:
                        ok = all(r["auto"] == "0" and r["label"] == "복사 후 열기" and "?" not in r["href"]
                                 and r["href"] == r["expected"] for r in hub["rows"])
                        check(f"[{vname}] {slug} hub manual links no query + 복사 후 열기", ok)
                    health = page_health(page)
                    check(f"[{vname}] {slug} hub overflow 0/broken 0/errors 0",
                          health["overflow"] == 0 and health["broken"] == 0 and len(page_errors) == 0)
                    if vname == "390x844" and shots:
                        page.screenshot(path=str(shots / f"local-hub-{slug}-{vname}.jpg"), type="jpeg", quality=90)
                    ctx.close()

            # genshin hub first redeem link click: ?code= URL + clipboard copy
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page.goto(f"{base}/genshin/#tab-codes", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            try:
                page.click("#tab-codes")
            except Exception:
                pass
            page.wait_for_timeout(250)
            g0 = page.evaluate("""() => { const a = document.querySelector('.gi-redeem');
              return { code: a.dataset.redeemCode, href: a.getAttribute('href') }; }""")
            with ctx.expect_page(timeout=8000) as pinfo:
                page.locator(".gi-redeem").first.click()
            popup = pinfo.value
            popup.wait_for_load_state("domcontentloaded")
            check("genshin hub click opens ?code= page", g0["href"] in popup.url)
            popup.close()
            page.wait_for_timeout(250)
            check("genshin hub click copies code", page.evaluate("() => navigator.clipboard.readText()") == g0["code"])
            ctx.close()

            print("\n=== hub /silver-palace/ ===")
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.route("**/*", route_handler)
            page = ctx.new_page()
            page_errors = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto(f"{base}/silver-palace/", wait_until="domcontentloaded")
            page.wait_for_timeout(700)
            sp = page.evaluate("""() => {
              const l = [...document.querySelectorAll('[data-coupon-redeem]')];
              return { n: l.length, visible: l.filter(a => a.offsetWidth > 0 || a.offsetHeight > 0).length,
                       hrefs: l.map(a => a.getAttribute('href')), shared: !!window.NEXA_CODES };
            }""")
            check("silver-palace coupon redeem links present + hidden when expired",
                  sp["n"] >= 2 and sp["visible"] == 0 and all(h for h in sp["hrefs"]) and sp["shared"])  # 189-B: 만료 시에도 href 유지(숨김+tabindex=-1)
            health = page_health(page)
            check("silver-palace overflow 0/broken 0/errors 0",
                  health["overflow"] == 0 and health["broken"] == 0 and len(page_errors) == 0)
            ctx.close()

            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
