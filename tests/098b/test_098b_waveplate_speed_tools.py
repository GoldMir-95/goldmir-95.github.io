"""098-B: 명조 웨이브플레이트·포켓몬 스피드 독립 도구 2종 테스트.

    python3 -m unittest discover -s tests/098b -v
    node tests/098b/tool-pages.test.js
"""
import copy
import html as html_lib
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import tool_content as tc  # noqa: E402

DOC = (ROOT / "docs" / "097a-next-seo-data.md").read_text(encoding="utf-8")


def load(tool_id):
    return tc.extract_doc_blocks(DOC, tool_id, tool_id, prefix="097A",
                                 doc_name="docs/097a-next-seo-data.md")


class TestWaveplateCalc(unittest.TestCase):
    def test_representative_and_edges(self):
        cases = [
            # (now, crystal, need, minutes, crystal_need, crystal_minutes)
            (180, 0, 60, 360, 480, 5760),     # 대표: 180 → 6시간
            (0, 0, 240, 1440, 480, 5760),     # 대표: 0 → 24시간
            (240, 0, 0, 0, 480, 5760),
            (240, 480, 0, 0, 0, 0),
            (200, 120, 40, 240, 360, 4320),
            (-5, -1, 240, 1440, 480, 5760),   # 음수 → 0
            (999, 9999, 0, 0, 0, 0),          # 초과 → 상한
            ("abc", None, 240, 1440, 480, 5760),  # 비수치 → 0
            ("", "", 240, 1440, 480, 5760),
            (239, 479, 1, 6, 1, 12),
        ]
        for now, crystal, need, minutes, cneed, cminutes in cases:
            c = tc.waveplate_calc(now, crystal, 240, 6, 12, 480)
            self.assertEqual((c["need"], c["minutes"], c["crystal_need"],
                              c["crystal_minutes"]),
                             (need, minutes, cneed, cminutes), (now, crystal))
            self.assertEqual(c["total_minutes"], minutes + cminutes)


class TestSpeedCalc(unittest.TestCase):
    def test_garchomp_representative(self):
        # 한카리아스 종족값 102 → 무투자 122 · 준속 154 · 최속 169
        self.assertEqual(tc.pokemon_speed(102, 0, 1.0), 122)
        self.assertEqual(tc.pokemon_speed(102, 32, 1.0), 154)
        self.assertEqual(tc.pokemon_speed(102, 32, 1.1), 169)
        self.assertEqual(tc.pokemon_speed(102, 0, 0.9), 109)

    def test_floor_and_edges(self):
        self.assertEqual(tc.pokemon_speed(81, 29, 1.1), 143)
        self.assertEqual(tc.pokemon_speed_rank(143, 1), 214)
        self.assertEqual(tc.pokemon_speed_rank(213, 0), 213)
        self.assertEqual(tc.pokemon_speed_rank(100, -1), 66)
        self.assertEqual(tc.pokemon_speed_rank(100, 99), 400)    # 랭크 초과 → +6
        self.assertEqual(tc.pokemon_speed_rank(100, -99), 25)    # 랭크 미만 → -6
        self.assertEqual(tc.pokemon_speed(102, 99, 1.1), 169)    # SP 초과 → 32
        self.assertEqual(tc.pokemon_speed(102, -5, 1.0), 122)    # SP 음수 → 0
        self.assertEqual(tc.pokemon_speed("abc", "x", "y"), 20)  # 비수치 → 0/0/1.0
        self.assertEqual(tc.pokemon_speed(102, 32, 2.0), 154)    # 없는 보정 → 1.0
        self.assertEqual(tc.pokemon_speed(999, 32, 1.1), 337)    # 종족값 초과 → 255


class TestRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wu_data, cls.wu_faq = load("wuwa-waveplate-calculator")
        cls.pk_data, cls.pk_faq = load("pokemon-speed-calculator")
        hub = (ROOT / "site/extra/pokemon/index.html").read_text(encoding="utf-8")
        cls.pkm = tc.extract_json_block(hub, "pkm-data", "pkm")
        cls.wu = tc.render_waveplate(cls.wu_data, cls.wu_faq,
                                     hub_href="/wuwa/", label="wuwa")
        cls.pk = tc.render_pokemon_speed(cls.pkm, cls.pk_data, cls.pk_faq,
                                         hub_href="/pokemon/", label="pokemon")

    def test_waveplate_content(self):
        out = self.wu
        self.assertIn('data-tool-content="wuwa-waveplate-calculator"', out)
        self.assertIn("보유 180 → 60 남음, 6시간 0분 뒤 가득", out)
        self.assertIn("24시간 0분", out)
        self.assertIn("wu_plate", out)
        self.assertIn("2026-12-23", out)
        self.assertEqual(len(self.wu_faq), 5)
        self.assertEqual(out.count("<details data-tc-faq>"), 5)
        for item in self.wu_faq:
            self.assertIn(html_lib.escape(item["q"]), out)
            self.assertIn(html_lib.escape(item["a"]), out)
        # official 구분: 미확인 수치와 공식 확인 수치가 함께 구분돼 있어야 한다
        self.assertIn("공식 문서 미확인", out)
        self.assertIn("공식 문서 확인", out)
        self.assertEqual(len(re.findall(r'data-tc-crystal-row="', out)), 5)
        self.assertEqual(len(re.findall(r'data-tc-example-row="', out)),
                         len(self.wu_data["rules"]["examples"]))

    def test_speed_content(self):
        out = self.pk
        self.assertIn('data-tool-content="pokemon-speed-calculator"', out)
        self.assertIn("한카리아스 종족값 102 · 32 SP · 상승 성격 = 169", out)
        self.assertIn("무투자 무보정 122", out)
        self.assertIn("준속(32 SP 무보정) 154", out)
        self.assertIn("2026-12-23", out)
        self.assertEqual(len(self.pk_faq), 5)
        self.assertEqual(out.count("<details data-tc-faq>"), 5)
        for item in self.pk_faq:
            self.assertIn(html_lib.escape(item["q"]), out)
            self.assertIn(html_lib.escape(item["a"]), out)
        self.assertIn("공식 문서 미확인", out)
        self.assertEqual(len(re.findall(r'data-tc-speed-row="', out)),
                         len(self.pkm["mons"]))
        self.assertEqual(len(self.pkm["mons"]), 42)
        # 종족값 SSOT: 표의 한카리아스 행이 #pkm-data s[5] 와 같아야 한다
        garchomp = next(m for m in self.pkm["mons"] if m["ko"] == "한카리아스")
        self.assertEqual(garchomp["s"][5], 102)

    def test_no_analytics_in_tool_js(self):
        js = (ROOT / "site/static/js/tool-pages.js").read_text(encoding="utf-8")
        self.assertNotIn("gtag", js)
        self.assertNotIn("dataLayer", js)

    def test_broken_source_dies(self):
        broken = copy.deepcopy(self.wu_data)
        broken["facts"]["cap"]["value"] = 241
        with self.assertRaises(tc.ToolContentError):
            tc.render_waveplate(broken, self.wu_faq, hub_href="/wuwa/", label="x")
        broken = copy.deepcopy(self.wu_data)
        broken["local_storage_keys"] = ["nexa:wuwa:plate:v1"]
        with self.assertRaises(tc.ToolContentError):
            tc.render_waveplate(broken, self.wu_faq, hub_href="/wuwa/", label="x")
        with self.assertRaises(tc.ToolContentError):
            tc.render_waveplate(self.wu_data, self.wu_faq[:4],
                                hub_href="/wuwa/", label="x")
        broken_pkm = copy.deepcopy(self.pkm)
        next(m for m in broken_pkm["mons"] if m["ko"] == "한카리아스")["s"][5] = 103
        with self.assertRaises(tc.ToolContentError):
            tc.render_pokemon_speed(broken_pkm, self.pk_data, self.pk_faq,
                                    hub_href="/pokemon/", label="x")
        broken_doc = copy.deepcopy(self.pk_data)
        broken_doc["facts"]["sp_max_per_stat"]["value"] = 31
        with self.assertRaises(tc.ToolContentError):
            tc.render_pokemon_speed(self.pkm, broken_doc, self.pk_faq,
                                    hub_href="/pokemon/", label="x")
        with self.assertRaises(tc.ToolContentError):
            tc.extract_doc_blocks("# 빈 문서", "wuwa-waveplate-calculator", "x",
                                  prefix="097A",
                                  doc_name="docs/097a-next-seo-data.md")


class TestDeclarations(unittest.TestCase):
    def test_published_two(self):
        payload = json.loads((ROOT / "data/tool-pages.json").read_text(encoding="utf-8"))
        by_id = {t["id"]: t for t in payload["tools"]}
        expect = (("wuwa-waveplate-calculator", "wuwa", "waveplate-calculator",
                   "#tab-routine", "wuwa-waveplate-calculator"),
                  ("pokemon-speed-calculator", "pokemon", "speed-calculator",
                   "#tab-rank", "pkm-data"))
        for tid, hub, slug, anchor, block in expect:
            t = by_id[tid]
            self.assertEqual((t["status"], t["hub"], t["slug"], t["anchor"],
                              t["updated"]),
                             ("published", hub, slug, anchor, "2026-12-23"))
            self.assertEqual(t["content"]["renderer"], tid)
            self.assertEqual(t["content"]["source"], {"hub": hub, "block": block})
        titles = [t["title"]["ko"] for t in payload["tools"]]
        self.assertEqual(len(titles), len(set(titles)))
        urls = [f"/{t['hub']}/{t['slug']}/" for t in payload["tools"]
                if t["status"] == "published"]
        self.assertEqual(len(urls), len(set(urls)))


if __name__ == "__main__":
    unittest.main()
