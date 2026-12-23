import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
EXPECTED = {"tft-item-combiner", "genshin-elemental-reactions", "pokemon-type-calculator"}
# 092-B: 공통 빌더가 lede 한 문단+버튼만 렌더해 초기 HTML로 답을 얻을 수 없으므로
# 실질 콘텐츠 인터페이스(docs/091-tools.md 3장)가 생기기 전에는 draft 유지가 정답이다.
EXAMPLES = {
    "tft-item-combiner": "구인수의 격노검",
    "genshin-elemental-reactions": "1.5배",
    "pokemon-type-calculator": "드래곤 공격에 0배",
}
class Test091b(unittest.TestCase):
    def load(self):
        return json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
    def test_three_tools_stay_draft_until_content_interface(self):
        tools = {t["id"]: t for t in self.load()["tools"]}
        self.assertEqual(set(tools), EXPECTED)
        for tid, t in tools.items():
            self.assertEqual(t["status"], "draft", tid)
            self.assertTrue(t["title"]["ko"] and t["description"]["ko"])
            self.assertLessEqual(len(t["description"]["ko"]), 160)
            self.assertIn(EXAMPLES[tid], t["lede"]["ko"])
            hub = (ROOT / f"site/extra/{t['hub']}/index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="{t["anchor"][1:]}"', hub)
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
        for needle in ("draft", "/genshin/redeem-codes/", "/starrail/redeem-codes/", "미검증"):
            self.assertIn(needle, doc)
if __name__ == "__main__":
    unittest.main()
