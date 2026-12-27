#!/usr/bin/env python3
"""165-B: LoL 카운터 TOP3 + 실버 육성 빌드 요약 UI — PR #303 SSOT 추림본 검증."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/nexa-164-165b.js").read_text(encoding="utf-8")
DATA = json.loads(re.search(r"var DATA = (\{.*\});\n", JS).group(1))


class CountersUi(unittest.TestCase):
    def test_173_champions_top3_each(self):
        self.assertEqual(len(DATA["counters"]), 173)
        names = [c[0] for c in DATA["counters"]]
        self.assertEqual(len(set(names)), 173)
        for name, lane, hard, easy in DATA["counters"]:
            self.assertTrue(lane, name)
            self.assertEqual(len(hard), 3, name)
            self.assertEqual(len(easy), 3, name)
            for opp, vs_wr, games in hard + easy:
                self.assertTrue(opp, name)
                self.assertTrue(0 < vs_wr < 100, (name, opp))
                self.assertGreaterEqual(games, 1000, (name, opp))

    def test_counter_meta_source(self):
        meta = DATA["counter_meta"]
        self.assertEqual(meta["patch"], "16.24")
        self.assertEqual(meta["checked_at"], "2026-12-27")
        self.assertTrue(meta["source_url"].startswith("https://"))


class BuildsUi(unittest.TestCase):
    def test_19_verified_only(self):
        self.assertEqual(len(DATA["builds"]), 19)
        names = [b[0] for b in DATA["builds"]]
        self.assertNotIn("붉은 장미", names)  # unverified 제외
        for name, rarity, relic, stats, skill, weapon, url in DATA["builds"]:
            self.assertIn(rarity, (4, 5), name)
            self.assertTrue(relic and stats and skill and weapon, name)
            self.assertLessEqual(len(stats.split(" > ")), 3, name)
            self.assertTrue(url.startswith("https://www.prydwen.gg/"), name)

    def test_sub_stats_hidden(self):
        self.assertNotIn("sub_stats", json.dumps(DATA["builds"], ensure_ascii=False))
        self.assertNotIn("부옵션", JS)


if __name__ == "__main__":
    unittest.main()
