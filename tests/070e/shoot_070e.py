#!/usr/bin/env python3
"""070-E 전 화면 공통 한 화면 흐름 — Playwright Chromium 스크린샷 · DOM 검수.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/070e/shoot_070e.py [output_dir]

dist/ 를 로컬 HTTP 서버로 열어 홈(ko · en · zh-hant) · calendar · feed · MY · codes · 게임 허브(wuwa · lol) ·
registry 게임(ananta)을 찍고 첫 화면 공통 흐름 수치를 출력합니다.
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
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-070e-global-oneflow"
SEED = {
    "nexa:favs:v1": json.dumps([
        {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
        {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
    ]),
}
THEME_KEYS = {"ko": "nexa:theme", "en": "nexa:theme", "zh-hant": "nexa:theme"}
# (출력 이름, 경로, 테마별 뷰포트)
SHOTS = [
    ("ko", "ko/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("calendar", "calendar/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("feed", "feed/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("my", "my/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("codes", "codes/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("wuwa", "wuwa/", [("390x844", 390, 844, "light"), ("390x844", 390, 844, "dark"), ("1280x800", 1280, 800, "light")]),
    ("en", "en/", [("390x844", 390, 844, "light")]),
    ("zh-hant", "zh-hant/", [("390x844", 390, 844, "light")]),
    ("lol", "lol/", [("390x844", 390, 844, "light")]),
    ("ko-ananta", "ko/ananta/", [("390x844", 390, 844, "light")]),
]
# 068-E 도구 화면은 자체 테마 키를 씁니다(기본이 라이트).
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}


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
            for name, route, shots in SHOTS:
                for label, w, h, theme in shots:
                    ctx = browser.new_context(viewport={"width": w, "height": h})
                    seed_js = "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); localStorage.setItem(%s, %s); })()" % (
                        json.dumps(SEED), json.dumps(TOOL_THEME_KEY.get(name, "nexa:theme")), json.dumps(theme))
                    ctx.add_init_script(seed_js)
                    pg = ctx.new_page()
                    errs: list[str] = []
                    pg.on("pageerror", lambda e: errs.append(str(e)))
                    pg.on("console", lambda m: errs.append("console:" + m.text)
                          if m.type == "error" and "Failed to load resource" not in m.text else None)
                    pg.on("response", lambda r: errs.append(f"http {r.status} {r.url}")
                          if r.status >= 400 and "giscus.app" not in r.url else None)
                    pg.goto(f"{base}/{route}", wait_until="domcontentloaded")
                    pg.wait_for_timeout(350)
                    if theme == "dark" and name not in TOOL_THEME_KEY:
                        pg.evaluate("document.documentElement.setAttribute('data-theme','dark')")
                        pg.wait_for_timeout(450)
                    shot = OUT / f"{name}-{label}-{theme}.png"
                    pg.screenshot(path=str(shot))
                    info = pg.evaluate("""() => {
                      const q = (s) => document.querySelector(s);
                      const top = q('#of-top'), dock = q('#of-dock');
                      const vis = (n) => !!(n && !n.hidden && n.getClientRects().length);
                      return {
                        theme: document.documentElement.getAttribute('data-theme'),
                        cards: top ? Array.from(top.querySelectorAll(':scope > .of-card')).map(x => x.className) : [],
                        line: (q('#of-today-line') || {}).innerText || '',
                        coupons: vis(q('#of-coupons')) ? (q('#of-coupons').innerText || '').replace(/\\n/g, ' ').slice(0, 80) : 'hidden',
                        patches: vis(q('#of-patches')) ? (q('#of-patches').innerText || '').replace(/\\n/g, ' ').slice(0, 80) : 'hidden',
                        dock: dock ? (getComputedStyle(dock).display !== 'none' ? (dock.innerText || '').replace(/\\n/g, ' ') : 'hidden') : 'none',
                        overflowX: document.documentElement.scrollWidth - window.innerWidth,
                      };
                    }""")
                    print(f"[{name} {label} {theme}] errs={errs[:2]}")
                    print("  ", json.dumps(info, ensure_ascii=False))
                    if errs:
                        problems.append(f"{name} {label} {theme}: {errs[:2]}")
                    if info["overflowX"] > 0:
                        problems.append(f"{name} {label} {theme}: 가로 넘침 {info['overflowX']}px")
                    if info["cards"] != ["of-card of-mygames", "of-card of-today"]:
                        problems.append(f"{name} {label} {theme}: 공통 카드 순서 오류 {info['cards']}")
                    if label == "390x844" and info["dock"] == "hidden":
                        problems.append(f"{name} {label} {theme}: 하단 이동 바 숨김")
                    if label == "1280x800" and info["dock"] != "hidden":
                        problems.append(f"{name} {label} {theme}: 데스크톱 하단 이동 바 노출")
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
