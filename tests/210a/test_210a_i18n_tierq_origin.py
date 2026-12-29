#!/usr/bin/env python3
"""210-A 회귀 테스트 — i18n '넥사' 잔존 정리 · manifest TIERQ · site_origin 컷오버.

    python3 -m pytest tests/210a/ -v
    python3 tests/210a/test_210a_i18n_tierq_origin.py

검증 축
  1) data/i18n.json: 한글 '넥사' 0건, 독립 단어 NEXA 0건.
     site.name · site.title_suffix · meta.hub.title 이 TIERQ/티어큐 로 정리됨.
  2) config.json: site_origin = https://tierq.pages.dev · base_path = "".
  3) 빌드 매니페스트: name 에 '넥사' 없음, short_name == TIERQ,
     한국어 name 이 '티어큐 — …' 로 시작.
  4) 운영 호스트 가드(AdSense/GA4): config site_origin 에서 파생된
     tierq.pages.dev 이며 구 goldmir-95.github.io 가 아님.
  5) 네이버 서치어드바이저 소유확인: config.verification.naver 에 정확한 토큰이 있고
     verify_tags() 가 content 오타 없이 해당 메타태그를 출력함.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

I18N_PATH = ROOT / "data" / "i18n.json"
CONFIG_PATH = ROOT / "config.json"
STANDALONE_NEXA = re.compile(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])")
NEW_ORIGIN = "https://tierq.pages.dev"
OLD_ORIGIN = "https://goldmir-95.github.io"


def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


NAVER_TOKEN = "bdbe26e183fa913278e1473558faf8a4934ca0f8"


class I18nTierqTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = I18N_PATH.read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.strings = cls.doc["strings"]
        cls.config = load_json(CONFIG_PATH)

    def test_no_korean_nexa_in_i18n(self):
        self.assertEqual(self.raw.count("넥사"), 0, "data/i18n.json 에 '넥사' 가 남아 있습니다")

    def test_no_standalone_nexa_in_i18n_values(self):
        hits = []
        for key, value in self.strings.items():
            for lang, text in value.items():
                if STANDALONE_NEXA.search(str(text)):
                    hits.append(f"{key}.{lang}: {text}")
        self.assertEqual(hits, [], f"data/i18n.json 독립 단어 NEXA 잔존: {hits[:5]}")

    def test_site_name_and_title_suffix(self):
        self.assertEqual(self.strings["site.name"],
                         {"ko": "티어큐", "en": "TIERQ", "zh-Hant": "TIERQ"})
        self.assertEqual(self.strings["site.title_suffix"],
                         {"ko": "티어큐", "en": "TIERQ", "zh-Hant": "TIERQ"})

    def test_hub_meta_title_brand(self):
        title = self.strings["meta.hub.title"]
        self.assertTrue(title["ko"].startswith("티어큐 — "), title["ko"])
        self.assertTrue(title["en"].startswith("TIERQ — "), title["en"])
        self.assertTrue(title["zh-Hant"].startswith("TIERQ — "), title["zh-Hant"])
        for lang, text in title.items():
            self.assertNotIn("넥사", text, lang)
            self.assertNotRegex(text, STANDALONE_NEXA)

    def test_faq_and_contact_brand(self):
        for key in ("hub.faq.1.q", "hub.faq.3.q", "hub.faq.3.a",
                    "game.faq.official.a", "contact.email_note"):
            for lang, text in self.strings[key].items():
                self.assertNotIn("넥사", text, f"{key}.{lang}")
                self.assertNotRegex(text, STANDALONE_NEXA, f"{key}.{lang}")

    def test_my_brand_label(self):
        for key in ("nav.quick.my", "hub.hero.shortcut.my", "hub.nav.my"):
            self.assertEqual(self.strings[key]["ko"], "MY TIERQ", key)
            self.assertEqual(self.strings[key]["en"], "MY TIERQ", key)


class SiteOriginCutoverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_json(CONFIG_PATH)

    def test_config_site_origin(self):
        self.assertEqual(self.config["site_origin"], NEW_ORIGIN)
        self.assertEqual(self.config["base_path"], "")
        self.assertNotIn(OLD_ORIGIN, self.config["site_origin"])

    def test_prod_host_guards_follow_site_origin(self):
        self.assertEqual(builder.ADSENSE_PROD_HOST, "tierq.pages.dev")
        self.assertEqual(builder.ANALYTICS_PROD_HOST, "tierq.pages.dev")
        snippet = builder.adsense_loader_snippet("ca-pub-5619557886268899")
        self.assertIn("location.hostname==='tierq.pages.dev'", snippet)
        self.assertNotIn("goldmir-95.github.io", snippet)

    def test_manifest_uses_tierq(self):
        old_dist = builder.DIST
        try:
            with tempfile.TemporaryDirectory() as tmp:
                builder.DIST = pathlib.Path(tmp)
                site = builder.Site(NEW_ORIGIN)
                site.build_manifest()
                manifest = json.loads(
                    (pathlib.Path(tmp) / "manifest.webmanifest").read_text(encoding="utf-8"))
        finally:
            builder.DIST = old_dist
        self.assertEqual(manifest["short_name"], "TIERQ")
        self.assertNotIn("넥사", manifest["name"])
        self.assertNotRegex(manifest["name"], STANDALONE_NEXA)
        self.assertTrue(manifest["name"].startswith("티어큐 — "), manifest["name"])
        self.assertEqual(manifest["start_url"], "/ko/")
        self.assertEqual(manifest["scope"], "/")

    def test_search_index_hub_keys_brand(self):
        site = builder.Site(NEW_ORIGIN)
        hub_keys = [e["keys"] for e in site.search_index()["entries"]
                    if e.get("kind") == "hub" and e.get("url") == "/ko/"]
        self.assertTrue(hub_keys, "허브 검색 색인 항목이 없습니다")
        self.assertNotIn("넥사", hub_keys[0])
        self.assertNotRegex(hub_keys[0], STANDALONE_NEXA)
        self.assertIn("티어큐", hub_keys[0])

    def test_naver_verification_meta_token(self):
        self.assertEqual(self.config["verification"]["naver"], NAVER_TOKEN)
        site = builder.Site(NEW_ORIGIN)
        tags = site.verify_tags()
        expected = f'<meta name="naver-site-verification" content="{NAVER_TOKEN}">'
        self.assertIn(expected, tags)
        self.assertEqual(tags.count("naver-site-verification"), 1)
        self.assertNotIn('<meta name="naver-site-verification" content="">', tags)

    def test_naver_verification_not_cleared_by_empty_env(self):
        import os
        old = os.environ.get("NEXA_NAVER_SITE_VERIFICATION")
        os.environ["NEXA_NAVER_SITE_VERIFICATION"] = ""
        try:
            site = builder.Site(NEW_ORIGIN)
        finally:
            if old is None:
                os.environ.pop("NEXA_NAVER_SITE_VERIFICATION", None)
            else:
                os.environ["NEXA_NAVER_SITE_VERIFICATION"] = old
        self.assertIn(NAVER_TOKEN, site.verify_tags())



if __name__ == "__main__":
    unittest.main(verbosity=2)
