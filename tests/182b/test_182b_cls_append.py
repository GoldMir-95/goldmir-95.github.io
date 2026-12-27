"""182-B: 184-C가 특정한 CLS 원인 insertBefore 3파일 5줄 제거 회귀."""
import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = ["site/static/js/nexa-172b.js","site/static/js/nexa-164-165b.js","site/static/js/nexa-175-176b.js"]
class Test182b(unittest.TestCase):
    def test_no_insert_before_calls(self):
        for f in FILES:
            src = (ROOT/f).read_text()
            calls = [l for l in src.splitlines() if ".insertBefore(" in l]
            self.assertEqual(calls, [], f"{f}: {calls}")
    def test_append_child_used(self):
        self.assertIn("home.appendChild(section)", (ROOT/FILES[0]).read_text())
        self.assertIn("main.appendChild(wrap)", (ROOT/FILES[1]).read_text())
        self.assertIn("panel.appendChild(bar)", (ROOT/FILES[2]).read_text())
    def test_searchbar_order_css(self):
        css = (ROOT/"site/static/css/nexa-175-176b.css").read_text()
        self.assertIn(".nx175-searchbar{order:-1}", css)
if __name__ == "__main__":
    unittest.main()
