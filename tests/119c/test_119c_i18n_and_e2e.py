"""119-C: build.py i18n 키 누락 방지 게이트 · 1280px 영문 헤더 겹침 방지 · 핵심 E2E 계약 회귀 테스트."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class Test119cGatesAndContracts(unittest.TestCase):
    def test_all_build_py_i18n_literal_keys_exist_in_all_langs(self):
        strings = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))["strings"]
        src = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
        keys = set()
        for pat in (
            r'\.P\.get\(\s*["\']([a-z0-9_.-]+)["\']',
            r'\(\s*["\'](search\.empty_cta\.[a-z0-9_.-]+)["\']',
        ):
            for k in re.findall(pat, src):
                if not k.endswith("."):
                    keys.add(k)
        self.assertGreaterEqual(len(keys), 50)
        missing = sorted(k for k in keys if k not in strings)
        self.assertEqual(missing, [], f"missing i18n keys: {missing}")
        for k in sorted(keys):
            for lang in ("ko", "en", "zh-Hant"):
                self.assertTrue(str(strings[k].get(lang, "")).strip(), f"empty {k}.{lang}")

    def test_en_desktop_header_compact_rule_present(self):
        css = (ROOT / "site" / "static" / "css" / "nexa-chrome.css").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 1320px) and (min-width: 1101px)", css)
        self.assertIn("max-width: 190px", css)

    def test_core_e2e_markers_present(self):
        build_py = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
        self.assertIn('data-component\',\'AnalyticsOptOutToggle\'', build_py)
        self.assertIn("search.empty_cta.codes", build_py)
        self.assertIn("search.empty_cta.silver", build_py)
        self.assertIn("search.empty_cta.lol", build_py)
        hub_js = (ROOT / "site" / "static" / "js" / "hub.js").read_text(encoding="utf-8")
        self.assertIn("data-pinned-section", hub_js)
        self.assertIn("data-fav-remove", hub_js)
        sp_html = (ROOT / "site" / "extra" / "silver-palace" / "index.html").read_text(encoding="utf-8")
        self.assertIn("스포일러 가림", sp_html)
        self.assertIn("3줄 답변 복사", sp_html)


if __name__ == "__main__":
    unittest.main()
