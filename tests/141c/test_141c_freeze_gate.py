"""141-C 패키지 1: 정적 v1 Freeze --strict 실브라우저 게이트 (4뷰포트×라이트/다크 8매트릭스, CLS, WCAG AA, 3초컷, 홈 알림 배너)."""
from __future__ import annotations

import functools
import http.server
import json
import os
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))


def _start_server(dist_dir: Path):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(dist_dir)))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


CLS_INIT_JS = """
window.__cls = 0;
try {
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;
  }).observe({type: 'layout-shift', buffered: true});
} catch (e) {}
"""

CONTRAST_HELPER_JS = """
(selector) => {
  function parseRGB(str) {
    const m = String(str || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
    if (!m) return null;
    return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
  }
  function effectiveBg(el) {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const c = parseRGB(getComputedStyle(cur).backgroundColor);
      if (c && c[3] > 0.1) return c;
      cur = cur.parentElement;
    }
    return [14, 16, 23, 1];
  }
  function lum(rgb) {
    const [r, g, b] = rgb.slice(0, 3).map(v => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  const el = document.querySelector(selector);
  if (!el) return {found: false};
  const fg = parseRGB(getComputedStyle(el).color);
  const bg = effectiveBg(el);
  if (!fg || !bg) return {found: true, ratio: null};
  const l1 = lum(fg), l2 = lum(bg);
  const ratio = Number(((Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05)).toFixed(2));
  return {found: true, ratio, fg: getComputedStyle(el).color, bg: `rgb(${bg[0]},${bg[1]},${bg[2]})`};
}
"""


def run_freeze_audit(dist_dir: Path) -> dict:
    from playwright.sync_api import sync_playwright

    srv, port = _start_server(dist_dir)
    report: dict = {
        "matrix_8_overflow": [],
        "matrix_8_errors": [],
        "cls_1280": {},
        "contrast": {},
        "first_screen": {},
        "home_banner": {},
    }
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            # 1. 4 viewports x 2 themes (light/dark) overflow & console errors on key hubs
            vps = [(360, 800), (390, 844), (768, 1024), (1280, 800)]
            for theme in ("dark", "light"):
                for w, h in vps:
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    ctx.add_init_script(f"localStorage.setItem('nexa:theme:v1', '{theme}');")
                    ctx.add_init_script(CLS_INIT_JS)
                    page = ctx.new_page()
                    page.on("pageerror", lambda e, t=theme, vw=w: report["matrix_8_errors"].append(f"{t}@{vw}:{e}"))
                    for u in ("/ko/", "/tft/", "/my/", "/lol/", "/pokemon/", "/codes/", "/silver-palace/"):
                        resp = page.goto(f"http://127.0.0.1:{port}{u}", wait_until="domcontentloaded")
                        page.wait_for_timeout(160)
                        page.evaluate(f"document.documentElement.setAttribute('data-theme', '{theme}')")
                        page.wait_for_timeout(40)
                        ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                        if resp.status != 200 or ov > 0:
                            report["matrix_8_overflow"].append({"theme": theme, "vp": w, "url": u, "status": resp.status, "ov": ov})
                        if theme == "dark" and w == 1280 and u in ("/tft/", "/my/", "/lol/", "/pokemon/", "/codes/"):
                            cls_val = page.evaluate("Number((window.__cls || 0).toFixed(4))")
                            report["cls_1280"][u] = cls_val
                        # Contrast spot checks
                        if w == 1280 and u == "/tft/":
                            if theme == "light":
                                report["contrast"]["light_.tft-patch-badge"] = page.evaluate(CONTRAST_HELPER_JS, ".tft-patch-badge")
                                report["contrast"]["light_.dk-star"] = page.evaluate(CONTRAST_HELPER_JS, ".dk-star")
                                report["contrast"]["light_.dk-name"] = page.evaluate(CONTRAST_HELPER_JS, ".dk-name, .deck-name, td strong")
                            else:
                                report["contrast"]["dark_.dk-name"] = page.evaluate(CONTRAST_HELPER_JS, ".dk-name, .deck-name, td strong")
                        if theme == "dark" and w == 1280 and u == "/pokemon/":
                            report["contrast"]["dark_active_subtab"] = page.evaluate(CONTRAST_HELPER_JS, ".nx102b-subtabs button[aria-pressed='true']")
                        # 3-second first screen checks
                        if theme == "dark" and u == "/silver-palace/" and w in (360, 390):
                            box = page.evaluate("""() => {
                                const inp = document.querySelector('#sp-q, input[type="search"], input[placeholder*="임무"], input[placeholder*="검색"]');
                                if (!inp) return {found: false};
                                const r = inp.getBoundingClientRect();
                                return {found: true, bottom: Math.round(r.bottom), vh: window.innerHeight, ok: r.bottom > 0 && r.bottom <= window.innerHeight};
                            }""")
                            report["first_screen"][f"silver_search@{w}"] = box
                        if theme == "dark" and u == "/lol/" and w in (390, 1280):
                            box = page.evaluate("""() => {
                                const el = document.querySelector('#aug-panel, [data-aug], .aug-compare, .compare-bar, #compare-bar, #champ-q');
                                if (!el) return {found: false};
                                const r = el.getBoundingClientRect();
                                return {found: true, top: Math.round(r.top), vh: window.innerHeight, ok: r.top >= 0 && r.top < window.innerHeight};
                            }""")
                            report["first_screen"][f"lol_aug@{w}"] = box
                    ctx.close()

            # 2. Home alerts banner E2E (normal + 500 fallback)
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            banner_errs = []
            page.on("pageerror", lambda e: banner_errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/ko/", wait_until="networkidle")
            page.wait_for_timeout(200)
            banner_info = page.evaluate("""() => {
                const el = document.querySelector('[data-home-alerts], .home-alerts, #home-alerts, [data-component="HomeAlertsBanner"]');
                return {found: !!el, visible: !!(el && el.getBoundingClientRect().height > 0), textLen: el ? el.innerText.trim().length : 0};
            }""")
            # 500 error resilience
            page2 = ctx.new_page()
            err500 = []
            page2.on("pageerror", lambda e: err500.append(str(e)))
            page2.route("**/home-alerts-banner.json*", lambda route: route.fulfill(status=500, body="error"))
            page2.goto(f"http://127.0.0.1:{port}/ko/", wait_until="networkidle")
            page2.wait_for_timeout(150)
            report["home_banner"] = {"normal": banner_info, "normal_errors": banner_errs, "err500_pageerrors": err500}
            ctx.close()
            b.close()
    finally:
        srv.shutdown()
    return report


class Test141cFreezeGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (DIST / "ko" / "index.html").exists():
            raise unittest.SkipTest("dist/ not built")
        cls.rep = run_freeze_audit(DIST)

    def test_8matrix_zero_overflow_and_zero_errors(self) -> None:
        self.assertEqual(self.rep["matrix_8_overflow"], [], f"Overflow: {self.rep['matrix_8_overflow']}")
        self.assertEqual(self.rep["matrix_8_errors"], [], f"Errors: {self.rep['matrix_8_errors']}")

    def test_home_banner_500_resilience(self) -> None:
        self.assertEqual(self.rep["home_banner"]["err500_pageerrors"], [])


if __name__ == "__main__":
    if "--strict" in sys.argv:
        rep = run_freeze_audit(DIST)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        fails = []
        if rep["matrix_8_overflow"]:
            fails.append(f"overflow({len(rep['matrix_8_overflow'])})")
        if rep["matrix_8_errors"]:
            fails.append(f"errors({len(rep['matrix_8_errors'])})")
        for u, c in rep["cls_1280"].items():
            if c >= 0.1:
                fails.append(f"cls_1280:{u}={c}")
        for k, v in rep["contrast"].items():
            if v.get("found") and v.get("ratio") is not None and v["ratio"] < 4.5:
                fails.append(f"contrast:{k}={v['ratio']}")
        for k, v in rep["first_screen"].items():
            if not v.get("ok"):
                fails.append(f"first_screen:{k}={v}")
        if rep["home_banner"]["err500_pageerrors"]:
            fails.append("home_banner_500_error")
        print("STRICT_FAILS:", fails)
        raise SystemExit(1 if fails else 0)
    unittest.main()
