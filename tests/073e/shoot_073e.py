#!/usr/bin/env python3
"""073-E 전 화면 하단 이동 바·오늘 핵심 순서 통일 · 허브/코드 센터 첫 화면 압축 — Playwright 스크린샷.

    LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu:/workspace/.deblibs/root/lib/x86_64-linux-gnu \\
      python3 tests/073e/shoot_073e.py [output_dir]

KST 2026-12-21 20:40 (실버 쿠폰 1 + 패치 2건, 즐겨찾기 6개) 에 390×844 · 1280×800 대표 컷을 찍고
첫 화면 수치를 출력합니다.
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
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "screenshots" / "task-073e-dock-today"
KST = timezone(timedelta(hours=9))
AT = datetime(2026, 12, 21, 20, 40, 0, tzinfo=KST)
FAVS_SIX = json.dumps([
    {"slug": "silver-palace"}, {"slug": "genshin"}, {"slug": "wuwa"},
    {"slug": "starrail"}, {"slug": "lol"}, {"slug": "ananta"},
])
RECENT = json.dumps(["명조 4.0", "원신"])
TOOL_THEME_KEY = {"calendar": "nexa:cal:theme", "feed": "nexa:feed:theme", "my": "nexa:my:theme"}

# (파일명, 경로, 너비, 높이, 테마, 첫 핵심 블록 셀렉터)
SHOTS = [
    ("ko-390x844-light", "ko/", 390, 844, "light", ".hf-quick"),
    ("en-390x844-light", "en/", 390, 844, "light", ".hf-quick"),
    ("zh-hant-390x844-light", "zh-hant/", 390, 844, "light", ".hf-quick"),
    ("codes-390x844-light", "codes/", 390, 844, "light", "#co-list li"),
    ("codes-390x844-dark", "codes/", 390, 844, "dark", "#co-list li"),
    ("calendar-390x844-light", "calendar/", 390, 844, "light", "#panel-list .nx-card"),
    ("feed-390x844-light", "feed/", 390, 844, "light", "#feed-panel .nx-card"),
    ("my-390x844-light", "my/", 390, 844, "light", "#panel-overview .nx-card"),
    ("lol-390x844-light", "lol/", 390, 844, "light", "#view-mayhem .card"),
    ("genshin-390x844-light", "genshin/", 390, 844, "light", "#panel-roster .nx-card"),
    ("wuwa-390x844-light", "wuwa/", 390, 844, "light", "#panel-roster .nx-card"),
    ("wuwa-390x844-dark", "wuwa/", 390, 844, "dark", "#panel-roster .nx-card"),
    ("arc-raiders-390x844-light", "arc-raiders/", 390, 844, "light", "#weapons-table"),
    ("silver-palace-390x844-light", "silver-palace/", 390, 844, "light", "#tab-roster"),
    ("tft-390x844-light", "tft/", 390, 844, "light", "#view-decks .nx-card"),
    ("ko-ananta-390x844-light", "ko/ananta/", 390, 844, "light", "#main .nx-grid--2, #main .nx-panel"),
    ("ko-palworld-mobile-390x844-light", "ko/palworld-mobile/", 390, 844, "light", ".know-list"),
    ("ko-dednet-390x844-light", "ko/dednet/", 390, 844, "light", ".know-list"),
    ("ko-1280x800-light", "ko/", 1280, 800, "light", ".hf-quick"),
    ("codes-1280x800-light", "codes/", 1280, 800, "light", "#co-list li"),
    ("wuwa-1280x800-light", "wuwa/", 1280, 800, "light", "#panel-roster .nx-card"),
    ("lol-1280x800-light", "lol/", 1280, 800, "light", "#view-mayhem .card"),
    ("genshin-1280x800-light", "genshin/", 1280, 800, "light", "#panel-roster .nx-card"),
    ("arc-raiders-1280x800-light", "arc-raiders/", 1280, 800, "light", "#weapons-table"),
    ("ko-ananta-1280x800-light", "ko/ananta/", 1280, 800, "light", "#main .nx-grid--2, #main .nx-panel"),
]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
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
            for fname, route, w, h, theme, first_sel in SHOTS:
                name = route.strip("/")
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          timezone_id="Asia/Seoul", locale="ko-KR")
                seed = {"nexa:onboarded:v1": json.dumps({"v": 1}), "nexa:favs:v1": FAVS_SIX,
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
                pg.goto(f"{base}/{route}", wait_until="domcontentloaded")
                pg.wait_for_timeout(800)
                if theme == "dark" and name not in TOOL_THEME_KEY:
                    pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
                    pg.wait_for_timeout(300)
                pg.screenshot(path=str(OUT / f"{fname}.png"))
                info = pg.evaluate("""([sel]) => {
                  const q = (s) => document.querySelector(s);
                  const R = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return {t:+(b.top+scrollY).toFixed(1), b:+(b.bottom+scrollY).toFixed(1)}; };
                  const dock = q('#of-dock'); const dockVis = dock && getComputedStyle(dock).display !== 'none';
                  const dockTop = dockVis ? +(dock.getBoundingClientRect().top + scrollY).toFixed(1) : null;
                  return {
                    scrollY: Math.round(scrollY), overflowX: document.documentElement.scrollWidth - window.innerWidth,
                    dockTop, oftop: R(q('#of-top')), patches: R(q('#of-patches')), first: R(q(sel)),
                  };
                }""", [first_sel])
                cover = info["dockTop"] if info["dockTop"] is not None else h
                print(f"[{fname}] errs={errs[:2]} scrollY={info['scrollY']} cover={cover} "
                      f"of={info['oftop']['b'] if info['oftop'] else None} patches={info['patches']['b'] if info['patches'] else None} "
                      f"first={info['first']['t'] if info['first'] else None} ovX={info['overflowX']}")
                if errs:
                    problems.append(f"{fname}: {errs[:2]}")
                if info["scrollY"] != 0 or info["overflowX"] != 0:
                    problems.append(f"{fname}: scrollY/overflowX={info['scrollY']}/{info['overflowX']}")
                if info["oftop"] and info["oftop"]["b"] > cover + 0.5:
                    problems.append(f"{fname}: 오늘 핵심이 커버 {cover} 아래")
                if not info["first"] or info["first"]["t"] > cover - 60:
                    problems.append(f"{fname}: 첫 핵심 블록이 첫 화면 밖: {info['first']} cover={cover}")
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
