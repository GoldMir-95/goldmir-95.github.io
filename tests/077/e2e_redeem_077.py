#!/usr/bin/env python3
"""077 리딤코드 원클릭 자동입력 딥링크 — Playwright E2E (로컬 dist, 390×844 · 1280×800).

    python3 tests/077/e2e_redeem_077.py [--dist dist] [--shots 폴더]

검증 항목
- 원신·스타레일·실버 팰리스 카드: 공식 교환 href == https://…?code=<CODE> (encodeURIComponent)
  · 라벨 ‘바로 교환 ↗’ · data-redeem-auto="1"
- 명조·포켓몬 챔피언스 카드: href 에 ?code= 없음(가짜 쿼리 금지) · 라벨 ‘게임 내 입력’
- 공식 교환 클릭: 새 탭 열림 + 클립보드에 코드 자동 복사 + 토스트(1클릭 ‘사용 완료’ 버튼)
- 토스트 ‘사용 완료’ 클릭: localStorage(nexa:codes:used) 저장 · 체크박스 checked · 카드 is-used
- 토스트 ‘되돌리기’ 클릭: 저장 해제 · 체크박스 unchecked
- 명조(수동) 클릭: 복사 + ‘게임 안에서 붙여넣기만 하세요’ 토스트
- 가로 오버플로 0 · 깨진 이미지 0 · 페이지 오류 0
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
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
            for vname, vp in VIEWPORTS:
                print(f"\n=== viewport {vname} ===")
                ctx = browser.new_context(viewport=vp)
                ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)

                external_stub = {"n": 0}

                def route_handler(route):
                    url = route.request.url
                    if url.startswith(base) or url.startswith("data:") or url.startswith("blob:"):
                        route.continue_()
                        return
                    external_stub["n"] += 1
                    path = url.split("?", 1)[0].lower()
                    if path.endswith(".js") or ".js/" in path:
                        route.fulfill(status=200, content_type="application/javascript", body="")
                    elif path.endswith(".css"):
                        route.fulfill(status=200, content_type="text/css", body="")
                    elif path.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico")):
                        route.fulfill(status=200, content_type="image/gif", body=b"")
                    else:
                        route.fulfill(status=200, content_type="text/html",
                                      body="<html><body>external-stub</body></html>")

                ctx.route("**/*", route_handler)
                page = ctx.new_page()
                page_errors: list[str] = []
                page.on("pageerror", lambda e: page_errors.append(str(e)))

                page.goto(f"{base}/codes/", wait_until="domcontentloaded")
                page.wait_for_selector("#co-list li.co", timeout=10000)
                page.wait_for_timeout(300)

                state = page.evaluate("""() => {
                  const out = { overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                                broken: [...document.images].filter(i => i.complete && i.naturalWidth === 0).length,
                                links: [], count: document.querySelectorAll('#co-list li.co').length };
                  document.querySelectorAll('#co-list li.co .redeem-link').forEach(a => {
                    out.links.push({ game: a.dataset.redeemGame, code: a.dataset.redeemCode,
                      id: a.dataset.redeemId, auto: a.dataset.redeemAuto, href: a.getAttribute('href'),
                      label: a.textContent.trim(), title: a.getAttribute('title') || '',
                      aria: a.getAttribute('aria-label') || '' });
                  });
                  return out;
                }""")
                check(f"[{vname}] cards rendered", state["count"] > 0 and len(state["links"]) > 0)
                check(f"[{vname}] horizontal overflow 0", state["overflow"] == 0)
                check(f"[{vname}] broken images 0", state["broken"] == 0)

                by_game: dict[str, list[dict]] = {}
                for l in state["links"]:
                    by_game.setdefault(l["game"], []).append(l)

                expected = {
                    "genshin": "https://genshin.hoyoverse.com/ko/gift?code=",
                    "starrail": "https://hsr.hoyoverse.com/gift?code=",
                    "silver": "https://silverpalace.elementagames.com/special/gift/?code=",
                }
                for game, prefix in expected.items():
                    rows = by_game.get(game, [])
                    ok_rows = all(r["href"] == prefix + quote(r["code"], safe="") for r in rows)
                    ok_auto = all(r["auto"] == "1" and r["label"] == "바로 교환 ↗" for r in rows)
                    check(f"[{vname}] {game} href ?code= on all {len(rows)} cards", bool(rows) and ok_rows)
                    check(f"[{vname}] {game} auto label/tooltips", ok_auto and all("자동 입력" in r["title"] for r in rows))

                for game in ("wuwa", "pokemon"):
                    rows = by_game.get(game, [])
                    ok_manual = all(r["auto"] == "0" and "?" not in r["href"] and r["label"] == "게임 내 입력" for r in rows)
                    check(f"[{vname}] {game} no fake ?code= + manual label ({len(rows)})", bool(rows) and ok_manual)

                # --- 자동입력 게임(원신) 클릭: 클립보드 복사 + 토스트 + 1클릭 사용 완료/되돌리기 ---
                gen_rows = by_game.get("genshin", [])
                if gen_rows:
                    g0 = gen_rows[0]
                    gid = g0["id"]
                    code = g0["code"]
                    link = page.locator(f'#co-list li.co[data-id="{gid}"] .redeem-link')
                    with ctx.expect_page(timeout=8000) as pinfo:
                        link.click()
                    popup = pinfo.value
                    popup.wait_for_load_state("domcontentloaded")
                    check(f"[{vname}] click opens new tab", popup is not None)
                    popup.close()
                    page.wait_for_timeout(200)

                    clip = page.evaluate("() => navigator.clipboard.readText()")
                    check(f"[{vname}] clipboard has code on click", clip == code)
                    toast = page.evaluate("""() => { const t = document.getElementById('toast');
                      return { cls: t.className, text: t.textContent, used: !!t.querySelector('[data-toast-used]'),
                               undo: !!t.querySelector('[data-toast-undo]') }; }""")
                    check(f"[{vname}] redeem toast visible with auto message",
                          "has-act" in toast["cls"] and "is-on" in toast["cls"]
                          and "코드를 채워 열었어요" in toast["text"] and code in toast["text"])
                    check(f"[{vname}] toast has 1-click used button", toast["used"] and not toast["undo"])

                    page.locator("#toast [data-toast-used]").click()
                    page.wait_for_timeout(150)
                    used_state = page.evaluate("""(gid) => {
                      const raw = localStorage.getItem('nexa:codes:used') || '{}';
                      let used = {}; try { used = JSON.parse(raw); } catch (e) {}
                      const cb = document.querySelector('input[data-used="' + gid + '"]');
                      const li = document.querySelector('li.co[data-id="' + gid + '"]');
                      const t = document.getElementById('toast');
                      return { stored: used[gid] === true || used[gid] === '1',
                               checked: !!(cb && cb.checked), isUsed: !!(li && li.classList.contains('is-used')),
                               undo: !!t.querySelector('[data-toast-undo]') };
                    }""", gid)
                    check(f"[{vname}] toast used marks storage/checkbox/card",
                          used_state["stored"] and used_state["checked"] and used_state["isUsed"])
                    check(f"[{vname}] toast switches to undo button", used_state["undo"])

                    page.locator("#toast [data-toast-undo]").click()
                    page.wait_for_timeout(150)
                    undone = page.evaluate("""(gid) => {
                      const raw = localStorage.getItem('nexa:codes:used') || '{}';
                      let used = {}; try { used = JSON.parse(raw); } catch (e) {}
                      const cb = document.querySelector('input[data-used="' + gid + '"]');
                      const li = document.querySelector('li.co[data-id="' + gid + '"]');
                      return { stored: !!used[gid], checked: !!(cb && cb.checked),
                               isUsed: !!(li && li.classList.contains('is-used')) };
                    }""", gid)
                    check(f"[{vname}] toast undo restores unused state",
                          (not undone["stored"]) and (not undone["checked"]) and (not undone["isUsed"]))

                # --- 수동 게임(명조) 클릭: 복사 + 수동 안내 토스트 ---
                wuwa_rows = by_game.get("wuwa", [])
                if wuwa_rows:
                    w0 = wuwa_rows[0]
                    link = page.locator(f'#co-list li.co[data-id="{w0["id"]}"] .redeem-link')
                    with ctx.expect_page(timeout=8000) as pinfo:
                        link.click()
                    popup = pinfo.value
                    popup.wait_for_load_state("domcontentloaded")
                    popup.close()
                    page.wait_for_timeout(200)
                    clip = page.evaluate("() => navigator.clipboard.readText()")
                    toast = page.evaluate("() => document.getElementById('toast').textContent")
                    check(f"[{vname}] manual click copies code", clip == w0["code"])
                    check(f"[{vname}] manual toast explains paste",
                          "코드 복사됨" in toast and "붙여넣기만 하세요" in toast and w0["code"] in toast)

                check(f"[{vname}] page errors 0", len(page_errors) == 0)
                if page_errors:
                    print("page errors:", page_errors[:3])

                if shots:
                    if vp["width"] <= 480:
                        page.evaluate("() => { const li = document.querySelector('#co-list li.co'); if (li) li.scrollIntoView({block: 'start'}); window.scrollBy(0, -64); }")
                        page.wait_for_timeout(200)
                        page.screenshot(path=str(shots / f"codes-ko-{vname}-toast.jpg"), type="jpeg", quality=90)
                    # 토스트를 정리하고 깨끗한 화면으로 촬영
                    page.evaluate("() => { const t = document.getElementById('toast'); t.classList.remove('is-on','has-act'); t.textContent=''; }")
                    page.wait_for_timeout(250)
                    out = shots / f"codes-ko-{vname}.jpg"
                    page.screenshot(path=str(out), type="jpeg", quality=90)
                    print("shot:", out)

                ctx.close()
            browser.close()
    finally:
        server.shutdown()

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
