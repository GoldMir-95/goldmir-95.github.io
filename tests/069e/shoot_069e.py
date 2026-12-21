#!/usr/bin/env python3
"""069-E 홈 한 화면 흐름 — Playwright Chromium 스크린샷 · 육안 검수용.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/069e/shoot_069e.py [output_dir]

dist/ 를 로컬 HTTP 서버로 열어 홈(/)을 390×844 · 1280×800 × 라이트/다크 ×
즐겨찾기 있음/없음, 인기 검색 클릭(검색 결과), 내 게임 우선 게임 목록, en/zh 화면으로 찍습니다.
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-069e-homeflow"
FAVS = [
    {"slug": "lol", "name": "리그 오브 레전드", "url": "/lol/", "color": "#c8aa6e", "img": "/assets/img/games/lol.webp"},
    {"slug": "wuwa", "name": "명조", "url": "/wuwa/", "color": "#4fd3e0", "img": "/assets/img/games/wuwa.webp"},
]
VISITED = [
    {"slug": "starrail", "title": "붕괴: 스타레일", "url": "/starrail/", "t": 2000},
    {"slug": "genshin", "title": "원신", "url": "/genshin/", "t": 1000},
]
RECENT = ["명조 4.0", "원신"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def seed(theme: str, favs: list | None = None, recent: list | None = None, visited: list | None = None) -> str:
    items = {"nexa:theme:v1": theme, "nexa:onboarded:v1": json.dumps({"v": 1})}
    items["nexa:favs:v1"] = json.dumps(favs or [], ensure_ascii=False)
    items["nexa:visited:v1"] = json.dumps(visited or [], ensure_ascii=False)
    items["nexa:recent-search:v1"] = json.dumps(recent or [], ensure_ascii=False)
    return "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(items)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    srv, base = serve()
    problems: list[str] = []

    def capture(browser, name: str, *, path="/ko/", w=390, h=844, theme="light", favs=None, recent=None,
                visited=None, action=None):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        ctx.add_init_script(seed(theme, favs, recent, visited))
        pg = ctx.new_page()
        errs: list[str] = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append("console:" + m.text)
              if m.type == "error" and "Failed to load resource" not in m.text else None)
        pg.goto(f"{base}{path}", wait_until="networkidle")
        pg.wait_for_timeout(250)
        if action:
            action(pg)
            pg.wait_for_timeout(350)
        shot = OUT / f"{name}.png"
        pg.screenshot(path=str(shot))
        info = pg.evaluate(r"""() => ({
          theme: document.documentElement.getAttribute('data-theme') || 'dark',
          overflowX: document.documentElement.scrollWidth - window.innerWidth,
          quickBottom: Math.round(document.querySelector('.hf-quick').getBoundingClientRect().bottom + scrollY),
          rows: Array.from(document.querySelectorAll('.hf-rank-row')).map(r => r.getAttribute('data-hf-slug') + ':' + r.getAttribute('data-hf-kind')),
          chips: Array.from(document.querySelectorAll('.hf-chip')).map(c => c.textContent),
          recent: Array.from(document.querySelectorAll('[data-home-recent-chip]')).map(b => b.getAttribute('data-home-recent-chip')),
          searchOpen: document.querySelector('.quick-search--inline [data-search-panel]') ? !document.querySelector('.quick-search--inline [data-search-panel]').hidden : null,
          scrollY: Math.round(scrollY)
        })""")
        print(f"[{name}] errs={errs[:2]} " + json.dumps(info, ensure_ascii=False))
        if errs:
            problems.append(f"{name}: {errs[:2]}")
        if info["overflowX"] > 0:
            problems.append(f"{name}: 가로 넘침 {info['overflowX']}px")
        ctx.close()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    capture(browser, f"home-{label}-{theme}-fav", w=w, h=h, theme=theme, favs=FAVS, visited=VISITED, recent=RECENT)
                    capture(browser, f"home-{label}-{theme}-new", w=w, h=h, theme=theme)
            capture(browser, "home-390x844-search", theme="light", favs=FAVS, visited=VISITED, recent=RECENT,
                    action=lambda pg: pg.click('[data-hot-term="명조 4.0"]'))
            capture(browser, "home-1280x800-search", w=1280, h=800, theme="light", favs=FAVS, visited=VISITED, recent=RECENT,
                    action=lambda pg: pg.click('[data-hot-term="명조 4.0"]'))
            capture(browser, "home-390x844-recent", theme="light", favs=FAVS, visited=VISITED, recent=RECENT,
                    action=lambda pg: pg.click('.quick-search--inline [data-search-input]'))
            capture(browser, "home-390x844-games", theme="light", favs=FAVS, visited=VISITED, recent=RECENT,
                    action=lambda pg: pg.evaluate("const el=document.querySelector('#games [data-genre-group=\"rpg\"]'); window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - 140, behavior: 'instant'})"))
            capture(browser, "home-390x844-en", path="/en/", theme="light", favs=FAVS, visited=VISITED, recent=["WuWa 4.0"])
            capture(browser, "home-390x844-zh", path="/zh-hant/", theme="light", favs=FAVS, visited=VISITED, recent=["鳴潮 4.0"])
            browser.close()
    finally:
        srv.shutdown()
    if problems:
        print("\n".join(problems))
        return 1
    print(f"shots OK → {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
