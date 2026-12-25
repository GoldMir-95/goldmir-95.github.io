#!/usr/bin/env python3
"""실제 브라우저(Playwright Chromium) 기반 독립 허브 6종 스크롤·탭·해시 회귀 검증.

대상: lol, pokemon, maplestory, arc-raiders, tft, sts2
해상도: 360px, 390px, 1280px
검증: 최초 진입, 뒤로가기/앞으로가기 스크롤 복원, 탭 전환 및 새로고침 복원,
      해시 직접 진입, 고정 헤더 콘텐츠 가려짐 방지, localStorage 보존, 콘솔 오류 0.

107-A 메모: 이 컨테이너에서는 Playwright Chromium 이 libnspr4 를 찾지 못해 실행 전
  LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu 가 필요했습니다(HANDOFF.md 132행과 동일).
  환경 조건만 맞추면 6개 허브 × 3개 해상도(360·390·1280px) 통과 — 테스트 내용은 수정 없음.
"""
from __future__ import annotations

import functools
import pathlib
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

HUBS = [
    ("lol", "tab-mayhem", "tab-augments", "nexa:lol:theme"),
    ("pokemon", "tab-rank", "tab-type", "nexa:pkm:theme"),
    ("maplestory", "tab-jobs", "tab-boss", "nexa:maple:theme"),
    ("arc-raiders", "tab-weapons", "tab-planner", "nexa:arc:theme"),
    ("tft", "tab-decks", "tab-items", "nexa:tft:theme"),
    ("sts2", "tab-cards", "tab-builds", "nexa:sts2:theme"),
]

VIEWPORTS = [
    ("360", {"width": 360, "height": 800}),
    ("390", {"width": 390, "height": 844}),
    ("1280", {"width": 1280, "height": 900}),
]


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _measure(page):
    return page.evaluate("""() => {
      const sticky = Array.from(document.querySelectorAll('.nx-top, .nx-tabbar')).reduce((m, el) => {
        const cs = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return (cs.position === 'sticky' || cs.position === 'fixed') && r.height > 0
          ? Math.max(m, Math.round(r.bottom)) : m;
      }, 0);
      const h1 = document.querySelector('h1');
      const h1Top = h1 ? Math.round(h1.getBoundingClientRect().top) : null;
      const activeTab = document.querySelector('[role="tab"][aria-selected="true"]');
      return {
        hash: location.hash,
        y: Math.round(window.scrollY),
        maxY: Math.max(0, Math.round(document.documentElement.scrollHeight - window.innerHeight)),
        sr: history.scrollRestoration,
        overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        stickyBot: sticky,
        h1Top,
        activeTab: activeTab ? activeTab.id : null,
        theme: document.documentElement.dataset.theme || document.documentElement.getAttribute('data-theme') || '',
      };
    }""")


def main() -> int:
    if not DIST.is_dir():
        print("[browser] dist/ 없음 — python3 scripts/build.py --clean 먼저 실행", file=sys.stderr)
        return 1

    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=str(DIST)))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for vp_name, vp in VIEWPORTS:
                for slug, def_tab, sec_tab, theme_key in HUBS:
                    ctx = browser.new_context(viewport=vp)
                    page = ctx.new_page()
                    page_errors: list[str] = []
                    page.on("pageerror", lambda e: page_errors.append(str(e)))
                    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())

                    # 기존 사용자 저장 데이터 시드
                    page.goto(f"{base}/ko/", wait_until="load")
                    page.evaluate(
                        f"() => {{ localStorage.setItem('{theme_key}', 'light'); "
                        "localStorage.setItem('nexa:favs:v1', JSON.stringify([{slug:'lol',name:'LoL'}])); }"
                    )

                    # 1. 최초 진입
                    page.goto(f"{base}/{slug}/", wait_until="load")
                    page.wait_for_timeout(180)
                    m_init = _measure(page)
                    if m_init["y"] != 0:
                        errors.append(f"[{vp_name}][{slug}] 초기 scrollY={m_init['y']} != 0")
                    if m_init["hash"] != "":
                        errors.append(f"[{vp_name}][{slug}] 초기 hash='{m_init['hash']}' != ''")
                    if m_init["sr"] != "auto":
                        errors.append(f"[{vp_name}][{slug}] scrollRestoration={m_init['sr']} != auto")
                    if m_init["overflowX"] != 0:
                        errors.append(f"[{vp_name}][{slug}] overflowX={m_init['overflowX']}")
                    if m_init["h1Top"] is None or m_init["h1Top"] < m_init["stickyBot"]:
                        errors.append(f"[{vp_name}][{slug}] 초기 h1 가려짐: {m_init['h1Top']} < {m_init['stickyBot']}")
                    if m_init["activeTab"] != def_tab:
                        errors.append(f"[{vp_name}][{slug}] 기본 탭 불일치: {m_init['activeTab']} != {def_tab}")
                    if m_init["theme"] != "light":
                        errors.append(f"[{vp_name}][{slug}] 저장 테마 미복원: {m_init['theme']}")

                    # 2. 뒤로가기 / 앞으로가기 스크롤 복원
                    target_hub_y = min(600, max(0, m_init["maxY"] - 50))
                    page.evaluate(f"window.scrollTo(0, {target_hub_y})")
                    page.wait_for_timeout(120)
                    page.goto(f"{base}/ko/", wait_until="load")
                    page.wait_for_timeout(120)
                    page.evaluate("window.scrollTo(0, 400)")
                    page.wait_for_timeout(120)
                    ko_y = page.evaluate("Math.round(window.scrollY)")

                    page.go_back(wait_until="load")
                    page.wait_for_timeout(220)
                    y_back = page.evaluate("Math.round(window.scrollY)")
                    if abs(y_back - target_hub_y) > 80 or y_back < int(target_hub_y * 0.8):
                        errors.append(f"[{vp_name}][{slug}] 뒤로가기 스크롤 미복원: {target_hub_y} -> {y_back}")

                    page.go_forward(wait_until="load")
                    page.wait_for_timeout(220)
                    y_fwd = page.evaluate("Math.round(window.scrollY)")
                    if abs(y_fwd - ko_y) > 80 or y_fwd < int(ko_y * 0.8):
                        errors.append(f"[{vp_name}][{slug}] 앞으로가기 스크롤 미복원: {ko_y} -> {y_fwd}")

                    page.go_back(wait_until="load")
                    page.wait_for_timeout(220)
                    y_back2 = page.evaluate("Math.round(window.scrollY)")
                    if abs(y_back2 - target_hub_y) > 80 or y_back2 < int(target_hub_y * 0.8):
                        errors.append(f"[{vp_name}][{slug}] 2차 뒤로가기 스크롤 미복원: {target_hub_y} -> {y_back2}")

                    # 3. 탭 전환 위치 유지 + 새로고침 복원
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(80)
                    page.locator(f"#{sec_tab}").first.click()
                    page.wait_for_timeout(180)
                    m_tab = _measure(page)
                    if m_tab["activeTab"] != sec_tab or m_tab["hash"] != f"#{sec_tab}":
                        errors.append(f"[{vp_name}][{slug}] 탭 전환 실패: tab={m_tab['activeTab']} hash={m_tab['hash']}")
                    if m_tab["y"] != 0 or (m_tab["h1Top"] is not None and m_tab["h1Top"] < m_tab["stickyBot"]):
                        errors.append(f"[{vp_name}][{slug}] 탭 전환 후 스크롤/가려짐: y={m_tab['y']} h1={m_tab['h1Top']}")

                    reload_y = min(450, max(0, m_tab["maxY"] - 50))
                    page.evaluate(f"window.scrollTo(0, {reload_y})")
                    page.wait_for_timeout(120)
                    page.reload(wait_until="load")
                    page.wait_for_timeout(220)
                    m_rel = _measure(page)
                    if m_rel["activeTab"] != sec_tab:
                        errors.append(f"[{vp_name}][{slug}] 새로고침 후 탭 소실: {m_rel['activeTab']} != {sec_tab}")
                    if reload_y >= 100 and (abs(m_rel["y"] - reload_y) > 80 or m_rel["y"] < int(reload_y * 0.8)):
                        errors.append(f"[{vp_name}][{slug}] 새로고침 스크롤 미복원: {reload_y} -> {m_rel['y']}")

                    storage_ok = page.evaluate(
                        "() => (localStorage.getItem('nexa:favs:v1') || '').includes('lol') && "
                        f"localStorage.getItem('{theme_key}') === 'light'"
                    )
                    if not storage_ok:
                        errors.append(f"[{vp_name}][{slug}] localStorage 데이터 유실")

                    # 4. 해시 URL 직접 진입
                    p2 = ctx.new_page()
                    p2.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
                    p2.goto(f"{base}/{slug}/#{sec_tab}", wait_until="load")
                    p2.wait_for_timeout(200)
                    m_hash = _measure(p2)
                    if m_hash["activeTab"] != sec_tab:
                        errors.append(f"[{vp_name}][{slug}] 해시 직접 진입 탭 실패: {m_hash['activeTab']} != {sec_tab}")
                    if m_hash["h1Top"] is None or m_hash["h1Top"] < m_hash["stickyBot"]:
                        errors.append(
                            f"[{vp_name}][{slug}] 해시 직접 진입 h1 가려짐: {m_hash['h1Top']} < {m_hash['stickyBot']}"
                        )

                    # 5. LoL 전용 #champ= 딥링크 보존 확인
                    if slug == "lol" and vp_name == "390":
                        p3 = ctx.new_page()
                        p3.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.abort())
                        p3.goto(f"{base}/lol/#champ=ahri", wait_until="load")
                        p3.wait_for_timeout(200)
                        if not p3.evaluate("() => document.querySelector('#modal.open, .modal.open') !== null"):
                            errors.append("[390][lol] #champ=ahri 모달 미오픈")

                    if page_errors:
                        errors.append(f"[{vp_name}][{slug}] pageerrors: {page_errors}")

                    print(
                        f"[browser][{vp_name}][{slug}] init(y={m_init['y']},h1={m_init['h1Top']}/st={m_init['stickyBot']},ov={m_init['overflowX']}) "
                        f"| back({target_hub_y}->{y_back}) fwd({ko_y}->{y_fwd}) "
                        f"| reload({reload_y}->{m_rel['y']},tab={m_rel['activeTab']}) "
                        f"| hash(y={m_hash['y']},h1={m_hash['h1Top']},tab={m_hash['activeTab']})",
                        flush=True,
                    )
                    ctx.close()
            browser.close()
    finally:
        server.shutdown()

    if errors:
        for err in errors:
            print(f"[browser] 실패: {err}", file=sys.stderr)
        return 1
    print("[browser] 6개 허브 × 3개 해상도(360·390·1280px) 스크롤·탭·해시 회귀 통과")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
