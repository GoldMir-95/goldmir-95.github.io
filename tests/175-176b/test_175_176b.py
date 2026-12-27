"""175~176-B 통합 검색·알림 설정·검증 표시 회귀 테스트.

실행: python3 -m pytest tests/175-176b/ -q
"""
import json
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = ROOT / "site/static/js/nexa-175-176b.js"
CSS = ROOT / "site/static/css/nexa-175-176b.css"
BASE = ROOT / "site/templates/base.html"


def node_eval(expr):
    code = f"const m=require({json.dumps(str(JS))});console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@unittest.skipUnless(shutil.which("node"), "node 없음")
class SearchLogicTest(unittest.TestCase):
    def test_initials_chosung(self):
        self.assertEqual(node_eval("m.initials('원신')"), "ㅇㅅ")
        self.assertEqual(node_eval("m.initials('실버 팰리스')"), "ㅅㅂㅍㄹㅅ")
        self.assertEqual(node_eval("m.initials('LoL')"), "LoL")

    def test_filter_by_game(self):
        entries = [
            {"kind": "game", "title": "원신", "keys": "원신 genshin"},
            {"kind": "page", "title": "원신 · 계산기", "keys": "원신 계산기"},
            {"kind": "character", "title": "푸리나", "keys": "푸리나 원신"},
            {"kind": "page", "title": "명조 · 계산기", "keys": "명조 계산기"},
        ]
        got = node_eval(f"m.filterByGame({json.dumps(entries, ensure_ascii=False)},'원신').map(e=>e.title)")
        self.assertEqual(got, ["원신", "원신 · 계산기", "푸리나"])
        self.assertEqual(node_eval(f"m.filterByGame({json.dumps(entries, ensure_ascii=False)},'').length"), 4)
        self.assertEqual(node_eval(f"m.gameTitles({json.dumps(entries, ensure_ascii=False)})"), ["원신"])

    def test_api_sanitize_rejects_unsafe(self):
        payload = {"results": [
            {"title": "원신", "url": "/ko/genshin/", "sub": "허브"},
            {"title": "x", "url": "javascript:alert(1)"},
            {"title": "y", "url": "//evil.example/"},
            {"title": "z", "url": "https://evil.example/"},
            {"title": "", "url": "/ko/"},
            {"url": "/ko/"},
        ]}
        got = node_eval(f"m.sanitizeApiResults({json.dumps(payload, ensure_ascii=False)})")
        self.assertEqual(got, [{"title": "원신", "url": "/ko/genshin/", "sub": "허브"}])
        self.assertEqual(node_eval("m.sanitizeApiResults(null)"), [])
        self.assertEqual(node_eval("m.sanitizeApiResults({results:'x'})"), [])


@unittest.skipUnless(shutil.which("node"), "node 없음")
class NotifyLogicTest(unittest.TestCase):
    def test_sanitize_drops_pii_and_unknown(self):
        raw = {"master": True, "email": "a@b.c", "name": "x",
               "topics": {"codes": True, "patch": "yes", "bogus": True}}
        got = node_eval(f"m.sanitizeNotify({json.dumps(raw)})")
        self.assertEqual(got, {"v": 1, "master": True, "topics": {
            "codes": True, "schedule": False, "patch": False, "favs": False}})

    def test_master_gate(self):
        off = {"master": False, "topics": {"codes": True, "schedule": True, "patch": True, "favs": True}}
        self.assertEqual(node_eval(f"m.effectiveTopics({json.dumps(off)})"),
                         {"codes": False, "schedule": False, "patch": False, "favs": False})
        on = {"master": True, "topics": {"codes": True}}
        self.assertTrue(node_eval(f"m.effectiveTopics({json.dumps(on)}).codes"))


@unittest.skipUnless(shutil.which("node"), "node 없음")
class ValidationLogicTest(unittest.TestCase):
    def test_gacha_prob_and_invariants(self):
        r = node_eval("m.checkGacha({ratePct:50,pity:90,pulls:2,guaranteed:false})")
        self.assertTrue(r["ok"])
        self.assertAlmostEqual(r["prob"], 0.75)
        r = node_eval("m.checkGacha({ratePct:0.6,pity:90,pulls:90,guaranteed:true})")
        self.assertEqual(r["prob"], 1)
        self.assertIn({"id": "pityGuarantee", "status": "pass"}, r["checks"])
        r = node_eval("m.checkGacha({ratePct:0.6,pity:90,pulls:0,guaranteed:false})")
        self.assertEqual(r["prob"], 0)

    def test_gacha_invalid_makes_no_prob(self):
        for expr in ("{ratePct:0,pity:90,pulls:10}", "{ratePct:101,pity:90,pulls:10}",
                     "{ratePct:1,pity:0,pulls:10}", "{ratePct:1,pity:90.5,pulls:10}",
                     "{ratePct:1,pity:90,pulls:-1}", "{}"):
            r = node_eval(f"m.checkGacha({expr})")
            self.assertFalse(r["ok"], expr)
            self.assertIsNone(r["prob"], expr)

    def test_sanitize_validation(self):
        payload = {"checks": [
            {"label": "공식 출처", "status": "pass", "detail": "확인"},
            {"label": "x", "status": "ok"},
            {"label": "", "status": "fail"},
            {"status": "warn"},
        ]}
        got = node_eval(f"m.sanitizeValidation({json.dumps(payload, ensure_ascii=False)})")
        self.assertEqual(got, [{"label": "공식 출처", "status": "pass", "detail": "확인"}])


class StaticTest(unittest.TestCase):
    def test_include_two_lines_after_search(self):
        base = BASE.read_text(encoding="utf-8")
        self.assertEqual(base.count("nexa-175-176b.css"), 1)
        self.assertEqual(base.count("nexa-175-176b.js"), 1)
        self.assertLess(base.index("assets/js/search.js"), base.index("nexa-175-176b.js"))

    def test_fallback_and_no_pii_storage(self):
        js = JS.read_text(encoding="utf-8")
        self.assertIn("srcFallback", js)               # API 실패 시 로컬 폴백 명시
        self.assertIn("nexa:175-notify:v1", js)
        for banned in ("sendBeacon", "document.cookie"):
            self.assertNotIn(banned, js)
        # API 주소가 없으면 fetch 자체를 하지 않는 분기가 있어야 한다
        self.assertIn("if (!apiUrl)", js)

    def test_css_mobile_390(self):
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("@media (max-width:520px)", css)
        self.assertIn("min-height:44px", css)
        self.assertIn("minmax(0,1fr)", css)
        self.assertNotIn("100vw", css)

    def test_no_competitor_brand(self):
        for path in (JS, CSS):
            text = path.read_text(encoding="utf-8").lower()
            for brand in ("lol.ps", "op.gg", "lolchess"):
                self.assertNotIn(brand, text, path.name)


if __name__ == "__main__":
    unittest.main()
