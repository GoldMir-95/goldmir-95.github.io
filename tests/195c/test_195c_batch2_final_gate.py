"""[195-C] Batch-2 final combined gate & core-4 baseline contract tests.

Run:
    python3 -m unittest discover -s tests/195c -v
    pytest tests/195c/ -v
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/195c-batch2-final-evidence.json"
REPORT_PATH = ROOT / "docs/195c-batch2-final-readiness.md"
TEST_190C_PATH = ROOT / "tests/190c/test_190c_vercel_live_audit.py"


class Batch2FinalGate195CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_190c_pii_202_contract_fixed(self):
        src = TEST_190C_PATH.read_text(encoding="utf-8")
        self.assertIn("(200, 202, 400, 422)", src)
        self.assertIn('parsed.get("pii_blocked")', src)
        self.assertEqual(self.data["pr339_190c_fix"]["pii_202_accepted"], True)
        self.assertEqual(self.data["pr339_190c_fix"]["live_test_result"], "3 passed, 0 failed")

    def test_batch2a_zero_conflict_and_all_gates_pass(self):
        b = self.data["batch2_combined"]
        self.assertEqual(b["prs"], [347, 345, 346])
        self.assertEqual(b["overlaps"], {"347_345": 0, "347_346": 0, "345_346": 0})
        self.assertEqual(b["git_conflicts"], 0)
        self.assertEqual(b["verdict"], "READY_BATCH2A")

        g = b["gates"]
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["pytest_8_suites"]["failed"], 0)
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["passed"], 120)
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["failed"], 0)
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")

        pw = b["playwright_e2e"]
        self.assertTrue(pw["all_9_pass"])
        self.assertEqual(len(pw["cls_lcp_9"]), 9)
        for r in pw["cls_lcp_9"]:
            self.assertTrue(r["pass"])
            self.assertLess(r["max_cls"], 0.1)
            self.assertLess(r["max_lcp_ms"], 2500)
            self.assertLessEqual(r["max_ovf_px"], 0)
            self.assertEqual(r["first_party_console_errors"], 0)
            self.assertEqual(r["pageerror"], 0)
        self.assertTrue(pw["empty_rooms_191b_all_ok"])
        self.assertTrue(pw["silver_basis_191b"]["ok"])
        self.assertTrue(pw["my_sync_e2e_191b_all_ok"])

    def test_core_4_baseline_recorded_honestly(self):
        c = self.data["core_4_checks"]
        self.assertEqual(c["check1_vercel_unified_search"]["sources_missing"], 8)
        self.assertEqual(c["check2_one_hand_390"]["inputs_under_16px_total"], 0)
        self.assertEqual(c["check2_one_hand_390"]["pages_with_btn_under_44"], {"/ko/": 5})
        self.assertFalse(c["check3_coupon_retention"]["codes_used_persisted"])
        self.assertTrue(c["check3_coupon_retention"]["my_sync_e2e_3vp_ok"])
        self.assertTrue(c["check4_5hub_ctr_meta"]["any_expired_SILVERPALACE1214"])
        self.assertEqual(sorted(c["check4_5hub_ctr_meta"]["truncated_descriptions"]), ["lol", "silver-palace"])

    def test_report_contains_merge_order_and_cleanup_list(self):
        for token in (
            "acdd9b5",
            "ce6db03",
            "PR #347",
            "PR #345",
            "PR #346",
            "SILVERPALACE1214",
            "pglast",
            "nexa:codes:used",
            "32px",
            "git merge --no-ff",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
