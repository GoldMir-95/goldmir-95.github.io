"""[196-C] 4-PR Batch-2A+ (#347 + #345 + #346 + #349) final merge-ready contract tests.

Run:
    python3 -m unittest discover -s tests/196c -v
    pytest tests/196c/ -v
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/196c-batch2-final-evidence.json"
REPORT_PATH = ROOT / "docs/196c-batch2-final-merge-ready.md"


class Batch2FinalMergeReady196CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_four_prs_zero_overlap_and_zero_conflict(self):
        d = self.data
        self.assertEqual(d["schema_version"], "196c-batch2-final-1.0")
        self.assertTrue(d["base_source_sha"].startswith("870a7da"))
        self.assertEqual([p["number"] for p in d["prs"]], [347, 345, 346, 349])
        self.assertTrue(all(v == 0 for v in d["overlaps"].values()))
        self.assertEqual(d["git_conflicts"], 0)
        self.assertEqual(d["verdict"], "READY_BATCH2A_PLUS")

    def test_sync_search_data_and_all_gates_pass(self):
        s = self.data["sync_search_data"]
        self.assertTrue(s["manifest_exists"])
        self.assertTrue(s["ok"])
        self.assertEqual(s["files_count"], 7)

        g = self.data["gates"]
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["pytest_11_suites"]["code_failures"], 0)
        self.assertEqual(g["pytest_195a"]["passed"], 16)
        self.assertEqual(g["standalone_194b_genre_touch_codes_used"], "PASS")
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["passed"], 120)
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")

    def test_core_4_checks_and_9vp_playwright(self):
        c = self.data["core_4_checks"]
        self.assertEqual(c["check2_one_hand_390"]["inputs_under_16px_total"], 0)
        self.assertEqual(c["check2_one_hand_390"]["buttons_under_44px_total"], 0)
        self.assertEqual(c["check2_one_hand_390"]["status"], "PASS_8_OF_8")
        self.assertTrue(c["check3_coupon_retention"]["codes_used_persisted_across_reload"])
        self.assertFalse(c["check3_coupon_retention"]["home_codes_badge_dom_present"])
        self.assertTrue(c["check4_5hub_ctr_and_9vp"]["playwright_9_pass"])

        pw = self.data["playwright_e2e"]
        self.assertTrue(pw["all_9_pass"])
        self.assertEqual(len(pw["cls_lcp_9"]), 9)
        for r in pw["cls_lcp_9"]:
            self.assertTrue(r["pass"])
            self.assertLess(r["max_cls"], 0.1)
            self.assertLess(r["max_lcp_ms"], 2500)
            self.assertLessEqual(r["max_ovf_px"], 0)
            self.assertEqual(r["first_party_console_errors"], 0)
            self.assertEqual(r["pageerror"], 0)

    def test_report_contains_key_findings_and_commands(self):
        for token in (
            "84a1c72",
            "48df1d7",
            "3efb0f6",
            "sync-search-data.mjs",
            "data-home-codes-badge",
            "SILVERPALACE1214",
            "Could not resolve host",
            "pglast",
            "git merge --no-ff",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
