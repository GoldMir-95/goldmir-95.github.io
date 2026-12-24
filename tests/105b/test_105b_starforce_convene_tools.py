"""105-B: 메이플 스타포스·명조 튜닝(천장) 독립 도구 회귀 테스트.

    python3 -m unittest discover -s tests/105b -v
    node tests/105b/tool-pages.test.js
"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402
import tool_content as tc  # noqa: E402

ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"]
DOC = (ROOT / "docs" / "105b-starforce-convene-data.md").read_text(encoding="utf-8")


def blocks(tool_id):
    return tc.extract_doc_blocks(DOC, tool_id, tool_id, prefix="102A",
                                 doc_name="docs/105b-starforce-convene-data.md")


class StarforceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.faq = blocks("maplestory-starforce-calculator")
        cls.v = tc.validate_starforce(cls.data, cls.faq, label="sf")
        cls.out = tc.render_starforce(cls.data, cls.faq, hub_href="/maplestory/", label="sf")
        cls.site = builder.Site(ORIGIN)
        cls.tool = next(t for t in cls.site.tool_pages_published()
                        if t["id"] == "maplestory-starforce-calculator")
        cls.page = cls.site.render_tool_page(cls.tool)

    def test_examples_recalc(self):
        self.assertEqual(len(self.v["examples"]), 9)
        calc = tc.starforce_calc(self.v["table"], self.v["divisors"], 160, 17, 22,
                                 {"starCatch": True})
        self.assertEqual(round(calc["cost"]), 4478413810)
        self.assertEqual(round(calc["destroy"], 2), 2.52)
        self.assertEqual(round(calc["safe_pct"], 1), 13.4)

    def test_official_boundary(self):
        for r in self.v["table_rows"]:
            self.assertIs(r["official"], r["from"] >= 15)
        self.assertIn("공식 문서 확인", self.out)
        self.assertIn("공식 문서 미확인", self.out)
        self.assertEqual(self.out.count('data-tc-sf-rate-row="'), 20)
        self.assertEqual(self.out.count("<details data-tc-faq>"), len(self.faq))

    def test_page(self):
        self.assertEqual(self.tool["url"], "/maplestory/starforce-calculator/")
        self.assertIn('data-tool-content="maplestory-starforce-calculator"', self.page)
        self.assertIn("44억 7,841만", self.page)
        self.assertIn("FAQPage", self.page)


class ConveneTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.faq = blocks("wuwa-convene-calculator")
        cls.v = tc.validate_convene(cls.data, cls.faq, label="cv")
        cls.out = tc.render_convene(cls.data, cls.faq, hub_href="/wuwa/", label="cv")
        cls.site = builder.Site(ORIGIN)
        cls.tool = next(t for t in cls.site.tool_pages_published()
                        if t["id"] == "wuwa-convene-calculator")
        cls.page = cls.site.render_tool_page(cls.tool)

    def test_worst_case(self):
        self.assertEqual(tc.convene_calc(0, False, "featured_resonator")["max_pulls"], 160)
        self.assertEqual(tc.convene_calc(0, True, "featured_resonator")["astrite"], 12800)
        self.assertEqual(tc.convene_calc(30, False, "featured_weapon")["max_pulls"], 50)
        self.assertEqual(tc.convene_calc(999, False, "any_5star")["pity"], 79)

    def test_official_boundary(self):
        facts = self.data["facts"]
        self.assertTrue(facts["five_star_hard_pity"]["official"])
        self.assertFalse(facts["astrite_per_pull_160"]["official"])
        self.assertFalse(facts["soft_pity_start_around_66"]["official"])
        self.assertIn("추정·참고", self.out)
        self.assertEqual(self.out.count("<details data-tc-faq>"), len(self.faq))

    def test_page(self):
        self.assertEqual(self.tool["url"], "/wuwa/convene-calculator/")
        self.assertIn('data-tool-content="wuwa-convene-calculator"', self.page)
        self.assertIn("최대 160뽑", self.page)
        self.assertIn("FAQPage", self.page)


if __name__ == "__main__":
    unittest.main()
