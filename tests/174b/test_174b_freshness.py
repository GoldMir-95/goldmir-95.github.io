"""174-B 데이터 신선도 배지 + SEO 메타 반영 회귀 테스트.

실행: python3 -m pytest tests/174b/ -q
"""
import json
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-173-174b.js"
CSS = ROOT / "site/static/css/nexa-173-174b.css"
BASE = (ROOT / "site/templates/base.html").read_text(encoding="utf-8")
# 2026-12-27 12:00 로컬 기준 고정 시각
NOW = "new Date(2026,11,27,12,0,0).getTime()"


def node_eval(expr):
    code = f"const m=require({json.dumps(str(JS))});console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node 없음")
class FreshnessLogicTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(node_eval(f"m.freshness('2026-12-27',{NOW})"),
                         {"date": "2026-12-27", "days": 0, "level": "fresh"})
        self.assertEqual(node_eval(f"m.freshness('2026-11-27',{NOW}).level"), "fresh")   # 30일
        self.assertEqual(node_eval(f"m.freshness('2026-11-26',{NOW}).level"), "stale")   # 31일
        self.assertEqual(node_eval(f"m.freshness('2026-09-28',{NOW}).level"), "stale")   # 90일
        self.assertEqual(node_eval(f"m.freshness('2026-09-27',{NOW}).level"), "old")     # 91일

    def test_no_fabrication_for_invalid_or_future(self):
        for bad in ("", "2026-13-01", "2026-02-30", "12/27/2026", "2026-12-28", "미확인"):
            self.assertIsNone(node_eval(f"m.freshness({json.dumps(bad)},{NOW})"), bad)

    def test_badge_text_three_languages(self):
        self.assertEqual(node_eval(f"m.badgeText(m.freshness('2026-12-27',{NOW}),'ko')"), "오늘 갱신")
        self.assertEqual(node_eval(f"m.badgeText(m.freshness('2026-12-20',{NOW}),'en')"), "Updated 7d ago")
        self.assertIn("需確認", node_eval(f"m.badgeText(m.freshness('2026-11-01',{NOW}),'zh-Hant')"))


class StaticTest(unittest.TestCase):
    def test_no_network_no_storage(self):
        js = JS.read_text(encoding="utf-8")
        for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "localStorage.", "localStorage["):
            self.assertNotIn(banned, js)
        self.assertIn('querySelectorAll("[data-updated]")', js)

    def test_base_wiring_and_seo_referrer(self):
        self.assertIn("nexa-173-174b.css", BASE)
        self.assertIn("nexa-173-174b.js", BASE)
        self.assertIn('<meta name="referrer" content="strict-origin-when-cross-origin">', BASE)
        # 기존 SEO 메타 유지
        for meta in ('rel="canonical"', 'property="og:title"', 'name="twitter:card"'):
            self.assertIn(meta, BASE)

    def test_css_levels_and_mobile(self):
        css = CSS.read_text(encoding="utf-8")
        for cls in (".is-fresh", ".is-stale", ".is-old", "@media (max-width:520px)"):
            self.assertIn(cls, css)


if __name__ == "__main__":
    unittest.main()
