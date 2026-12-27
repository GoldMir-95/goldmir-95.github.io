#!/usr/bin/env python3
"""164-B: 패치 3줄 요약 카드 UI — 내장 데이터가 PR #302 SSOT 추림본인지 검증."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "site/static/js/nexa-164-165b.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/static/css/nexa-164-165b.css").read_text(encoding="utf-8")
DATA = json.loads(re.search(r"var DATA = (\{.*\});\n", JS).group(1))


class PatchDigestUi(unittest.TestCase):
    def test_three_games_three_lines(self):
        self.assertEqual(DATA["patch_meta"]["as_of"], "2026-12-27")
        labels = {"lol": "26.24", "tft": "19.2b", "silver-palace": "1.0"}
        for slug, label in labels.items():
            g = DATA["patch"][slug]
            self.assertEqual(g["patch_label"], label, slug)
            self.assertEqual(len(g["lines"]), 3, slug)
            self.assertTrue(all(line.strip() for line in g["lines"]), slug)
            self.assertTrue(g["source_url"].startswith("https://"), slug)

    def test_tft_competitor_brand_removed(self):
        self.assertNotIn("OP.GG", " ".join(DATA["patch"]["tft"]["lines"]))

    def test_hub_includes_two_lines_each(self):
        for slug in ("lol", "tft", "silver-palace"):
            html = (ROOT / f"site/extra/{slug}/index.html").read_text(encoding="utf-8")
            self.assertEqual(html.count("nexa-164-165b.css"), 1, slug)
            self.assertEqual(html.count("nexa-164-165b.js"), 1, slug)
            self.assertIn(f'data-game="{slug}"', html, slug)

    def test_mobile_css(self):
        self.assertIn("@media (max-width:560px)", CSS)
        self.assertIn("minmax(0,1fr)", CSS)
        self.assertIn("overflow-wrap:anywhere", CSS)
        self.assertIn("min-height:44px", CSS)


if __name__ == "__main__":
    unittest.main()
