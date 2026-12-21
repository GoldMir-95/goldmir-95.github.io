#!/usr/bin/env python3
"""071-E 홈·calendar·feed·MY 모바일 한 손 조작 — Playwright Chromium 스크린샷 · 첫 화면 검수.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/071e/shoot_071e.py [output_dir]

dist/ 를 로컬 HTTP 서버로 열어 390×844 대표 컷(홈 ko/en/zh-hant · calendar · feed · MY · 다크)과
1280×800 홈을 찍고, 첫 화면 핵심 노출 수치를 출력합니다.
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
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-071e-mobile-onehand"
FAVS = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])
RECENT = json.dumps(["명조 4.0", "원신"])
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

SHOTS = [
    ("ko", "ko/", 390, 844, "light"),
    ("ko", "ko/", 390, 844, "dark"),
    ("en", "en/", 390, 844, "light"),
    ("zh-hant", "zh-hant/", 390, 844, "light"),
    ("calendar", "calendar/", 390, 844, "light"),
    ("calendar", "calendar/", 390, 844, "dark"),
    ("feed", "feed/", 390, 844, "light"),
    ("my", "my/", 390, 844, "light"),
    ("ko", "ko/", 1280, 800, "light"),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    handler = functools.partial(Quiet, directory=str(DIST))
    srv = socketserver.TCPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    srv, base = serve()
    problems: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for name, route, w, h, theme in SHOTS:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                seed = {
                    "nexa:favs:v1": FAVS, "nexa:recent-search:v1": RECENT,
                    "nexa:theme:v1": theme, "nexa:onboarded:v1": json.dumps({"v": 1}),
                }
                for key in TOOL_THEME_KEY.values():
                    seed[key] = theme
                ctx.add_init_script("(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(seed))
                pg = ctx.new_page()
                errs: list[str] = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: errs.append("console:" + m.text)
                      if m.type == "error" and "Failed to load resource" not in m.text else None)
                pg.on("response", lambda r: errs.append(f"http {r.status} {r.url}")
                      if r.status >= 400 and "giscus.app" not in r.url else None)
                pg.goto(f"{base}/{route}", wait_until="networkidle")
                pg.wait_for_timeout(400)
                if theme == "dark" and name not in TOOL_THEME_KEY:
                    pg.evaluate("document.documentElement.setAttribute('data-theme','dark')")
                    pg.wait_for_timeout(350)
                label = f"{w}x{h}"
                shot = OUT / f"{name}-{label}-{theme}.png"
                pg.screenshot(path=str(shot))
                info = pg.evaluate("""() => {
                  const q = (s) => document.querySelector(s);
                  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {top: Math.round(b.top + scrollY), bottom: Math.round(b.bottom + scrollY), h: Math.round(b.height)}; };
                  const dock = q('#of-dock'); const dockVis = dock && getComputedStyle(dock).display !== 'none';
                  return {
                    theme: document.documentElement.getAttribute('data-theme'),
                    oftop: R(q('#of-top')), quick: R(q('.hf-quick')), rank: R(q('.hf-rank')),
                    panel: R(q('#panel-list, #feed-panel, #panel-overview')),
                    dock: dockVis ? R(dock) : null,
                    overflowX: document.documentElement.scrollWidth - window.innerWidth,
                  };
                }""")
                print(f"[{name} {label} {theme}] errs={errs[:2]} {json.dumps(info, ensure_ascii=False)}")
                if errs:
                    problems.append(f"{name} {label} {theme}: {errs[:2]}")
                if info["overflowX"] > 0:
                    problems.append(f"{name} {label} {theme}: 가로 넘침 {info['overflowX']}px")
                if label == "390x844":
                    cover = info["dock"]["top"] if info["dock"] else h
                    if info["quick"] and info["quick"]["bottom"] > cover:
                        problems.append(f"{name} {theme}: 빠른 이동 하단 {info['quick']['bottom']} > 하단 바 위 {cover}")
                    if info["panel"] and info["panel"]["top"] > h:
                        problems.append(f"{name} {theme}: 본문 패널이 첫 화면 밖 {info['panel']['top']}")
                elif info["quick"] and info["quick"]["bottom"] > h:
                    problems.append(f"{name} {label}: 빠른 이동 하단 {info['quick']['bottom']} > {h}")
                ctx.close()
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
