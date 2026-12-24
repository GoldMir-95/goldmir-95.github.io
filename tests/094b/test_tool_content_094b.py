"""094-B: content 인터페이스·렌더러 정답/예외·쿠폰 연결점 테스트.

    python3 -m unittest discover -s tests/094b -v
    node tests/094b/tool-pages.test.js   (인페이지 계산 순수 함수)
"""
import copy
import json
import pathlib
import re
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402
import tool_content as tc  # noqa: E402

ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["site_origin"]


def hub_data(hub, block):
    html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    return html, tc.extract_json_block(html, block, hub)


class TestTft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html, cls.data = hub_data("tft", "tft-data")
        cls.icons = tc.parse_tft_icons(cls.html, "tft")
        cls.out = tc.render_tft(cls.data, cls.icons, hub_href="/tft/", label="tft")

    def test_counts_and_example(self):
        self.assertEqual(len(re.findall(r'data-tc-item-row="', self.out)), 36)
        self.assertEqual(len(re.findall(r'data-tc-matrix-cell="', self.out)), 64)
        self.assertIn("곡궁 + 쓸데없이 큰 지팡이 = ", self.out)
        self.assertIn("구인수의 격노검", self.out)
        self.assertIn("현재 메타 덱 사용 없음", self.out)  # 사용 0종도 숨기지 않음
        self.assertIn('id="tft-combiner-data"', self.out)

    def test_usage_definition_units_and_decks(self):
        usage = tc.tft_usage(self.data, "tft")
        # 가고일 돌갑옷: 칸 12 / 유닛 11 / 덱 10 — 라벨은 유닛+덱 병기
        self.assertEqual((usage["가고일 돌갑옷"]["units"], usage["가고일 돌갑옷"]["decks"]), (11, 10))
        self.assertEqual(usage["구인수의 격노검"]["units"], 4)
        self.assertEqual(usage["붉은 덩굴정령"]["units"], 0)

    def test_broken_source_dies(self):
        broken = copy.deepcopy(self.data)
        broken["items"] = broken["items"][:-1]
        with self.assertRaises(tc.ToolContentError):
            tc.render_tft(broken, self.icons, hub_href="/tft/", label="tft")
        broken2 = copy.deepcopy(self.data)
        broken2["decks"][0]["units"][0]["items"] = ["없는템"]
        with self.assertRaises(tc.ToolContentError):
            tc.render_tft(broken2, self.icons, hub_href="/tft/", label="tft")
        icons = {"version": self.icons["version"], "map": dict(self.icons["map"])}
        icons["map"].pop("죽음의 검")
        with self.assertRaises(tc.ToolContentError):
            tc.render_tft(self.data, icons, hub_href="/tft/", label="tft")


class TestGenshin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html, cls.data = hub_data("genshin", "genshin-data")
        cls.out = tc.render_genshin(cls.data, hub_href="/genshin/", label="genshin")

    def test_counts_and_examples(self):
        self.assertEqual(len(re.findall(r'data-tc-reaction-row="', self.out)), 15)
        self.assertEqual(len(re.findall(r'data-tc-resonance-row="', self.out)), 8)
        self.assertEqual(len(re.findall(r'data-tc-lunar-row="', self.out)), 5)
        self.assertEqual(len(re.findall(r'data-tc-quick-row="', self.out)), 4)
        self.assertIn("물 부착 → 불 공격 = 증발 1.5배", self.out)
        self.assertIn("+34.75%", self.out)  # EM 200 증폭 보너스
        self.assertIn("공명: 열정의 불", self.out)

    def test_orders_not_els(self):
        v = tc.validate_genshin(self.data, "genshin")
        vap = next(r for r in v["reactions"] if r["id"] == "vaporize")
        self.assertEqual([(o["aura"], o["mult"]) for o in vap["orders"]],
                         [("hydro", 1.5), ("pyro", 2.0)])
        # 물 없는 풀+번개 파티에는 만개가 뜨지 않는다(requires)
        names = [r["name"] for r in tc.genshin_possible(v, {"dendro", "electro"})]
        self.assertNotIn("만개", names)
        names = [r["name"] for r in tc.genshin_possible(v, {"dendro", "electro", "hydro"})]
        self.assertIn("만개", names)
        # 풀+바람 확산 없음, 물+바람 확산 있음
        self.assertNotIn("확산", [r["name"] for r in tc.genshin_possible(v, {"dendro", "anemo"})])
        self.assertIn("확산", [r["name"] for r in tc.genshin_possible(v, {"hydro", "anemo"})])

    def test_resonance_rules(self):
        v = tc.validate_genshin(self.data, "genshin")
        self.assertEqual(tc.genshin_resonance(v, ["pyro", "pyro", "hydro"]), [])  # 3인
        both = [r["name"] for r in tc.genshin_resonance(v, ["pyro", "pyro", "cryo", "cryo"])]
        self.assertEqual(both, ["열정의 불", "분쇄의 얼음"])
        guard = [r["name"] for r in tc.genshin_resonance(v, ["pyro", "hydro", "cryo", "electro"])]
        self.assertEqual(guard, ["뒤엉킨 수호"])

    def test_hub_uses_json_block(self):
        self.assertIn('JSON.parse(document.getElementById("genshin-data")', self.html)
        self.assertNotIn("var REACTIONS = [", self.html)


class TestPokemon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html, cls.data = hub_data("pokemon", "pkm-data")
        cls.out = tc.render_pokemon(cls.data, hub_href="/pokemon/", label="pokemon")

    def test_counts_and_answers(self):
        self.assertEqual(len(re.findall(r'data-tc-defense-row="', self.out)), 18)
        self.assertEqual(len(re.findall(r'data-tc-cell="', self.out)), 324)
        v = tc.validate_pokemon(self.data, "pokemon")
        buckets = tc.pokemon_buckets(v["chart"], v["names"], ["물", "페어리"])
        self.assertEqual(buckets[2], ["전기", "풀", "독"])
        self.assertEqual(buckets[0], ["드래곤"])
        buckets = tc.pokemon_buckets(v["chart"], v["names"], ["드래곤", "땅"])
        self.assertEqual(buckets[4], ["얼음"])
        self.assertEqual(buckets[0], ["전기"])
        # ×0 지배 + 상쇄
        self.assertIn("전기", tc.pokemon_buckets(v["chart"], v["names"], ["비행", "땅"])[0])
        self.assertIn("얼음", tc.pokemon_buckets(v["chart"], v["names"], ["풀", "강철"])[1])
        offense = tc.pokemon_offense(v["chart"], v["names"], ["물", "페어리"])
        self.assertEqual(offense["strong"], ["불꽃", "격투", "땅", "바위", "드래곤", "악"])
        self.assertEqual(offense["blocked"], [])

    def test_broken_chart_dies(self):
        broken = copy.deepcopy(self.data)
        broken["chart"]["노말"]["격투"] = 3
        with self.assertRaises(tc.ToolContentError):
            tc.render_pokemon(broken, hub_href="/pokemon/", label="pokemon")


class TestInterfaceAndCouponHook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = builder.Site(ORIGIN)

    def test_published_without_content_dies(self):
        raw = {"id": "x-tool", "hub": "pokemon", "slug": "x-tool", "anchor": "#tab-type",
               "status": "published", "lang": "ko",
               "title": {"ko": "x"}, "description": {"ko": "y"}, "updated": "2026-12-23"}
        with self.assertRaises(SystemExit):
            self.site.resolve_tool_pages({"schema_version": 1, "tools": [raw]}, source="t")
        raw["content"] = {"renderer": "nope", "source": {"hub": "pokemon", "block": "pkm-data"}}
        with self.assertRaises(SystemExit):
            self.site.resolve_tool_pages({"schema_version": 1, "tools": [raw]}, source="t")

    def test_published_pages_render(self):  # 103-B 2종 + 105-B 2종 추가로 15종
        tools = {t["id"]: t for t in self.site.tool_pages_published()}
        self.assertEqual(set(tools), {"tft-item-combiner", "genshin-elemental-reactions",
                                      "pokemon-type-calculator", "genshin-resin-calculator",
                                      "starrail-trailblaze-power-calculator",
                                      "wuwa-waveplate-calculator",
                                      "pokemon-speed-calculator",
                                      "maplestory-boss-crystal-calculator",
                                      "lol-aram-augment-tier",
                                      "arc-raiders-weapon-loadout-tier",
                                      "sts2-card-character-tier",
                                      "genshin-pity-calculator",
                                      "starrail-warp-calculator",
                                      "maplestory-starforce-calculator",
                                      "wuwa-convene-calculator"})
        for tool in tools.values():
            html = self.site.render_tool_page(tool)
            self.assertIn(f'data-tool-content="{tool["content"]["renderer"]}"', html)
            self.assertIn("/assets/js/tool-pages.js", html)
            self.assertIn("/assets/css/tool-pages.css", html)
            self.assertEqual(len(re.findall(r"<h1[ >]", html)), 1)

    def test_coupon_hook_absent_is_noop_and_once(self):
        site = types.SimpleNamespace(tool_pages=[], tool_content_renderers={})
        # 실제 coupon_pages 모듈이 있으면 이 테스트 환경 전제가 달라진다.
        if builder.importlib.util.find_spec("coupon_pages") is not None:
            self.skipTest("coupon_pages 모듈이 있는 환경")
        self.assertFalse(builder.maybe_register_coupon_pages(site))
        self.assertFalse(builder.maybe_register_coupon_pages(site))

    def test_coupon_hook_registers_and_errors_propagate(self):
        calls = []

        def register(site):
            calls.append(1)
            site.tool_content_renderers["redeem-codes"] = lambda s, tool: "<p>쿠폰</p>"
            return [{"id": "genshin-redeem-codes", "url": "/genshin/redeem-codes/"}]

        fake = types.ModuleType("coupon_pages")
        fake.register_coupon_pages = register
        sys.modules["coupon_pages"] = fake
        try:
            site = types.SimpleNamespace(tool_pages=[], tool_content_renderers={})
            self.assertTrue(builder.maybe_register_coupon_pages(site))
            self.assertFalse(builder.maybe_register_coupon_pages(site))  # 1회만
            self.assertEqual(len(calls), 1)
            self.assertEqual(site.tool_pages[0]["id"], "genshin-redeem-codes")
            self.assertIn("redeem-codes", site.tool_content_renderers)

            def boom(site):
                raise RuntimeError("coupon boom")
            fake.register_coupon_pages = boom
            site2 = types.SimpleNamespace(tool_pages=[], tool_content_renderers={})
            with self.assertRaises(RuntimeError):  # 오류를 숨기지 않음
                builder.maybe_register_coupon_pages(site2)
        finally:
            sys.modules.pop("coupon_pages", None)

    def test_embed_json_escapes_script_close(self):
        out = tc.embed_json("x", {"a": "</script><b>"})
        self.assertNotIn("</script><b>", out)
        self.assertIn("\\u003c/script\\u003e", out)


if __name__ == "__main__":
    unittest.main()
