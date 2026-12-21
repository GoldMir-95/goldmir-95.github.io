#!/usr/bin/env python3
"""071-E PR #118 리뷰 — 세 정렬 모드(기본·이름순·최신순)에서 개인화 순서·배지·버튼 상태 검증.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/071e/test_sort_modes_071e.py

dist/ 를 로컬 HTTP 서버로 열어 한국어 홈을 검증합니다.
  · 기본·이름순·최신순 각각에서 초기 로드 · 탭 복귀(focus/pageshow) · 즐겨찾기 변경 · 새로고침 뒤
    정렬 버튼 상태(aria-pressed)·저장값(nexa:hub-sort:v1)과 실제 카드 순서·배지(내 게임/최근 방문)·
    is-mine 클래스가 일치합니다.
  · 기본 정렬에서만 개인화 순서(내 게임 우선)를 적용하고, 이름순·최신순에서는 genre.js 가 정렬한
    순서를 유지합니다(PR #118 리뷰: focus/pageshow 뒤 개인화 순서가 덮어쓴 버그 회귀 방지).
  · 정렬 버튼을 눌러 기본→이름순→최신순→기본으로 돌아올 때도 순서·버튼·배지가 맞고,
    기본으로 돌아오면 개인화 순서가 다시 적용됩니다.
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"

FAVS_ONE = [{"slug": "palworld-mobile", "name": "팰월드 모바일", "url": "/palworld-mobile/"}]
FAVS_TWO = FAVS_ONE + [{"slug": "genshin", "name": "원신", "url": "/genshin/"}]
VISITED = [{"slug": "starrail", "title": "붕괴: 스타레일", "url": "/starrail/", "t": 2000}]

STATE_JS = r"""() => {
  const blocks = Array.from(document.querySelectorAll('#games .genre-block')).map(b => ({
    id: b.getAttribute('data-genre-group'),
    cards: Array.from(b.querySelectorAll('.game-grid > [data-genre-card]')).map(c => ({
      slug: c.getAttribute('data-slug') || '',
      name: c.getAttribute('data-name') || '',
      updated: c.getAttribute('data-updated') || '',
      idx: Number(c.getAttribute('data-sort-idx') || 0),
      cls: c.className,
      badge: (() => { const x = c.querySelector('.hf-card-badge'); return x ? {kind: x.getAttribute('data-hf-card-badge'), text: x.textContent} : null; })(),
    })),
  }));
  const pressed = Array.from(document.querySelectorAll('[data-game-sort]'))
    .filter(b => b.getAttribute('aria-pressed') === 'true').map(b => b.getAttribute('data-game-sort'));
  return {
    blocks, pressed,
    stored: localStorage.getItem('nexa:hub-sort:v1'),
    favs: JSON.parse(localStorage.getItem('nexa:favs:v1') || '[]').map(x => x.slug),
  };
}"""


def expected_order(cards, mode, favs, visited):
    fav_idx = {s: i for i, s in enumerate(favs)}
    vis_idx = {}
    for i, s in enumerate(visited):
        if s not in fav_idx and s not in vis_idx:
            vis_idx[s] = i
    if mode == "name":
        return [c["slug"] for c in sorted(cards, key=lambda c: (c["name"], c["idx"]))]
    if mode == "fresh":
        with_date = [c for c in cards if c["updated"]]
        without = [c for c in cards if not c["updated"]]
        with_date.sort(key=lambda c: (c["updated"], -c["idx"]), reverse=True)
        without.sort(key=lambda c: c["idx"])
        return [c["slug"] for c in with_date + without]

    def rank(c):
        s = c["slug"]
        if s in fav_idx:
            return fav_idx[s]
        if s in vis_idx:
            return 100 + vis_idx[s]
        return 1000 + c["idx"]
    return [c["slug"] for c in sorted(cards, key=rank)]


def expected_badges(cards, favs, visited):
    fav = set(favs)
    vis = set(visited)
    out = {}
    for c in cards:
        s = c["slug"]
        if not s:
            continue
        if s in fav:
            out[s] = ("fav", "내 게임")
        elif s in vis:
            out[s] = ("visited", "최근 방문")
    return out


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed_js(items):
    return ("(() => { if (sessionStorage.getItem('__seeded')) return; sessionStorage.setItem('__seeded', '1');"
            " const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items))


def main() -> int:
    if not DIST.exists():
        print("dist/ 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.")
        return 1
    srv, base = serve()
    problems: list[str] = []
    checks = 0

    def ok(cond: bool, msg: str) -> None:
        nonlocal checks
        checks += 1
        if not cond:
            problems.append(msg)

    def verify(tag, state, mode, favs, visited):
        ok(state["pressed"] == [mode], f"{tag} 버튼 상태 {state['pressed']} ≠ [{mode}]")
        ok(state["stored"] == mode, f"{tag} 저장값 {state['stored']} ≠ {mode}")
        for block in state["blocks"]:
            cards = block["cards"]
            exp = expected_order(cards, mode, favs, visited)
            got = [c["slug"] for c in cards]
            ok(got == exp, f"{tag} {block['id']} 카드 순서 {got} ≠ {exp}")
            eb = expected_badges(cards, favs, visited)
            gb = {c["slug"]: (c["badge"]["kind"], c["badge"]["text"]) for c in cards if c["badge"]}
            ok(gb == eb, f"{tag} {block['id']} 배지 {gb} ≠ {eb}")
            for c in cards:
                if c["slug"]:
                    ok(("is-mine" in c["cls"]) == (c["slug"] in favs),
                       f"{tag} {block['id']} {c['slug']} is-mine 클래스 불일치: {c['cls']}")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()

            for mode in ("default", "name", "fresh"):
                items = {
                    "nexa:onboarded:v1": json.dumps({"v": 1}),
                    "nexa:theme:v1": "light",
                    "nexa:favs:v1": json.dumps(FAVS_ONE, ensure_ascii=False),
                    "nexa:visited:v1": json.dumps(VISITED, ensure_ascii=False),
                    "nexa:hub-sort:v1": mode,
                }
                ctx = browser.new_context(viewport={"width": 1280, "height": 800})
                ctx.add_init_script(seed_js(items))
                pg = ctx.new_page()
                errs: list[str] = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(f"{base}/ko/", wait_until="networkidle")
                pg.wait_for_timeout(300)

                tag = f"[{mode}] 초기"
                verify(tag, pg.evaluate(STATE_JS), mode, ["palworld-mobile"], ["starrail"])
                ok(not errs, f"{tag} 페이지 오류: {errs}")

                pg.evaluate("window.dispatchEvent(new Event('focus')); window.dispatchEvent(new PageTransitionEvent('pageshow'));")
                pg.wait_for_timeout(150)
                verify(f"[{mode}] focus/pageshow", pg.evaluate(STATE_JS), mode,
                       ["palworld-mobile"], ["starrail"])

                pg.click('#games [data-fav-toggle="genshin"]')
                pg.wait_for_timeout(200)
                state = pg.evaluate(STATE_JS)
                ok("genshin" in state["favs"], f"[{mode}] 즐겨찾기 저장 실패: {state['favs']}")
                verify(f"[{mode}] 즐겨찾기 추가 후", state, mode,
                       ["palworld-mobile", "genshin"], ["starrail"])

                pg.evaluate("window.dispatchEvent(new Event('focus')); window.dispatchEvent(new PageTransitionEvent('pageshow'));")
                pg.wait_for_timeout(150)
                verify(f"[{mode}] 즐겨찾기 후 focus/pageshow", pg.evaluate(STATE_JS), mode,
                       ["palworld-mobile", "genshin"], ["starrail"])

                pg.reload(wait_until="networkidle")
                pg.wait_for_timeout(300)
                verify(f"[{mode}] 새로고침 후", pg.evaluate(STATE_JS), mode,
                       ["palworld-mobile", "genshin"], ["starrail"])
                ok(not errs, f"[{mode}] 전체 페이지 오류: {errs}")
                ctx.close()

            items = {
                "nexa:onboarded:v1": json.dumps({"v": 1}),
                "nexa:theme:v1": "light",
                "nexa:favs:v1": json.dumps(FAVS_ONE, ensure_ascii=False),
                "nexa:visited:v1": json.dumps(VISITED, ensure_ascii=False),
            }
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            ctx.add_init_script(seed_js(items))
            pg = ctx.new_page()
            pg.goto(f"{base}/ko/", wait_until="networkidle")
            pg.wait_for_timeout(300)
            for mode in ("default", "name", "fresh", "default"):
                pg.click(f'[data-game-sort="{mode}"]')
                pg.wait_for_timeout(150)
                verify(f"[버튼 {mode}]", pg.evaluate(STATE_JS), mode,
                       ["palworld-mobile"], ["starrail"])
                pg.evaluate("window.dispatchEvent(new Event('focus')); window.dispatchEvent(new PageTransitionEvent('pageshow'));")
                pg.wait_for_timeout(150)
                verify(f"[버튼 {mode}] focus/pageshow", pg.evaluate(STATE_JS), mode,
                       ["palworld-mobile"], ["starrail"])
            ctx.close()
            browser.close()
    finally:
        srv.shutdown()

    if problems:
        print("\n".join("FAIL " + x for x in problems[:60]))
        print(f"{checks} checks, {len(problems)} failed")
        return 1
    print(f"071-E sort modes browser tests OK ({checks} checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
