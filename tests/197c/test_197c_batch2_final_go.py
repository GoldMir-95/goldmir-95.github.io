"""[197-C] Batch-2 final 4-PR + 5-PR (#347 + #345 + #346 + #349 + #351) gate tests.

Run:
    python3 -m unittest discover -s tests/197c -v
    pytest tests/197c/ -v
"""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
EVIDENCE_PATH = ROOT / "reports/197c-batch2-final-evidence.json"
REPORT_PATH = ROOT / "docs/197c-batch2-final-go.md"


class Batch2FinalGo197CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
        cls.report = REPORT_PATH.read_text(encoding="utf-8")

    def test_direction_score_and_merge_matrix(self):
        d = self.data
        self.assertEqual(d["schema_version"], "197c-batch2-final-1.0")
        self.assertTrue(d["base_source_sha"].startswith("870a7da"))
        self.assertEqual([p["number"] for p in d["prs_4"]], [347, 345, 346, 349])
        self.assertEqual([p["number"] for p in d["prs_5"]], [347, 345, 346, 349, 351])
        self.assertEqual(len(d["overlaps_10_pairs"]), 10)
        self.assertTrue(all(v == 0 for v in d["overlaps_10_pairs"].values()))
        self.assertEqual(d["git_conflicts_4pr"], 0)
        self.assertEqual(d["git_conflicts_5pr"], 0)
        self.assertEqual(d["verdict_4pr"], "READY_BATCH2_4PR")
        self.assertEqual(d["verdict"], "READY_BATCH2_5PR")

        ds = d["direction_score"]
        for key in ("overall_workflow", "round_197c"):
            self.assertIn(key, ds)
            self.assertEqual(ds[key]["max"], 100)
            self.assertEqual(sum(ds[key]["breakdown"].values()), ds[key]["total"])
        self.assertTrue(ds["overall_workflow"]["below_80_warning"])
        self.assertLess(ds["overall_workflow"]["total"], 80)

    def test_5pr_gates_and_unified_search_bundle(self):
        g = self.data["gates_5pr"]
        self.assertEqual(g["check_build_py"]["errors"], 0)
        self.assertEqual(g["check_build_py"]["warnings"], 0)
        self.assertEqual(g["verify_images_py"]["errors"], 0)
        self.assertEqual(g["verify_images_py"]["warnings"], 0)
        self.assertEqual(g["standalone_194b_genre_touch_codes_used"], "PASS")
        self.assertEqual(g["standalone_195b_hub_meta"], "PASS")
        self.assertEqual(g["pytest_196a"]["passed"], 9)
        self.assertEqual(g["pytest_12_suites"]["runtime_code_failures"], 0)
        self.assertEqual(g["pytest_121a"]["actual_new"]["sum"], 740)
        self.assertEqual(g["standalone_191b_upcoming_empty_rooms"]["passed"], 120)
        self.assertEqual(g["unittest_188b"]["passed"], 6)
        self.assertEqual(g["unittest_189b"]["passed"], 9)
        self.assertEqual(g["audit_seo_schema_rich"]["status"], "pass")

        s = g["sync_search_data"]
        self.assertTrue(s["manifest_ok"])
        self.assertEqual(s["files_count"], 7)
        self.assertEqual(s["missions_rows"], 52)
        self.assertEqual(s["aliases_total"], 740)
        self.assertEqual(s["aliases_added"], 120)
        self.assertEqual(s["sources_ok_expected"], 7)
        self.assertEqual(s["expected_x_search_items"], 273)
        self.assertTrue(s["vulture_token_condor_boss"])

    def test_core_4_checks_and_playwright_both_stages(self):
        c = self.data["core_4_checks"]
        self.assertEqual(c["check1_unified_search_pr349_351"]["live_prod_baseline_870a7da"]["x_search_items"], 0)
        self.assertEqual(c["check2_one_hand_390"]["inputs_under_16px_total"], 0)
        self.assertEqual(c["check2_one_hand_390"]["buttons_under_44px_total"], 0)
        self.assertEqual(c["check2_one_hand_390"]["status"], "PASS_8_OF_8")
        self.assertTrue(c["check3_coupon_retention"]["codes_used_persisted_across_reload"])
        self.assertFalse(c["check4_meta_and_9vp"]["silver_meta_has_SILVERPALACE1214"])
        self.assertLessEqual(c["check4_meta_and_9vp"]["silver_desc_len"], 120)
        self.assertLessEqual(c["check4_meta_and_9vp"]["lol_desc_len"], 120)
        self.assertEqual(c["check4_meta_and_9vp"]["silver_head_jsonld_SILVERPALACE1214_count"], 1)

        for key in ("playwright_e2e_4pr", "playwright_e2e_5pr"):
            pw = self.data[key]
            self.assertTrue(pw["all_9_pass"])
            self.assertEqual(len(pw["cls_lcp_9"]), 9)
            for r in pw["cls_lcp_9"]:
                self.assertTrue(r["pass"])
                self.assertLess(r["max_cls"], 0.1)
                self.assertLess(r["max_lcp_ms"], 2500)
                self.assertLessEqual(r["max_ovf_px"], 0)
                self.assertEqual(r["first_party_console_errors"], 0)
                self.assertEqual(r["pageerror"], 0)

    def test_report_contains_required_tokens(self):
        for token in (
            "방향성 점수",
            "74 / 100",
            "86 / 100",
            "75b77c8",
            "48df1d7",
            "7e6c237",
            "c06c676",
            "f1d8e35",
            "SILVERPALACE1214",
            "FAQPage",
            "data-home-codes-badge",
            "git merge --no-ff",
        ):
            self.assertIn(token, self.report, token)


if __name__ == "__main__":
    unittest.main()
