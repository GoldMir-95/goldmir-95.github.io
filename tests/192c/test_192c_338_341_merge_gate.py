"""[192-C] Combined PR #338 + PR #341 merge-readiness gate contract tests.

Run:
    python3 -m unittest discover -s tests/192c -v
    pytest tests/192c/ -v
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/192c-merge-readiness-evidence.json"
REPORT_PATH = ROOT / "docs/192c-merge-readiness.md"


class MergeReadiness192CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_pr338_and_pr341_ready_zero_conflict(self):
        d = self.data
        self.assertEqual(d["schema_version"], "192c-merge-gate-1.0")
        self.assertTrue(d["base_source_sha"].startswith("870a7da"))
        self.assertEqual(d["pr338"]["number"], 338)
        self.assertTrue(d["pr338"]["head_sha"].startswith("36e5de2"))
        self.assertEqual(d["pr341"]["number"], 341)
        self.assertTrue(d["pr341"]["head_sha"].startswith("d299dae"))
        self.assertEqual(d["overlap_count"], 0)
        self.assertEqual(d["conflicts"], 0)
        self.assertTrue(d["ready"])

    def test_all_static_unit_freshness_seo_gates_pass(self):
        g = self.data["gates"]
        self.assertEqual(g["build_py"], "PASS")
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["run_js_tests_py"], "PASS")
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["pytest_189a_190a_190b"]["passed"], 35)
        self.assertEqual(g["pytest_189a_190a_190b"]["failed"], 0)
        self.assertEqual(g["unittest_188b"]["passed"], 6)
        self.assertEqual(g["unittest_189b"]["passed"], 9)
        self.assertEqual(g["standalone_189b_arc_mobile_height"]["failures"], 0)
        self.assertFalse(g["freshness_dry_run"]["refresh_needed"])
        sp = next(h for h in g["freshness_dry_run"]["hubs"] if h["slug"] == "silver-palace")
        self.assertEqual(sp["checked_at"], "2026-12-28")
        self.assertEqual(sp["state"], "fresh")
        self.assertFalse(sp["due"])
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")
        self.assertEqual(g["audit_seo_schema_rich"]["errors"], 0)
        self.assertEqual(g["audit_seo_schema_rich"]["warnings"], 0)

    def test_combined_playwright_9_viewports_and_190b_gains(self):
        pw = self.data["combined_playwright"]
        self.assertTrue(pw["all_9_pass"])
        rows = pw["cls_lcp_9"]
        self.assertEqual(len(rows), 9)
        for r in rows:
            self.assertTrue(r["pass"], f"{r['path']} {r['viewport']}")
            self.assertLess(r["max_cls"], 0.1)
            self.assertLess(r["max_lcp_ms"], 2500)
            self.assertLessEqual(r["max_ovf_px"], 0)
            self.assertEqual(r["first_party_console_errors"], 0)
            self.assertEqual(r["pageerror"], 0)

        p = self.data["progression_390"]
        self.assertLess(p["870a7da_plus_338_341"]["ko_card_top_y"], p["870a7da"]["ko_card_top_y"])
        self.assertLess(p["870a7da_plus_338_341"]["lol_champ_q_top_y"], 550)
        self.assertEqual(p["870a7da_plus_338_341"]["lol_daily_height"], 44)
        self.assertLess(p["870a7da_plus_338_341"]["arc_scroll_height"], 6500)
        self.assertTrue(pw["extra_190b"]["ko_390"]["nx172AfterGames"])
        self.assertTrue(pw["first_screen"]["desktop_1280"]["/lol/@1280"]["cmpBeforePick"])

    def test_pr342_advisory_and_191a_ref_recorded(self):
        adv = self.data["pr342_advisory"]
        self.assertEqual(adv["pr_number"], 342)
        self.assertTrue(adv["head_sha"].startswith("b6ecfe7"))
        self.assertIn("data/game-data/silver-palace/meta.json", adv["overlap_with_pr338"])
        self.assertIn("data/patch-pipeline.json", adv["overlap_with_pr338"])
        self.assertIn("scripts/build.py", adv["files_outside_191b_ownership"])
        self.assertEqual(self.data["pickle_191a_ref"]["sheets_rows_published"], 52)
        self.assertEqual(self.data["pickle_191a_ref"]["sitemap_localhost_3000"], 0)

    def test_report_contains_key_sections(self):
        for token in (
            "870a7da",
            "PR #338",
            "PR #341",
            "READY",
            "489px",
            "420px",
            "PR #342",
            "scripts/build.py",
            "git merge --no-ff",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
