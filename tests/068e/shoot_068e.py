#!/usr/bin/env python3
"""068-E 한 화면 흐름 — Playwright Chromium 스크린샷 · DOM 검수.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/068e/shoot_068e.py [output_dir]

dist/ 를 로컬 HTTP 서버로 열어 calendar · feed · MY 를
390×844 · 1280×800, 라이트/다크 12장으로 찍고 첫 화면 흐름 수치를 출력합니다.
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
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-068e-oneflow"
SEED = {
    "nexa:favs:v1": json.dumps([
        {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
        {"slug": "starrail"}, {"slug": "lol"},
    ]),
}
THEME_KEYS = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}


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
    problems = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for theme in ("light", "dark"):
                for label, w, h in (("390x844", 390, 844), ("1280x800", 1280, 800)):
                    for page in ("calendar", "feed", "my"):
                        ctx = browser.new_context(viewport={"width": w, "height": h})
                        seed_js = "(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); localStorage.setItem(%s, %s); })()" % (
                            json.dumps(SEED), json.dumps(THEME_KEYS[page]), json.dumps(theme))
                        ctx.add_init_script(seed_js)
                        pg = ctx.new_page()
                        errs = []
                        pg.on("pageerror", lambda e: errs.append(str(e)))
                        pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
                        pg.on("response", lambda r: errs.append(f"http {r.status} {r.url}") if r.status >= 400 and "giscus.app" not in r.url else None)
                        pg.goto(f"{base}/{page}/", wait_until="networkidle")
                        pg.wait_for_timeout(300)
                        shot = OUT / f"{page}-{label}-{theme}.png"
                        pg.screenshot(path=str(shot))
                        info = pg.evaluate("""() => {
                          const el = (id) => document.getElementById(id);
                          const h = (n) => n ? Math.round(n.getBoundingClientRect().height) : null;
                          const visible = (n) => !!(n && !n.hidden && n.getClientRects().length);
                          const top = el('of-top');
                          const order = top ? Array.from(top.querySelectorAll('.of-card')).map(x => x.className) : [];
                          const firstScreen = top ? (top.getBoundingClientRect().height) : null;
                          const cta = Array.from(document.querySelectorAll('#of-top button, #of-top a.of-coupon, #of-top a.of-patch, #of-dock a'))
                            .filter(visible).map(x => ({t: (x.innerText || x.getAttribute('aria-label') || '').trim().slice(0, 18), h: h(x), w: Math.round(x.getBoundingClientRect().width)}));
                          return {
                            theme: document.documentElement.dataset.theme,
                            top: !!top,
                            order,
                            favRow: el('of-fav-row') ? el('of-fav-row').innerText.replace(/\\n/g, ' ').slice(0, 80) : null,
                            today: el('of-today-line') ? el('of-today-line').innerText.slice(0, 120) : null,
                            scope: el('of-scope') ? el('of-scope').innerText.replace(/\\n/g, ' ') : null,
                            coupons: visible(el('of-coupons')) ? el('of-coupons').innerText.replace(/\\n/g, ' ').slice(0, 140) : null,
                            patches: visible(el('of-patches')) ? el('of-patches').innerText.replace(/\\n/g, ' ').slice(0, 160) : null,
                            dock: el('of-dock') ? (getComputedStyle(el('of-dock')).display !== 'none' ? el('of-dock').innerText.replace(/\\n/g, ' ') : 'hidden') : null,
                            overflowX: document.documentElement.scrollWidth - window.innerWidth,
                            smallCta: cta.filter(x => x.h < 44).slice(0, 5),
                            ctaCount: cta.length,
                            topHeight: firstScreen ? Math.round(firstScreen) : null
                          };
                        }""")
                        print(f"[{theme} {label} {page}] errs={errs[:2]}")
                        print("  ", json.dumps(info, ensure_ascii=False))
                        if errs:
                            problems.append(f"{theme} {label} {page}: console/page error {errs[:2]}")
                        if info["overflowX"] > 0:
                            problems.append(f"{theme} {label} {page}: 가로 넘침 {info['overflowX']}px")
                        if not info["top"]:
                            problems.append(f"{theme} {label} {page}: #of-top 없음")
                        if label == "390x844" and info["dock"] == "hidden":
                            problems.append(f"390 {page}: 하단 한 손 바가 숨겨짐")
                        if info["smallCta"]:
                            problems.append(f"{theme} {label} {page}: 44px 미만 조작 {info['smallCta']}")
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
