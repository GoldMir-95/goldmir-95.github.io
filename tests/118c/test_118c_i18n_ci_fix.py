"""118-C: PR #205/#206 CI 실패 원인(누락 i18n 키 8종) 회귀 테스트."""
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
REQUIRED_KEYS = (
    "guides.tools",
    "search.empty",
    "search.empty_cta.codes",
    "search.empty_cta.lol",
    "search.empty_cta.silver",
    "search.empty_pii",
    "toolpage.guides",
    "toolpage.guides_all",
)


class Test118cI18nCiFix(unittest.TestCase):
    def test_required_keys_present_all_langs(self):
        strings = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
        for key in REQUIRED_KEYS:
            self.assertIn(key, strings, f"missing i18n key: {key}")
            for lang in ("ko", "en", "zh-Hant"):
                self.assertTrue(str(strings[key].get(lang, "")).strip(), f"empty {key}.{lang}")


if __name__ == "__main__":
    unittest.main()
