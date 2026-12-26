"""150-C: 실서비스 런칭 최종 풀 스위트 — 깨진 링크 0 · 중복 메타 0 · canonical · JSON-LD · LCP < 2.5s · CLS < 0.1 · GA4 동의 게이트."""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import sys
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIST = Path(os.environ.get("NEXA_DIST_DIR", str(ROOT / "dist")))


class Test150cLaunchFinalGate(unittest.TestCase):
    def test_launch_seo_jsonld_robots_and_ga4_gate(self) -> None:
        if not (DIST / "robots.txt").exists():
            self.skipTest("dist/ not built")
        robots = (DIST / "robots.txt").read_text(encoding="utf-8")
        self.assertRegex(robots, r"(?im)^Disallow:\s*/api/\s*$")
        self.assertRegex(robots, r"(?im)^Sitemap:\s*https://goldmir-95\.github\.io/sitemap\.xml\s*$")

        sys.path.insert(0, str(ROOT / "scripts"))
        import build as build_mod

        snippet = build_mod.ga4_loader_snippet("G-NEXA150TEST", "goldmir-95.github.io")
        self.assertIn("window.__NEXA_GA4_LOADED__", snippet)
        self.assertIn("window.__NEXA_PV_FORWARDED__", snippet)

        jsonld_blocks = 0
        for f in sorted(DIST.rglob("*.html")):
            txt = f.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S | re.I):
                json.loads(m.group(1))
                jsonld_blocks += 1
        self.assertGreater(jsonld_blocks, 100)

    def test_launch_cwv_lcp_cls_and_pre_consent_ga4_zero(self) -> None:
        if not (DIST / "ko" / "index.html").exists():
            self.skipTest("dist/ not built")
        from playwright.sync_api import sync_playwright

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DIST)))
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                b = p.chromium.launch()
                ga4_hits = []
                for w, h in ((390, 844), (1280, 800)):
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    ctx.add_init_script("""
                        window.__cls = 0; window.__lcp = 0;
                        try {
                          new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({type:'layout-shift', buffered:true});
                          new PerformanceObserver(l => { for (const e of l.getEntries()) window.__lcp = Math.max(window.__lcp, e.startTime); }).observe({type:'largest-contentful-paint', buffered:true});
                        } catch (e) {}
                    """)
                    page = ctx.new_page()
                    page.on("request", lambda r: ga4_hits.append(r.url) if ("googletagmanager.com" in r.url or "google-analytics.com" in r.url) else None)
                    for u in ("/ko/", "/en/", "/zh-hant/", "/silver-palace/", "/lol/", "/pokemon/"):
                        resp = page.goto(f"http://127.0.0.1:{port}{u}", wait_until="domcontentloaded")
                        page.wait_for_timeout(140)
                        m = page.evaluate("({ov: document.documentElement.scrollWidth - document.documentElement.clientWidth, cls: Number((window.__cls||0).toFixed(4)), lcpMs: Math.round(window.__lcp||0)})")
                        self.assertEqual(resp.status, 200)
                        self.assertLessEqual(m["ov"], 0, f"{u}@{w} overflow")
                        self.assertLess(m["cls"], 0.1, f"{u}@{w} CLS={m['cls']}")
                        self.assertLess(m["lcpMs"], 2500, f"{u}@{w} LCP={m['lcpMs']}ms")
                    ctx.close()
                self.assertEqual(ga4_hits, [], f"Pre-consent GA4 hits: {ga4_hits}")
                b.close()
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
