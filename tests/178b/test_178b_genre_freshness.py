"""178-B VideoGame JSON-LD genre 매핑 + 실버 팰리스 신선도 표기 회귀 테스트.

178-A 실측: VideoGame 노드 102개 전부 genre 누락(top 21 · nested 81).
공식 출처로 확인된 slug 8종만 언어별 genre 를 붙이고, 매핑에 없는 slug 는
추측하지 않고 생략합니다. 실버 팰리스 자료 기준일(2026-12-15 확인분,
14일 경계 2026-12-29)은 날짜를 속여 올리지 않고 허브 표시와
data/apps.json updated 가 같은 날짜를 가리키는지 고정합니다.

실행: python3 -m unittest discover -s tests/178b -v
"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

LANGS = ("ko", "en", "zh-Hant")
EXPECTED_SLUGS = {"ananta", "gta-6", "dednet", "palworld-mobile",
                  "silver-palace", "genshin", "lol", "maplestory"}


class GenreMappingTest(unittest.TestCase):
    def test_official_mapping_exact(self):
        # 178-A 공식 출처 매핑안 그대로.
        self.assertEqual(builder.video_game_genre("ananta", "ko"), ["어반 오픈 월드 RPG"])
        self.assertEqual(builder.video_game_genre("ananta", "en"), ["Urban open world RPG"])
        self.assertEqual(builder.video_game_genre("ananta", "zh-Hant"), ["都市題材開放世界 RPG"])
        self.assertEqual(builder.video_game_genre("gta-6", "ko"), ["액션 어드벤처"])
        self.assertEqual(builder.video_game_genre("gta-6", "en"), ["Action Adventure"])
        self.assertEqual(builder.video_game_genre("gta-6", "zh-Hant"), ["動作與冒險"])

    def test_all_mapped_slugs_have_three_languages(self):
        self.assertEqual(set(builder.VIDEO_GAME_GENRES), EXPECTED_SLUGS)
        for slug in EXPECTED_SLUGS:
            for lang in LANGS:
                values = builder.video_game_genre(slug, lang)
                self.assertTrue(values, f"{slug}/{lang} genre 비어 있음")
                self.assertTrue(all(isinstance(v, str) and v.strip() for v in values))

    def test_unmapped_slug_omits_genre_no_guessing(self):
        for slug in ("pokemon", "tft", "arc-raiders", "wuwa", "starrail", "sts2", "", None):
            self.assertIsNone(builder.video_game_genre(slug, "ko"), slug)

    def test_meta_labels_exclude_platform_terms(self):
        # game_meta genres 중 플랫폼 표기('콘솔 우선'·'모바일')는 genre 가 아님.
        self.assertNotIn("콘솔 우선", builder.video_game_genre("dednet", "ko"))
        self.assertNotIn("모바일", builder.video_game_genre("palworld-mobile", "ko"))


class JsonLdGenreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = builder.Site("https://example.com")

    def test_game_jsonld_top_level_genre(self):
        for game in self.site.games:
            for lang in LANGS:
                graph = self.site.game_jsonld(game, lang, "home")["@graph"]
                node = next(n for n in graph if n.get("@type") == "VideoGame")
                self.assertEqual(node.get("genre"),
                                 builder.video_game_genre(game.slug, lang),
                                 f"{game.slug}/{lang}")

    def test_guide_jsonld_nested_genre(self):
        seen = set()
        for guide in self.site.guides:
            slug = self.site.guide_game_slug(guide)
            for lang in LANGS:
                graph = self.site.guide_jsonld(guide, lang)["@graph"]
                article = next(n for n in graph if n.get("@type") == "Article")
                about = article.get("about")
                if slug in EXPECTED_SLUGS:
                    self.assertIsNotNone(about, f"{guide.slug}/{lang}")
                    self.assertEqual(about.get("genre"),
                                     builder.video_game_genre(slug, lang),
                                     f"{guide.slug}/{lang}")
                    seen.add(slug)
                elif about is not None:
                    self.assertNotIn("genre", about, f"{guide.slug}/{lang} 추측 genre 금지")
        # nested 실측 slug 6종이 실제로 커버되는지.
        self.assertEqual(seen, {"silver-palace", "ananta", "gta-6",
                                "genshin", "lol", "maplestory"})


class SilverFreshnessTest(unittest.TestCase):
    def test_hub_display_matches_apps_updated(self):
        apps = json.loads((ROOT / "data/apps.json").read_text(encoding="utf-8"))
        updated = apps["apps"]["silver-palace"]["updated"]
        hub = (ROOT / "site/extra/silver-palace/index.html").read_text(encoding="utf-8")
        # 허브의 기준일 표기 2곳이 apps.json updated 와 같은 날짜여야 합니다.
        # (자료 확인분 2026-12-15, 14일 경계 2026-12-29 — 날짜를 속여
        #  올리지 않고, 재확인 전까지 표시 날짜가 실제 확인일을 가리킵니다.)
        self.assertIn(f"KR · {updated} 기준", hub)
        self.assertIn(f"공식 1.0 자료 확인 {updated}", hub)
        self.assertNotIn("최신 자료", hub)


if __name__ == "__main__":
    unittest.main()
