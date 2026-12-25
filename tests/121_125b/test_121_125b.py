import pathlib, unittest
R=pathlib.Path(__file__).resolve().parents[2]
CSS=(R/"site/static/css/nexa-chrome.css").read_text()
class T(unittest.TestCase):
    def test_tokens(self):
        for s in ["--nx-comp-touch","--nx-comp-focus","121~125-B"]: self.assertIn(s,CSS)
    def test_surfaces(self):
        for s in ['data-nxs-game="silver-palace"','data-nxs-game="lol"','data-nxs-game="tft"','data-nxs-game="pokemon"','.guide-toc','prefers-reduced-motion']: self.assertIn(s,CSS)
    def test_no_brand_or_placeholder(self):
        block=CSS.split("121~125-B")[1]
        for s in ["미확인","lol.ps","PS순","OP.GG"]: self.assertNotIn(s,block)
    def test_doc(self):
        d=(R/"docs/121-125b-integrated-ux.md").read_text()
        for s in ["121-B","122-B","123-B","124-B","125-B"]: self.assertIn(s,d)
if __name__=="__main__": unittest.main()
