#!/usr/bin/env python3
"""072-E 홈·calendar·feed·MY 첫 화면 4요소 — Playwright Chromium 스크린샷.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \
      python3 tests/072e/shoot_072e.py [output_dir]

KST 2026-12-21 20:40 (실버 쿠폰 1 + 패치 2건)에 390×844 · 1280×800 대표 컷을 찍고
첫 화면 4요소 수치를 출력합니다.
"""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
DIST = ROOT / "dist"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-072e-abovefold"
KST = timezone(timedelta(hours=9))
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)
FAVS_SIX = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])
FAVS_SEVEN = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"}, {"slug": "tft"},
])
FAVS_TWELVE = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"}, {"slug": "tft"},
    {"slug": "palworld-mobile"}, {"slug": "gta-6"}, {"slug": "arc-raiders"},
    {"slug": "dednet"}, {"slug": "maplestory"},
])
RECENT = json.dumps(["명조 4.0", "원신"])
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

# (파일명, 경로, 너비, 높이, 테마, 즐겨찾기)
SHOTS = [
    ("ko-390x844-light", "ko/", 390, 844, "light", FAVS_SIX),
    ("ko-390x844-dark", "ko/", 390, 844, "dark", FAVS_SIX),
    ("ko-390x844-light-fav12", "ko/", 390, 844, "light", FAVS_TWELVE),
    ("ko-390x844-dark-fav7", "ko/", 390, 844, "dark", FAVS_SEVEN),
    ("en-390x844-light", "en/", 390, 844, "light", FAVS_SIX),
    ("zh-hant-390x844-light", "zh-hant/", 390, 844, "light", FAVS_SIX),
    ("calendar-390x844-light", "calendar/", 390, 844, "light", FAVS_SIX),
    ("calendar-390x844-dark", "calendar/", 390, 844, "dark", FAVS_SIX),
    ("feed-390x844-light", "feed/", 390, 844, "light", FAVS_SIX),
    ("my-390x844-light", "my/", 390, 844, "light", FAVS_SIX),
    ("ko-1280x800-light", "ko/", 1280, 800, "light", FAVS_SIX),
    ("calendar-1280x800-light", "calendar/", 1280, 800, "light", FAVS_SIX),
    ("feed-1280x800-light", "feed/", 1280, 800, "light", FAVS_SIX),
    ("my-1280x800-light", "my/", 1280, 800, "light", FAVS_SIX),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve() -> tuple[socketserver.TCPServer, str]:
    srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def main() -> int:
    if not DIST.exists():
        print("dist/ 가 없습니다. 먼저 python3 scripts/build.py --clean 을 실행하세요.", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    srv, base = serve()
    problems: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for fname, route, w, h, theme, favs in SHOTS:
                name = route.strip("/")
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          timezone_id="Asia/Seoul", locale="ko-KR")
                seed = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:favs:v1": favs,
                        "nexa:recent-search:v1": RECENT, "nexa:theme:v1": theme}
                for key in TOOL_THEME_KEY.values():
                    seed[key] = theme
                ctx.add_init_script("(() => { const s=%s; for (const k in s) localStorage.setItem(k, s[k]); })()" % json.dumps(seed))
                pg = ctx.new_page()
                errs: list[str] = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.on("console", lambda m: errs.append("console:" + m.text)
                      if m.type == "error" and "Failed to load resource" not in m.text else None)
                pg.clock.install(time=AT)
                pg.clock.pause_at(AT)
                pg.goto(f"{base}/{route}", wait_until="networkidle")
                pg.wait_for_timeout(350)
                if theme == "dark" and name not in TOOL_THEME_KEY:
                    pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
                    pg.wait_for_timeout(300)
                pg.screenshot(path=str(OUT / f"{fname}.png"))
                info = pg.evaluate("""() => {
                  const q = (s) => document.querySelector(s);
                  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {t:+(b.top+scrollY).toFixed(1), b:+(b.bottom+scrollY).toFixed(1)}; };
                  const dock = q('#of-dock'); const dockVis = dock && getComputedStyle(dock).display !== 'none';
                  const dockTop = dockVis ? +(dock.getBoundingClientRect().top + scrollY).toFixed(1) : null;
                  return {
                    scrollY: Math.round(scrollY), overflowX: document.documentElement.scrollWidth - window.innerWidth,
                    dockTop, oftop: R(q('#of-top')), coupons: R(q('#of-coupons')), patches: R(q('#of-patches')),
                    quick: R(q('.hf-quick')), card: R(q('#panel-list .nx-card, #feed-panel .nx-card, #panel-overview .nx-card')),
                  };
                }""")
                cover = info["dockTop"] if info["dockTop"] is not None else h
                print(f"[{fname}] errs={errs[:2]} scrollY={info['scrollY']} cover={cover} "
                      f"of={info['oftop']['b']} coupons={info['coupons']['b']} patches={info['patches']['b']} "
                      f"quick={info['quick']['b'] if info['quick'] else None} cardT={info['card']['t'] if info['card'] else None} "
                      f"ovX={info['overflowX']}")
                if errs:
                    problems.append(f"{fname}: {errs[:2]}")
                if info["scrollY"] != 0 or info["overflowX"] != 0:
                    problems.append(f"{fname}: scrollY/overflowX={info['scrollY']}/{info['overflowX']}")
                if info["oftop"]["b"] > cover + 0.5 or (info["patches"]["b"] if info["patches"] else 0) > cover + 0.5:
                    problems.append(f"{fname}: 4요소가 커버 {cover} 아래")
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
