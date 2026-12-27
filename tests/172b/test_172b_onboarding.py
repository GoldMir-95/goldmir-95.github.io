"""172-B 신규 유저 10분 온보딩 체크리스트 회귀 테스트.

실행: python3 -m pytest tests/172b/ -q  (또는 python3 -m unittest discover -s tests/172b)
"""
import json
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-172b.js"
CSS = ROOT / "site/static/css/nexa-172b.css"
BASE = ROOT / "site/templates/base.html"


def node_eval(expr):
    code = f"const m=require({json.dumps(str(JS))});console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node 없음")
class LogicTest(unittest.TestCase):
    def test_steps_point_at_real_surfaces(self):
        steps = node_eval("m.STEPS")
        self.assertEqual([s["id"] for s in steps],
                         ["pick", "tools", "codes", "calendar", "my"])
        self.assertEqual([s["href"] for s in steps],
                         ["#games", "#tools", "../codes/", "../calendar/", "../my/"])
        build = (ROOT / "scripts/build.py").read_text(encoding="utf-8")
        self.assertIn('id="games"', build)
        self.assertIn('id="tools"', build)
        for slug in ("codes", "calendar", "my"):
            self.assertTrue((ROOT / "site/extra" / slug / "index.html").exists(), slug)

    def test_progress(self):
        self.assertEqual(node_eval("m.progress({})"), {"done": 0, "total": 5, "pct": 0})
        self.assertEqual(node_eval("m.progress({pick:true,my:true})"),
                         {"done": 2, "total": 5, "pct": 40})
        self.assertEqual(node_eval("m.progress({pick:1,tools:1,codes:1,calendar:1,my:1,bogus:1})"),
                         {"done": 5, "total": 5, "pct": 100})

    def test_established_user_not_prompted(self):
        self.assertFalse(node_eval("m.isEstablished(0, 9)"))
        self.assertFalse(node_eval("m.isEstablished(1, 2)"))
        self.assertTrue(node_eval("m.isEstablished(1, 3)"))

    def test_merge_done_auto_only_from_real_keys(self):
        # 자동 감지는 관심 게임·방문 기록이 있을 때만, 저장된 체크는 유지, 모르는 키는 버림
        self.assertEqual(node_eval("m.mergeDone({codes:true,bogus:true},0,0)"), {"codes": True})
        self.assertEqual(node_eval("m.mergeDone({},1,0)"), {"pick": True})
        self.assertEqual(node_eval("m.mergeDone({},0,1)"), {"tools": True})
        self.assertEqual(node_eval("m.mergeDone(null,2,4)"), {"pick": True, "tools": True})

    def test_lang_pick(self):
        self.assertEqual(node_eval("m.pickLang('ko')"), "ko")
        self.assertEqual(node_eval("m.pickLang('en')"), "en")
        self.assertEqual(node_eval("m.pickLang('zh-Hant')"), "zh")
        self.assertEqual(node_eval("m.pickLang('')"), "ko")

    def test_strings_three_languages_five_steps(self):
        strings = node_eval("m.STRINGS")
        self.assertEqual(sorted(strings), ["en", "ko", "zh"])
        for lang, s in strings.items():
            self.assertEqual(len(s["steps"]), 5, lang)
            for title, desc in s["steps"]:
                self.assertTrue(title.strip() and desc.strip(), lang)


class StaticTest(unittest.TestCase):
    def test_home_only_guard_and_no_network(self):
        js = JS.read_text(encoding="utf-8")
        self.assertIn('document.querySelector(".nh-home")', js)
        self.assertIn("nexa:172b-checklist:v1", js)
        self.assertIn("nexa:favs:v1", js)
        self.assertIn("nexa:visited:v1", js)
        for banned in ("fetch(", "XMLHttpRequest", "sendBeacon"):
            self.assertNotIn(banned, js)

    def test_include_two_lines(self):
        base = BASE.read_text(encoding="utf-8")
        self.assertEqual(base.count("nexa-172b.css"), 1)
        self.assertEqual(base.count("nexa-172b.js"), 1)

    def test_css_mobile_390(self):
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("@media (max-width:520px)", css)
        self.assertIn("flex-direction:column", css)
        self.assertIn("min-height:44px", css)
        self.assertIn("min(1240px,calc(100% - 24px))", css)
        self.assertNotIn("100vw", css)


if __name__ == "__main__":
    unittest.main()
