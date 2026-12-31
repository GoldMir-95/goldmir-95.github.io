"""097-B: PR #160 선별 통합 + 레진·개척력 독립 도구 2종 테스트.

    python3 -m unittest discover -s tests/097b -v
    node tests/097b/tool-pages.test.js
"""
import copy
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_content as tc  # noqa: E402

DOC = (ROOT / "docs" / "096a-next-seo-data.md").read_text(encoding="utf-8")


def load(tool_id):
    return tc.extract_doc_blocks(DOC, tool_id, tool_id)


class TestCouponIntegration(unittest.TestCase):
    def test_10m1ntrnr_reported(self):
        shared = (ROOT / "site/static/js/nexa-shared-data.js").read_text(encoding="utf-8")
        lines = [l for l in shared.splitlines() if '"code": "10M1NTRNR"' in l]
        self.assertEqual(len(lines), 1)
        line = lines[0]
        self.assertIn("serebii.net", line)
        # 254-A 이중 상태: 2027-01-01 00:00 KST 만료 전 ACTIVE(reported) / 205-A 전환 후 EXPIRED(dead).
        active = shared.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
        if '"code": "10M1NTRNR"' in active:
            self.assertIn('"s": "reported"', line)
        else:
            self.assertIn('"s": "dead"', line)
            self.assertIn("2027-01-01 00:00 KST 만료 처리", line)
        codes = (ROOT / "site/extra/codes/index.html").read_text(encoding="utf-8")
        self.assertNotIn("포켓몬 챔피언스 10M1NTRNR(12월 31일까지)입니다", codes)
        self.assertIn("10M1NTRNR(12월 31일까지 표기)는 공식 홈페이지·공지 원문을 확인하지 못해", codes)


class TestStaminaCalc(unittest.TestCase):
    def test_examples_and_edges(self):
        cases = [
            # (now, cap, per, need, minutes)
            (0, 200, 8, 200, 1600), (150, 200, 8, 50, 400), (200, 200, 8, 0, 0),
            (0, 300, 6, 300, 1800), (180, 300, 6, 120, 720), (300, 300, 6, 0, 0),
            (-5, 200, 8, 200, 1600),          # 음수 → 0
            (999, 200, 8, 0, 0),              # 초과 → 상한
            (0, 160, 8, 160, 1280),           # 레거시 상한
            ("abc", 300, 6, 300, 1800),       # 비수치 → 0
            (None, 300, 6, 300, 1800),
            (199, 200, 8, 1, 8), (299, 300, 6, 1, 6),
        ]
        for now, cap, per, need, minutes in cases:
            c = tc.stamina_calc(now, cap, per)
            self.assertEqual((c["need"], c["minutes"]), (need, minutes), (now, cap))
            self.assertEqual(c["full"], need == 0)


class TestRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resin_data, cls.resin_faq = load("genshin-resin-calculator")
        cls.sr_data, cls.sr_faq = load("starrail-trailblaze-power-calculator")
        cls.resin = tc.render_resin(cls.resin_data, cls.resin_faq,
                                    hub_href="/genshin/", label="resin")
        cls.sr = tc.render_trailblaze(cls.sr_data, cls.sr_faq,
                                      hub_href="/starrail/", label="sr")

    def test_resin_content(self):
        out = self.resin
        self.assertIn('data-tool-content="genshin-resin-calculator"', out)
        self.assertIn("보유 150 → 50 남음, 6시간 40분 뒤 가득", out)
        self.assertIn("gi_resin", out)
        self.assertIn("2026-12-23", out)
        self.assertEqual(out.count("<details data-tc-faq>"), len(self.resin_faq))
        self.assertGreaterEqual(len(self.resin_faq), 5)
        for item in self.resin_faq:
            self.assertIn(item["q"], out)
            self.assertIn(item["a"], out)

    def test_trailblaze_content(self):
        out = self.sr
        self.assertIn('data-tool-content="starrail-trailblaze-power-calculator"', out)
        self.assertIn("보유 180 → 120 남음, 12시간 0분 뒤 가득", out)
        self.assertIn("sr_plate", out)
        self.assertIn("2,400", out)
        self.assertEqual(out.count("<details data-tc-faq>"), len(self.sr_faq))
        self.assertGreaterEqual(len(self.sr_faq), 5)

    def test_details_compression(self):
        for out in (self.resin, self.sr):
            self.assertGreaterEqual(out.count("<details"), 5)

    def test_broken_source_dies(self):
        broken = copy.deepcopy(self.resin_data)
        broken["facts"]["cap"]["value"] = 201
        with self.assertRaises(tc.ToolContentError):
            tc.render_resin(broken, self.resin_faq, hub_href="/genshin/", label="x")
        broken2 = copy.deepcopy(self.sr_data)
        broken2["rules"]["examples"][0]["minutes"] = 1
        with self.assertRaises(tc.ToolContentError):
            tc.render_trailblaze(broken2, self.sr_faq, hub_href="/starrail/", label="x")
        with self.assertRaises(tc.ToolContentError):
            tc.render_resin(self.resin_data, self.resin_faq[:3],
                            hub_href="/genshin/", label="x")
        with self.assertRaises(tc.ToolContentError):
            tc.extract_doc_blocks("# 빈 문서", "genshin-resin-calculator", "x")


class TestDeclarations(unittest.TestCase):
    def test_published_two(self):
        payload = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
        by_id = {t["id"]: t for t in payload["tools"]}
        for tid, hub, slug in (("genshin-resin-calculator", "genshin", "resin-calculator"),
                               ("starrail-trailblaze-power-calculator", "starrail",
                                "trailblaze-power-calculator")):
            t = by_id[tid]
            self.assertEqual((t["status"], t["hub"], t["slug"], t["anchor"]),
                             ("published", hub, slug, "#tab-guide"))
            self.assertEqual(t["content"]["renderer"], tid)
        titles = [t["title"]["ko"] for t in payload["tools"]]
        self.assertEqual(len(titles), len(set(titles)))


if __name__ == "__main__":
    unittest.main()
