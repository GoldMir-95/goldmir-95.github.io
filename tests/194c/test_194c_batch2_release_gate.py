"""[194-C] Batch-2 combined release gate & retention/one-hand E2E contract tests.

Run:
    python3 -m unittest discover -s tests/194c -v
    pytest tests/194c/ -v
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/194c-batch2-evidence.json"
REPORT_PATH = ROOT / "docs/194c-batch2-release-readiness.md"


class Batch2ReleaseGate194CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_batch2_metadata_and_patch_spec(self):
        d = self.data
        self.assertEqual(d["schema_version"], "194c-batch2-release-1.0")
        self.assertTrue(d["base_source_sha"].startswith("870a7da"))
        self.assertEqual(d["two_pr_verdict"], "READY")
        self.assertEqual(d["batch2_verdict"], "CONDITIONAL_READY")
        self.assertEqual([p["number"] for p in d["batch2_prs"]], [338, 341, 342])
        self.assertEqual(d["patch_spec_191b"]["file"], "tests/191b/test_191b_silver_basis_date.py")
        self.assertEqual(d["patch_spec_191b"]["line"], 50)

    def test_playwright_9_and_191b_e2e_pass(self):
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

        self.assertTrue(pw["empty_rooms_191b"]["all_ok"])
        self.assertEqual(len(pw["empty_rooms_191b"]["pages"]), 6)
        self.assertTrue(pw["silver_basis_191b"]["ok"])
        self.assertTrue(pw["my_sync_e2e_191b"]["all_ok"])
        for vp in ("360x844", "390x844", "1280x800"):
            self.assertTrue(pw["my_sync_e2e_191b"]["viewports"][vp]["ok"])

    def test_one_hand_audit_and_coupon_retention_captured(self):
        pw = self.data["playwright_e2e"]
        audit = pw["one_hand_audit_390"]
        self.assertEqual(len(audit), 8)
        for path, info in audit.items():
            self.assertLessEqual(info["ovfPx"], 0, path)
            self.assertEqual(len(info["inputsUnder16px"]), 0, path)
        # Documented finding for Muse 194-B
        self.assertEqual(audit["/ko/"]["buttonsUnder44Count"], 5)
        self.assertEqual(pw["coupon_retention_194c"]["pageerror"], 0)
        self.assertFalse(pw["coupon_retention_194c"]["persisted_across_reload"])

    def test_report_documents_findings_for_194b(self):
        for token in (
            "UNCONDITIONAL READY",
            "CONDITIONAL READY",
            "test_191b_silver_basis_date.py:50",
            "nexa:codes:used",
            "5 / 29",
            "32px",
            "194-B",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
