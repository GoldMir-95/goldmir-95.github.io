"""[191-C] Post-PR #336 live Before/After audit & PR #338 merge-readiness tests.

Offline/CI:
    python3 -m unittest discover -s tests/191c -v

Live opt-in (https://goldmir-95.github.io):
    NEXA_RUN_LIVE_191C=1 python3 -m unittest discover -s tests/191c -v
"""
import json
import os
import pathlib
import re
import unittest
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/191c-live-audit-evidence.json"
REPORT_PATH = ROOT / "docs/191c-live-before-after.md"
LIVE_BASE = "https://goldmir-95.github.io"
CANONICAL_7 = (
    "/ko/",
    "/silver-palace/",
    "/lol/",
    "/tft/",
    "/pokemon/",
    "/arc-raiders/",
    "/codes/",
)
SANDBOX_DNS_HOSTS = (
    "googlesyndication.com",
    "googletagmanager.com",
    "google-analytics.com",
    "ddragon.leagueoflegends.com",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "doubleclick.net",
    "adservice.google.com",
)


def _is_sandbox_noise(text: str) -> bool:
    t = text or ""
    return any(h in t for h in SANDBOX_DNS_HOSTS)


class EvidenceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))

    def test_source_and_baseline_metadata(self):
        self.assertEqual(self.data["schema_version"], "191c-live-audit-1.0")
        self.assertTrue(self.data["source_sha"].startswith("870a7da"))
        self.assertTrue(self.data["baseline_pr337_sha"].startswith("eac6b19"))
        self.assertTrue(self.data["pr336_head_sha"].startswith("8581fdd"))
        self.assertEqual(self.data["pr336_deploy_run_id"], 52250381750)

    def test_live_http_seo_and_7_paths(self):
        live = self.data["live_post_336"]
        statuses = live["http_and_seo"]["canonical_7"]
        for p in CANONICAL_7:
            self.assertEqual(statuses.get(p), 200, p)
        self.assertEqual(live["http_and_seo"]["sitemap"]["http"], 200)
        self.assertGreaterEqual(live["http_and_seo"]["sitemap"]["loc_count"], 150)
        self.assertEqual(live["http_and_seo"]["robots"]["http"], 200)

        rows = live["path_audit_7"]
        self.assertEqual(len(rows), 7)
        for row in rows:
            self.assertEqual(row["http"], 200, row["path"])
            self.assertEqual(row["first_party_console_errors"], 0, row["path"])
            self.assertEqual(row["pageerror"], 0, row["path"])
            self.assertEqual(row["anchors_no_href"], 0, row["path"])

    def test_live_9_viewports_cls_lcp_overflow(self):
        live = self.data["live_post_336"]
        self.assertTrue(live["all_9_pass"])
        rows = live["cls_lcp_9"]
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertTrue(row["pass"], f"{row['path']} {row['viewport']}")
            self.assertLess(row["max_cls"], 0.1)
            self.assertLess(row["max_lcp_ms"], 2500)
            self.assertLessEqual(row["max_ovf_px"], 0)
            self.assertEqual(row["first_party_console_errors"], 0)
            self.assertEqual(row["pageerror"], 0)

    def test_before_after_mobile_390_improvements(self):
        m = self.data["live_post_336"]["first_screen"]["mobile_390"]
        d = self.data["live_post_336"]["first_screen"]["desktop_1280"]

        self.assertLess(m["/ko/"]["cardTopY"], 500)
        self.assertTrue(m["/ko/"]["nx172AfterGames"])

        self.assertLess(m["/lol/"]["searchTopY"], 720)
        self.assertEqual(m["/lol/"]["lolPickOrder"], "1")
        self.assertEqual(m["/lol/"]["lolCmpOrder"], "3")
        self.assertTrue(d["/lol/@1280"]["cmpBeforePick"])

        self.assertLess(m["/arc-raiders/"]["scrollHeight"], 6500)
        self.assertIs(m["/arc-raiders/"]["gearFoldOpen"], False)
        self.assertIs(d["/arc-raiders/@1280"]["gearFoldOpen"], True)

    def test_silver_palace_copy_redeem_and_roster(self):
        sp = self.data["live_post_336"]["silver_palace_deep"]
        for vp in ("390x844", "1280x800"):
            info = sp[vp]
            self.assertEqual(info["anchors"]["aNoHrefAll"], 0)
            self.assertEqual(info["anchors"]["aRedeemNoHref"], 0)
            self.assertEqual(info["anchors"]["expiredCount"], 2)
            for a in info["anchors"]["expired"]:
                self.assertTrue(a["hasHref"])
                self.assertEqual(a["display"], "none")
                self.assertEqual(a["ariaHidden"], "true")
                self.assertEqual(a["tabindex"], "-1")
            for slug in ("constabulary-safe", "all-becomes-clear"):
                self.assertTrue(info["copy_missions"][slug]["ok"], f"{vp}:{slug}")
            self.assertTrue(info["roster"]["shrankCleanly"])
            self.assertEqual(info["pageerror"], 0)

    def test_pr338_cross_check_ready(self):
        pr = self.data["pr338_cross_check"]
        self.assertEqual(pr["pr_number"], 338)
        self.assertTrue(pr["head_sha"].startswith("36e5de2"))
        self.assertTrue(pr["base_checked_against"].startswith("870a7da"))
        self.assertEqual(pr["overlap_count"], 0)
        self.assertEqual(pr["conflicts"], 0)
        self.assertTrue(pr["ready"])
        g = pr["gates"]
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["pytest_189a_190a"]["passed"], 28)
        self.assertEqual(g["pytest_189a_190a"]["failed"], 0)
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")
        self.assertEqual(g["audit_seo_schema_rich"]["errors"], 0)
        self.assertEqual(g["audit_seo_schema_rich"]["warnings"], 0)
        sp_hub = next(h for h in g["freshness_dry_run"]["hubs"] if h["slug"] == "silver-palace")
        self.assertEqual(sp_hub["checked_at"], "2026-12-28")
        self.assertEqual(sp_hub["state"], "fresh")
        self.assertFalse(sp_hub["due"])
        self.assertTrue(pr["combined_playwright"]["all_9_pass"])


class ReportAndSourceInvariantTests(unittest.TestCase):
    def test_report_contains_required_comparisons(self):
        text = REPORT_PATH.read_text(encoding="utf-8")
        for token in (
            "870a7da",
            "eac6b19",
            "1,032px",
            "446px",
            "1,254px",
            "654px",
            "12,082px",
            "5,348px",
            "3줄 답변 복사",
            "바로 교환",
            "PR #338",
            "READY",
        ):
            self.assertIn(token, text, token)

    def test_post_336_source_invariants(self):
        build_py = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
        slot = 'data-nx172b-slot'
        self.assertIn(slot, build_py)
        self.assertGreater(build_py.index(slot), build_py.index('id="games"'))

        lol = (ROOT / "site/extra/lol/index.html").read_text(encoding="utf-8")
        self.assertIn("#view-mayhem>.champ-pick{order:1}", lol)
        self.assertIn("#view-mayhem>.cmp-card{order:3}", lol)

        arc = (ROOT / "site/extra/arc-raiders/index.html").read_text(encoding="utf-8")
        self.assertIn("189-B 묶음3", arc)
        self.assertIn('<details class="arc-gear-fold" open>', arc)

        sp = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
        self.assertIn("let currentShareSummary = \"\";", sp)
        self.assertNotIn("JSON.stringify(shareSummary)", sp)
        self.assertIn("#roster-grid:empty { min-height: 1003px; }", sp)
        self.assertNotIn("#roster-grid { min-height: 820px; }", sp)


@unittest.skipUnless(
    os.environ.get("NEXA_RUN_LIVE_191C") == "1",
    "Set NEXA_RUN_LIVE_191C=1 to run live network & Playwright checks.",
)
class LivePost336SmokeTests(unittest.TestCase):
    def test_live_http_200_and_seo(self):
        for p in CANONICAL_7:
            with urllib.request.urlopen(LIVE_BASE + p, timeout=20) as resp:
                self.assertEqual(resp.status, 200, p)
        with urllib.request.urlopen(LIVE_BASE + "/sitemap.xml", timeout=20) as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode("utf-8", errors="replace")
            self.assertGreaterEqual(len(re.findall(r"<loc>", body)), 150)
        with urllib.request.urlopen(LIVE_BASE + "/robots.txt", timeout=20) as resp:
            self.assertEqual(resp.status, 200)

    def test_live_playwright_key_checks(self):
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                # /ko/@390
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True)
                page = ctx.new_page()
                fp_errs, pe = [], []
                def _on_console(m):
                    if m.type == "error":
                        loc_url = (m.location or {}).get("url", "")
                        entry = f"{m.text} ({loc_url})" if loc_url else m.text
                        if not _is_sandbox_noise(entry):
                            fp_errs.append(entry)

                page.on("console", _on_console)
                page.on("pageerror", lambda e: pe.append(str(e)))
                page.goto(LIVE_BASE + "/ko/", wait_until="networkidle", timeout=30000)
                card_top = page.evaluate("() => Math.round(document.querySelector('.nh-card').getBoundingClientRect().top + window.scrollY)")
                self.assertLess(card_top, 500)
                self.assertEqual(fp_errs, [])
                self.assertEqual(pe, [])
                ctx.close()

                # /lol/@390
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True)
                page = ctx.new_page()
                page.goto(LIVE_BASE + "/lol/", wait_until="networkidle", timeout=30000)
                q_top = page.evaluate("() => Math.round(document.querySelector('#champ-q').getBoundingClientRect().top + window.scrollY)")
                self.assertLess(q_top, 720)
                ctx.close()

                # /arc-raiders/@390
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True)
                page = ctx.new_page()
                page.goto(LIVE_BASE + "/arc-raiders/", wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(400)
                arc_h = page.evaluate("() => document.documentElement.scrollHeight")
                arc_open = page.evaluate("() => document.querySelector('.arc-gear-fold').open")
                self.assertLess(arc_h, 6500)
                self.assertFalse(arc_open)
                ctx.close()

                # /silver-palace/@390 copy & redeem
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=True)
                page = ctx.new_page()
                page.add_init_script(
                    "window.__copied=[];Object.defineProperty(navigator,'clipboard',{value:{writeText:(t)=>{window.__copied.push(t);return Promise.resolve();}},configurable:true});"
                )
                page.goto(LIVE_BASE + "/silver-palace/", wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(400)
                no_href = page.evaluate("() => document.querySelectorAll('a:not([href])').length")
                self.assertEqual(no_href, 0)
                page.evaluate("() => { selectMission('constabulary-safe'); document.querySelector('button[aria-label=\"커뮤니티 3줄 답변 복사\"]').click(); }")
                page.wait_for_timeout(200)
                copied = page.evaluate("() => window.__copied")
                self.assertTrue(copied and copied[0].startswith("[실버 팰리스]"))
                ctx.close()
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
