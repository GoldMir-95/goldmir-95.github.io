"""099-C: 메이플스토리 보스 결정석 계산기 · LoL 증바람 증강 티어/3택 비교 회귀 테스트.

    python3 -m unittest discover -s tests/099c -v
    node tests/099c/tool-pages.test.js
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
DOC_099A = (ROOT / "docs" / "099a-next-seo-data.md").read_text(encoding="utf-8")


def hub_data(hub, block):
    html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    return html, tc.extract_json_block(html, block, hub)


class TestMapleBossCrystal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub_html, cls.maple = hub_data("maplestory", "maple-data")
        cls.doc_data, cls.faq = tc.extract_doc_blocks(
            DOC_099A, tc.MAPLE_BOSS_RENDERER, "maple", prefix="099A",
            doc_name="docs/099a-next-seo-data.md")
        cls.out = tc.render_maple_boss(
            cls.maple, cls.doc_data, cls.faq, hub_href="/maplestory/", label="maple")
        cls.site = builder.Site(ORIGIN)
        cls.tool = next(t for t in cls.site.tool_pages_published()
                        if t["id"] == tc.MAPLE_BOSS_RENDERER)
        cls.page_html = cls.site.render_tool_page(cls.tool)

    def test_counts_and_default_example(self):
        bosses = self.maple["bosses"]
        self.assertEqual(len(bosses), 56)
        self.assertEqual(len(re.findall(r'data-tc-boss-row="', self.out)), 56)
        self.assertEqual(len(re.findall(r'data-tc-example-row="', self.out)),
                         len(self.doc_data["rules"]["examples"]))
        self.assertIn("1억 629만 메소", self.out)
        self.assertIn("자쿰 카오스", self.out)
        self.assertIn('id="maple-boss-data"', self.out)
        self.assertIn("2026-12-24", self.out)
        # 229-A: 패치 버전 하드코딩(1.2.422(4)) 대신 현재 허브 #maple-data.patch.current 를 따라간다
        # (218-B에서 1.2.422(4) → 1.2.422(5) 동기화).
        self.assertIn(self.maple["patch"]["current"], self.out)
        self.assertIn("1.2.422", self.out)
        self.assertNotIn("{'", self.out)
        self.assertIn("공식", self.out)
        self.assertIn("참고", self.out)

    def test_all_doc_examples_match_computation(self):
        bosses = self.maple["bosses"]
        by_key = {(b["n"], b["d"]): i for i, b in enumerate(bosses)}
        for ex in self.doc_data["rules"]["examples"]:
            picked = [by_key[tuple(p)] for p in ex["picked"]]
            res = tc.maple_compute_boss(bosses, picked, int(ex.get("party") or 1))
            total = res["sum_month"] if ex.get("kind") == "monthly" else res["sum_week"]
            self.assertEqual(int(round(total)), int(ex["total"]), ex.get("scenario"))
            self.assertEqual(tc.format_meso(total), ex["label"], ex.get("scenario"))
            if "cut" in ex:
                got_cut = [(x["b"]["n"], x["b"]["d"]) for x in res["cut"]]
                want_cut = [tuple(p) for p in ex["cut"]]
                self.assertEqual(got_cut, want_cut, ex.get("scenario"))

    def test_faq_jsonld_exact_parity(self):
        self.assertEqual(self.page_html.count("<details data-tc-faq>"), len(self.faq))
        self.assertEqual(len(re.findall(r"<h1[ >]", self.page_html)), 1)
        faq_nodes = []
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                              self.page_html, re.S):
            parsed = json.loads(blk)
            for node in parsed.get("@graph", []):
                if node.get("@type") == "FAQPage":
                    faq_nodes.append(node)
        self.assertEqual(len(faq_nodes), 1)
        entities = faq_nodes[0]["mainEntity"]
        self.assertEqual([e["name"] for e in entities], [f["q"] for f in self.faq])
        self.assertEqual([e["acceptedAnswer"]["text"] for e in entities], [f["a"] for f in self.faq])

    def test_invalid_doc_fails(self):
        bad = copy.deepcopy(self.doc_data)
        bad["id"] = "wrong"
        with self.assertRaises(tc.ToolContentError):
            tc.render_maple_boss(self.maple, bad, self.faq, hub_href="/maplestory/", label="maple")


class TestLolAugmentTier(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub_html, cls.lol = hub_data("lol", "lol-data")
        cls.doc_data, cls.faq = tc.extract_doc_blocks(
            DOC_099A, tc.LOL_AUG_RENDERER, "lol", prefix="099A",
            doc_name="docs/099a-next-seo-data.md")
        cls.out = tc.render_lol_aug(
            cls.lol, cls.doc_data, cls.faq, hub_href="/lol/", label="lol")
        cls.site = builder.Site(ORIGIN)
        cls.tool = next(t for t in cls.site.tool_pages_published()
                        if t["id"] == tc.LOL_AUG_RENDERER)
        cls.page_html = cls.site.render_tool_page(cls.tool)

    def test_counts_and_default_tie(self):
        self.assertEqual(len(self.lol["augments"]), 83)
        self.assertEqual(len(self.lol["champs"]), 24)
        self.assertEqual(len(re.findall(r'data-tc-aug-row="', self.out)), 83)
        self.assertEqual(len(re.findall(r'data-tc-example-row="', self.out)),
                         len(self.doc_data["rules"]["compare_examples"]))
        self.assertIn("보석 건틀릿 96점 · 양손잡이 96점 공동 1위", self.out)
        self.assertIn('id="lol-aug-data"', self.out)
        self.assertIn("실경기 승률이 아닙니다", self.out)
        self.assertIn("2026-12-24", self.out)
        self.assertIn("2026-12-26", self.out)  # 140-A: 허브 dataChecked.date 동기화
        self.assertNotIn("{'date':", self.out)

    def test_all_doc_compare_examples_match(self):
        champ_map = {c["name"]: c for c in self.lol["champs"]}
        aug_map = {a["name"]: a for a in self.lol["augments"]}
        for ex in self.doc_data["rules"]["compare_examples"]:
            res = tc.lol_compare_3pick(champ_map.get(ex["champ"]), ex["picks"], aug_map)
            if ex["state"] == "no-basis" and ex["champ"] not in champ_map:
                self.assertEqual(res["state"], "no-champ", ex.get("note"))
            else:
                self.assertEqual(res["state"], ex["state"], ex.get("note"))
            if ex["state"] == "ok":
                self.assertEqual(res["best"], ex["best"], ex.get("note"))
                self.assertEqual(res["ties"], ex["ties"], ex.get("note"))
                self.assertEqual([[r["name"], r["score"]] for r in res["ranked"]],
                                 ex["ranked"], ex.get("note"))

    def test_faq_jsonld_exact_parity(self):
        # 208-A: 화면 FAQ·JSON-LD 는 config.json site_name 으로 brandify 된다(docs 원문 NEXA → TIERQ).
        expected_faq = tc.brandify(self.faq, self.site.site_name)
        self.assertEqual(self.page_html.count("<details data-tc-faq>"), len(expected_faq))
        self.assertEqual(len(re.findall(r"<h1[ >]", self.page_html)), 1)
        faq_nodes = []
        for blk in re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                              self.page_html, re.S):
            parsed = json.loads(blk)
            for node in parsed.get("@graph", []):
                if node.get("@type") == "FAQPage":
                    faq_nodes.append(node)
        self.assertEqual(len(faq_nodes), 1)
        entities = faq_nodes[0]["mainEntity"]
        self.assertEqual([e["name"] for e in entities], [f["q"] for f in expected_faq])
        self.assertEqual([e["acceptedAnswer"]["text"] for e in entities], [f["a"] for f in expected_faq])


class TestPrivacyAndDiscovery(unittest.TestCase):
    def test_no_analytics_calls_in_tool_js(self):
        js = (ROOT / "site" / "static" / "js" / "tool-pages.js").read_text(encoding="utf-8")
        self.assertNotIn("gtag", js)
        self.assertNotIn("dataLayer", js)

    def test_dist_sitemap_and_search_once_each(self):
        dist = ROOT / "dist"
        if not (dist / "maplestory" / "boss-crystal-calculator" / "index.html").exists():
            self.skipTest("dist/ not built with 099-C yet")
        sitemap = (dist / "sitemap.xml").read_text(encoding="utf-8")
        for url in ("/maplestory/boss-crystal-calculator/", "/lol/aram-augment-tier/"):
            self.assertEqual(sitemap.count(f"<loc>{ORIGIN}{url}</loc>"), 1, f"sitemap <loc> for {url}")
            page = (dist / url.strip("/") / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'<link rel="canonical" href="{ORIGIN}{url}">', page)
        ko_home = (dist / "ko" / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<meta name="search-index" content="([^"]+)">', ko_home)
        self.assertIsNotNone(m, "meta search-index missing")
        raw = (dist / m.group(1).lstrip("/")).read_text(encoding="utf-8")
        self.assertEqual(raw.count("/maplestory/boss-crystal-calculator/"), 1)
        self.assertEqual(raw.count("/lol/aram-augment-tier/"), 1)
        maple_hub = (dist / "maplestory" / "index.html").read_text(encoding="utf-8")
        lol_hub = (dist / "lol" / "index.html").read_text(encoding="utf-8")
        self.assertIn("/maplestory/boss-crystal-calculator/", maple_hub)
        self.assertIn("/lol/aram-augment-tier/", lol_hub)


if __name__ == "__main__":
    unittest.main()
