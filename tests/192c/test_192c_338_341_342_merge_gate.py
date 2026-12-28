"""[192-C Phase C1] 3-PR (#338 + #341 + #342) combined merge gate contract tests.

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


class ThreePrMergeGate192CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_three_pr_gate_recorded_and_conditional_ready(self):
        t = self.data["three_pr_gate"]
        self.assertEqual(t["prs"], [338, 341, 342])
        self.assertEqual(t["git_conflicts"], 0)
        self.assertEqual(t["verdict"], "CONDITIONAL_READY")
        types = {b["type"] for b in t["blocking_items"]}
        self.assertIn("semantic_test_collision", types)
        self.assertIn("ownership_waiver_needed", types)

    def test_three_pr_static_and_unit_gates(self):
        g = self.data["three_pr_gate"]["gates"]
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["passed"], 120)
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["failed"], 0)
        self.assertEqual(g["pytest_189a_190a_190b_191b_filtered"]["passed"], 40)
        self.assertEqual(g["pytest_189a_190a_190b_191b_filtered"]["failed"], 1)
        self.assertEqual(g["unittest_188b"]["passed"], 6)
        self.assertEqual(g["unittest_189b"]["passed"], 9)
        self.assertEqual(g["standalone_189b_arc_mobile_height"]["failures"], 0)
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")

    def test_three_pr_playwright_and_191b_e2e(self):
        pw = self.data["three_pr_gate"]["playwright_3pr"]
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
        self.assertEqual(pw["extra_190b"]["lol_390"]["champQTopY"], 489)
        self.assertEqual(pw["extra_190b"]["ko_390"]["cardTopY"], 420)

    def test_report_documents_three_pr_and_collision(self):
        for token in (
            "538323a",
            "CONDITIONAL READY",
            "test_191b_silver_basis_date.py:50",
            "120 passed, 0 failed",
            "MY NEXA `/my/` 동기화 E2E",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
