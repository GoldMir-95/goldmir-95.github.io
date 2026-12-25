import pathlib, unittest
R=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
    def test_quicknav(self):
        b=(R/'scripts/build.py').read_text()
        for x in ['ToolQuickNav','ToolGuides','ToolRelated','ToolHubCta','#tool-guides']:
            self.assertIn(x,b)
    def test_components(self):
        j=(R/'site/static/js/tool-pages.js').read_text()
        for x in ['ToolJumpNav','RecentTools','ToolResultShare','prefers-reduced-motion']:
            self.assertIn(x,j)
    def test_touch44(self):
        c=(R/'site/static/css/tool-pages.css').read_text()
        self.assertIn('.tc-quicknav a',c); self.assertIn('min-height: 44px',c)
        h=(R/'site/static/css/nexa-home-dark.css').read_text()
        self.assertNotIn('.nh-card .game-fav { width: 40px',h)
if __name__=='__main__': unittest.main()
