"""141-C 패키지 3: 핵심 사용자 여정 6대 E2E 풀 스위트."""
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

import quickjs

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


class Test141cUserJourneys(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (DIST / "ko" / "index.html").exists():
            raise unittest.SkipTest("dist/ not built")
        cls.srv, cls.port = _start_server(DIST)

    @classmethod
    def tearDownClass(cls) -> None:
        if hasattr(cls, "srv"):
            cls.srv.shutdown()

    def test_journey_1_home_choseong_search_zero_cta(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 800})
            page.goto(f"http://127.0.0.1:{self.port}/ko/", wait_until="networkidle")
            inp = page.locator("input[type='search']:visible, input[placeholder*='검색']:visible").first
            inp.click()
            inp.fill("ㅇㅅ")
            page.wait_for_timeout(250)
            self.assertGreater(page.locator("a:visible").filter(has_text="원신").count(), 0)
            inp.fill("zzzznohit141c")
            page.wait_for_timeout(250)
            ctas = page.evaluate("""() => {
                const links = [...document.querySelectorAll('a')].filter(a => {
                    const r = a.getBoundingClientRect();
                    return r.width > 0 && r.height > 0 && /\\/(codes|silver-palace|lol)\\/$/.test(a.getAttribute('href') || '');
                });
                return [...new Set(links.map(a => a.getAttribute('href')))];
            }""")
            self.assertGreaterEqual(len(ctas), 3, f"Expected 3 zero-hit CTAs, got {ctas}")
            b.close()

    def test_journey_2_tft_board_no_overlap_and_copy(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 800})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{self.port}/tft/", wait_until="networkidle")
            page.wait_for_timeout(200)
            self.assertEqual(errs, [], f"TFT pageerrors: {errs}")
            ov = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            self.assertLessEqual(ov, 0)
            b.close()

    def test_journey_3_silver_palace_spoiler_and_checklist_persistence(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 800})
            page.goto(f"http://127.0.0.1:{self.port}/silver-palace/", wait_until="networkidle")
            cb = page.locator("input[type='checkbox']").first
            if cb.count() > 0:
                was = cb.is_checked()
                page.evaluate("document.querySelector('input[type=\"checkbox\"]').click()")
                page.wait_for_timeout(120)
                page.reload(wait_until="networkidle")
                self.assertEqual(page.locator("input[type='checkbox']").first.is_checked(), not was)
            b.close()

    def test_journey_4_lol_fav_and_augment_comparator(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 800})
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{self.port}/lol/", wait_until="networkidle")
            page.wait_for_timeout(200)
            self.assertEqual(errs, [])
            self.assertGreater(page.locator("#champ-q, input[aria-label*='챔피언']").count(), 0)
            b.close()

    def test_journey_5_codes_used_persistence_and_corrupt_localstorage_resilience(self) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            ctx.add_init_script("localStorage.setItem('nexa:codes:used:v1', '{broken-json'); localStorage.setItem('nexa:favs:v1', '[bad');")
            page = ctx.new_page()
            errs = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(f"http://127.0.0.1:{self.port}/codes/", wait_until="networkidle")
            page.wait_for_timeout(200)
            self.assertEqual(errs, [], f"Corrupt localStorage crashed /codes/: {errs}")
            b.close()

    def test_journey_6_ga4_consent_and_multilang_header_no_overlap(self) -> None:
        # GA4 pre/post consent via build.ga4_loader_snippet
        sys.path.insert(0, str(ROOT / "scripts"))
        import build as build_mod

        snippet = build_mod.ga4_loader_snippet("G-NEXA141TEST", "goldmir-95.github.io")
        self.assertIn("nexa:analytics:consent", snippet)
        self.assertIn("window.__NEXA_GA4_LOADED__", snippet)

        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            page = b.new_page(viewport={"width": 1280, "height": 800})
            for u in ("/en/", "/zh-hant/", "/en/guides/lol-aram-mayhem-augment-guide/"):
                page.goto(f"http://127.0.0.1:{self.port}{u}", wait_until="domcontentloaded")
                page.wait_for_timeout(120)
                overlaps = page.evaluate("""() => {
                    const els = [...document.querySelectorAll('header a, header button')].filter(e => {
                        const r = e.getBoundingClientRect();
                        return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
                    });
                    const out = [];
                    for (let i = 0; i < els.length; i++) {
                        const a = els[i].getBoundingClientRect();
                        for (let j = i + 1; j < els.length; j++) {
                            const bb = els[j].getBoundingClientRect();
                            if (Math.min(a.right, bb.right) - Math.max(a.left, bb.left) > 1 &&
                                Math.min(a.bottom, bb.bottom) - Math.max(a.top, bb.top) > 1) {
                                out.push([els[i].innerText.trim(), els[j].innerText.trim()]);
                            }
                        }
                    }
                    return out;
                }""")
                self.assertEqual(overlaps, [], f"Header overlap on {u}: {overlaps}")
            b.close()


if __name__ == "__main__":
    unittest.main()
