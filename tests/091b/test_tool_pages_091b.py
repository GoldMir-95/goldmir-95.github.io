import json, pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
class Test091b(unittest.TestCase):
    def test_three_published_tools(self):
        doc = json.loads((ROOT/"data/tool-pages.json").read_text(encoding="utf-8"))
        tools = {t["id"]: t for t in doc["tools"]}
        self.assertEqual(set(tools), {"tft-item-combiner","genshin-elemental-reactions","pokemon-type-calculator"})
        for t in tools.values():
            self.assertEqual(t["status"], "published")
            self.assertTrue(t["title"]["ko"] and t["description"]["ko"])
            self.assertLessEqual(len(t["description"]["ko"]), 160)
            hub = (ROOT/f"site/extra/{t['hub']}/index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="{t["anchor"][1:]}"', hub)
    def test_unique_urls_and_meta(self):
        doc = json.loads((ROOT/"data/tool-pages.json").read_text(encoding="utf-8"))
        urls = [f"/{t['hub']}/{t['slug']}/" for t in doc["tools"]]
        self.assertEqual(len(urls), len(set(urls)))
        titles = [t["title"]["ko"] for t in doc["tools"]]
        self.assertEqual(len(titles), len(set(titles)))
if __name__ == "__main__":
    unittest.main()
