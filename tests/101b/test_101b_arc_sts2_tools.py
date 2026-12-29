"""101-B: ARC 무기 티어·로드아웃 비교 · STS2 카드·캐릭터 도감 회귀 테스트.

    python3 -m unittest discover -s tests/101b -v
    node tests/101b/tool-pages.test.js
"""
import copy
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402
import tool_content as tc  # noqa: E402

ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"]
DOC_100A = (ROOT / "docs" / "100a-next-seo-data.md").read_text(encoding="utf-8")


def hub_data(hub, block):
    html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    return html, tc.extract_json_block(html, block, hub)


def doc_blocks(tool_id):
    return tc.extract_doc_blocks(
        DOC_100A, tool_id, tool_id, prefix="100A",
        doc_name="docs/100a-next-seo-data.md")


def faq_jsonld_pairs(page_html):
    nodes = []
    for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                          page_html, re.S):
        parsed = json.loads(blk)
        for node in parsed.get("@graph", []):
            if node.get("@type") == "FAQPage":
                nodes.append(node)
    return nodes


class ToolPageCase:
    renderer = ""
    hub_slug = ""
    block = ""
    render = None

    @classmethod
    def setUpClass(cls):
        cls.hub_html, cls.hub = hub_data(cls.hub_slug, cls.block)
        cls.doc_data, cls.faq = doc_blocks(cls.renderer)
        cls.out = cls.render(cls.hub, cls.doc_data, cls.faq,
                             hub_href=f"/{cls.hub_slug}/", label=cls.renderer)
        cls.site = builder.Site(ORIGIN)
        cls.tool = next(t for t in cls.site.tool_pages_published()
                        if t["id"] == cls.renderer)
        cls.page_html = cls.site.render_tool_page(cls.tool)

    def test_faq_jsonld_exact_parity(self):
        # 208-A: 화면 FAQ·JSON-LD 는 config.json site_name 으로 brandify 된다(docs 원문 NEXA → TIERQ).
        expected_faq = tc.brandify(self.faq, self.site.site_name)
        self.assertEqual(self.page_html.count("<details data-tc-faq>"), len(expected_faq))
        self.assertEqual(len(re.findall(r"<h1[ >]", self.page_html)), 1)
        nodes = faq_jsonld_pairs(self.page_html)
        self.assertEqual(len(nodes), 1)
        entities = nodes[0]["mainEntity"]
        self.assertEqual([e["name"] for e in entities], [f["q"] for f in expected_faq])
        self.assertEqual([e["acceptedAnswer"]["text"] for e in entities],
                         [f["a"] for f in expected_faq])
        for item in expected_faq:
            self.assertIn(item["q"], self.page_html)

    def test_meta_no_python_dict_and_badges(self):
        metas = re.findall(r'<p class="tc-meta">(.*?)</p>', self.out, re.S)
        self.assertTrue(metas)
        for meta in metas:
            self.assertNotIn("{'", meta)
            self.assertIsNone(re.search(r"\{\s*'[^']+'\s*:", meta), meta)
        self.assertIn('data-official="true"', self.out)
        self.assertIn('data-official="false"', self.out)
        self.assertIn(">공식<", self.out)
        self.assertIn(">참고<", self.out)
        self.assertIn("2026-12-24", self.out)


class TestArcWeaponLoadout(ToolPageCase, unittest.TestCase):
    renderer = tc.ARC_RENDERER
    hub_slug = "arc-raiders"
    block = "arc-data"
    render = staticmethod(tc.render_arc)

    def test_counts_and_default_examples(self):
        self.assertEqual(len(self.hub["weapons"]), 26)
        self.assertEqual(len(re.findall(r'data-tc-weapon-row="', self.out)), 26)
        self.assertEqual(len(re.findall(r'data-tc-example-row="', self.out)),
                         len(self.doc_data["compare_examples"]))
        self.assertEqual(len(re.findall(r'data-tc-plan-row="', self.out)),
                         len(self.doc_data["planner_examples"]))
        self.assertIn("Torrente 이론 DPS 106.7", self.out)
        self.assertIn("Bobcat 100.0", self.out)
        self.assertIn("Renegade 280.0", self.out)
        self.assertIn("Anvil 240.0", self.out)
        self.assertIn("탄약 120발 무게 6.0", self.out)
        self.assertIn('id="arc-weapon-data"', self.out)
        self.assertIn('data-tc-arc-q', self.out)

    def test_all_doc_examples_match_computation(self):
        v = tc.validate_arc(self.hub, self.doc_data, self.faq, label="arc")
        for ex in self.doc_data["compare_examples"]:
            res = tc.arc_compare(ex["weapons"], ex["metric"], v["weapon_map"])
            self.assertEqual(res["state"], ex["state"], ex)
            self.assertEqual(res["winner"], ex["winner"], ex)
            if ex["diff"] is not None:
                self.assertAlmostEqual(res["diff"], ex["diff"], places=5)
        for ex in self.doc_data["planner_examples"]:
            res = tc.arc_loadout(v["planner"], v["weapon_map"], ex["aug"],
                                 ex["shield"], ex["w1"], ex["w2"], ex["ammo"])
            self.assertAlmostEqual(res["weight"], ex["weight"], places=5)
            self.assertEqual(res["stacks"], ex["stacks"], ex)
            self.assertEqual(res["compatible"], ex["compatible"], ex)
            self.assertEqual(res["warn"], ex["warn"], ex)
            self.assertEqual(res["secondary_ammo_differs"],
                             ex["secondary_ammo_differs"], ex)

    def test_filter_and_compare_states(self):
        weapons = self.hub["weapons"]
        s_pvp = tc.arc_filter_weapons(weapons, pvp="S", sort="dps")
        self.assertTrue(s_pvp and all(w["pvp"] == "S" for w in s_pvp))
        hit = tc.arc_filter_weapons(weapons, q="anvil")
        self.assertEqual([w["n"] for w in hit], ["Anvil"])
        v = tc.validate_arc(self.hub, self.doc_data, self.faq, label="arc")
        self.assertEqual(tc.arc_compare(["Venator", "Hairpin"], "dps",
                                        v["weapon_map"])["state"], "conditional")
        self.assertEqual(tc.arc_compare(["Tempest"], "dps",
                                        v["weapon_map"])["state"], "lt2")
        self.assertEqual(tc.arc_compare(["Dolabra", "Anvil"], "range",
                                        v["weapon_map"])["state"], "missing")

    def test_invalid_doc_fails(self):
        bad = copy.deepcopy(self.doc_data)
        bad["weapon_table"][0]["dps"] = 999.9
        with self.assertRaises(tc.ToolContentError):
            tc.render_arc(self.hub, bad, self.faq,
                          hub_href="/arc-raiders/", label="arc")


class TestSts2CardCharacter(ToolPageCase, unittest.TestCase):
    renderer = tc.STS2_RENDERER
    hub_slug = "sts2"
    block = "st-data"
    render = staticmethod(tc.render_sts2)

    def test_counts_and_default_summary(self):
        self.assertEqual(len(self.hub["chars"]), 5)
        self.assertTrue(self.hub["fool"].get("beta"))
        self.assertEqual(len(re.findall(r'data-tc-char-row="', self.out)), 6)
        self.assertEqual(len(re.findall(r'data-tc-card-row="', self.out)), 71)
        self.assertEqual(len(re.findall(r'data-tc-arche-row="', self.out)), 22)
        self.assertIn("아이언클래드", self.out)
        self.assertIn("Demon Form", self.out)
        self.assertIn("더 풀", self.out)
        self.assertIn("베타", self.out)
        self.assertIn("v0.111.1", self.out)
        self.assertIn("v0.115.0", self.out)
        self.assertIn('id="sts2-card-data"', self.out)
        self.assertIn('data-tc-sts2-q', self.out)

    def test_filter_and_deck_summary(self):
        v = tc.validate_sts2(self.hub, self.doc_data, self.faq, label="sts2")
        s_cards = tc.sts2_filter_cards(v["cards"], tier="S")
        self.assertEqual(len(s_cards), 20)
        fool_cards = tc.sts2_filter_cards(v["cards"], char="fool")
        self.assertEqual(len(fool_cards), 6)
        self.assertTrue(all(c["t"] == "-" for c in fool_cards))
        hit = tc.sts2_filter_cards(v["cards"], q="demon form")
        self.assertEqual([c["n"] for c in hit], ["Demon Form"])
        summary = tc.sts2_deck_summary(v["all_chars"][0])
        self.assertEqual(summary["s_cards"],
                         ["Demon Form", "Corruption", "Barricade", "Dominate"])
        self.assertEqual(summary["tier_counts"], {"S": 4, "A": 5, "B": 4, "-": 0})

    def test_invalid_doc_fails(self):
        bad = copy.deepcopy(self.doc_data)
        bad["characters"][0]["hp"] = 999
        with self.assertRaises(tc.ToolContentError):
            tc.render_sts2(self.hub, bad, self.faq, hub_href="/sts2/", label="sts2")


class TestPrivacyMobileAndDiscovery(unittest.TestCase):
    def test_no_analytics_calls_in_tool_js(self):
        js = (ROOT / "site" / "static" / "js" / "tool-pages.js").read_text(encoding="utf-8")
        self.assertNotIn("gtag", js)
        self.assertNotIn("dataLayer", js)

    def test_mobile_390_search_full_width_css(self):
        css = (ROOT / "site" / "static" / "css" / "tool-pages.css").read_text(encoding="utf-8")
        self.assertIn(".tc-bar .tc-grow { flex: 1 1 100%; width: 100%; }", css)
        self.assertIn('.tc-bar .tc-grow input[type="search"] { width: 100%; }', css)

    def test_dist_sitemap_and_search_once_each(self):
        dist = ROOT / "dist"
        if not (dist / "arc-raiders" / "weapon-loadout-tier" / "index.html").exists():
            self.skipTest("dist/ not built with 101-B yet")
        sitemap = (dist / "sitemap.xml").read_text(encoding="utf-8")
        for url in ("/arc-raiders/weapon-loadout-tier/", "/sts2/card-character-tier/"):
            self.assertEqual(sitemap.count(f"<loc>{ORIGIN}{url}</loc>"), 1,
                             f"sitemap <loc> for {url}")
            page = (dist / url.strip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'<link rel="canonical" href="{ORIGIN}{url}">', page)
        ko_home = (dist / "ko" / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<meta name="search-index" content="([^"]+)">', ko_home)
        self.assertIsNotNone(m, "meta search-index missing")
        raw = (dist / m.group(1).lstrip("/")).read_text(encoding="utf-8")
        self.assertEqual(raw.count("/arc-raiders/weapon-loadout-tier/"), 1)
        self.assertEqual(raw.count("/sts2/card-character-tier/"), 1)
        arc_hub = (dist / "arc-raiders" / "index.html").read_text(encoding="utf-8")
        sts_hub = (dist / "sts2" / "index.html").read_text(encoding="utf-8")
        self.assertIn("/arc-raiders/weapon-loadout-tier/", arc_hub)
        self.assertIn("/sts2/card-character-tier/", sts_hub)


if __name__ == "__main__":
    unittest.main()
