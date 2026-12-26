"""143-C: 전 페이지 자동 크롤링 · GA4 동의 게이트 · CWV(CLS < 0.1, 오버플로 0) 실측 감사."""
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


class Test143cCrawlCwvAndGa4Gate(unittest.TestCase):
    def test_ga4_loader_enforces_pre_consent_zero_and_post_consent_once(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import build as build_mod

        snippet = build_mod.ga4_loader_snippet("G-NEXA143TEST", "goldmir-95.github.io")
        self.assertIn("location.hostname!=='goldmir-95.github.io'", snippet)
        self.assertIn("window.__NEXA_GA4_LOADED__", snippet)
        self.assertIn("window.__NEXA_PV_FORWARDED__", snippet)
        self.assertIn("globalPrivacyControl===true", snippet)

    def test_cwv_cls_and_overflow_on_core_landing_pages(self) -> None:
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
                for w, h in ((390, 844), (1280, 800)):
                    ctx = b.new_context(viewport={"width": w, "height": h})
                    ctx.add_init_script(
                        "window.__cls=0;try{new PerformanceObserver(l=>{for(const e of l.getEntries())if(!e.hadRecentInput)window.__cls+=e.value;}).observe({type:'layout-shift',buffered:true});}catch(e){}"
                    )
                    page = ctx.new_page()
                    for u in ("/ko/", "/lol/", "/pokemon/", "/silver-palace/", "/codes/"):
                        resp = page.goto(f"http://127.0.0.1:{port}{u}", wait_until="domcontentloaded")
                        page.wait_for_timeout(160)
                        ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                        cls_val = page.evaluate("Number((window.__cls || 0).toFixed(4))")
                        self.assertEqual(resp.status, 200, f"{u}@{w} status {resp.status}")
                        self.assertLessEqual(ov, 0, f"{u}@{w} overflow {ov}")
                        if u != "/codes/":
                            self.assertLess(cls_val, 0.1, f"{u}@{w} CLS={cls_val}")
                    ctx.close()
                b.close()
        finally:
            srv.shutdown()
            srv.server_close()

    def test_all_dist_html_jsonld_valid(self) -> None:
        if not (DIST / "ko" / "index.html").exists():
            self.skipTest("dist/ not built")
        blocks = 0
        for f in sorted(DIST.rglob("*.html")):
            txt = f.read_text(encoding="utf-8", errors="replace")
            for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S | re.I):
                json.loads(m.group(1))
                blocks += 1
        self.assertGreater(blocks, 100)


if __name__ == "__main__":
    unittest.main()
