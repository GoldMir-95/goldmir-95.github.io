import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
EXPECTED = {"tft-item-combiner", "genshin-elemental-reactions", "pokemon-type-calculator"}
# 094-B: content 인터페이스(scripts/tool_content.py)가 생겨 3건 모두 published.
# 초기 HTML 표·예시·인페이지 계산은 tests/094b 와 check_build 가 검사한다.
EXAMPLES = {
    "tft-item-combiner": "구인수의 격노검",
    "genshin-elemental-reactions": "1.5배",
    "pokemon-type-calculator": "드래곤 공격에 0배",
}
RENDERERS = {
    "tft-item-combiner": ("tft-item-combiner", "tft-data"),
    "genshin-elemental-reactions": ("genshin-reactions", "genshin-data"),
    "pokemon-type-calculator": ("pokemon-type-chart", "pkm-data"),
}
class Test091b(unittest.TestCase):
    def load(self):
        return json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
    def test_three_tools_published_with_content(self):
        tools = {t["id"]: t for t in self.load()["tools"]}
        # 094-B 이후 도구 페이지가 늘어났다 — 091-B 당시 3종은 그대로 같은 렌더러·예시로 published 유지, 추가 도구는 별도 테스트가 검증한다.
        self.assertTrue(EXPECTED <= set(tools), sorted(set(tools) - EXPECTED))
        for tid in EXPECTED:
            t = tools[tid]
            self.assertEqual(t["status"], "published", tid)
            renderer, block = RENDERERS[tid]
            self.assertEqual(t["content"]["renderer"], renderer, tid)
            self.assertEqual(t["content"]["source"], {"hub": t["hub"], "block": block}, tid)
            self.assertTrue(t["title"]["ko"] and t["description"]["ko"])
            self.assertLessEqual(len(t["description"]["ko"]), 160)
            self.assertIn(EXAMPLES[tid], t["lede"]["ko"])
            hub = (ROOT / f"site/extra/{t['hub']}/index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="{t["anchor"][1:]}"', hub)
            self.assertIn(f'id="{block}"', hub)
    def test_unique_urls_and_meta(self):
        tools = self.load()["tools"]
        urls = [f"/{t['hub']}/{t['slug']}/" for t in tools]
        self.assertEqual(len(urls), len(set(urls)))
        titles = [t["title"]["ko"] for t in tools]
        self.assertEqual(len(titles), len(set(titles)))
        descs = [t["description"]["ko"] for t in tools]
        self.assertEqual(len(descs), len(set(descs)))
    def test_doc_records_judgment_and_code_candidates(self):
        doc = (ROOT / "docs/091-tools.md").read_text(encoding="utf-8")
        for needle in ("published", "/genshin/redeem-codes/", "/starrail/redeem-codes/", "미검증"):
            self.assertIn(needle, doc)
if __name__ == "__main__":
    unittest.main()
