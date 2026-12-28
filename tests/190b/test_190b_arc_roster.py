import pathlib, re, unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_roster_no_plain_820(self):
  s=(ROOT/'site/extra/silver-palace/index.html').read_text(encoding='utf-8')
  self.assertNotIn('#roster-grid { min-height: 820px', s)
  self.assertIn('#roster-grid:empty', s)
 def test_arc_mobile_compression_present(self):
  s=(ROOT/'site/extra/arc-raiders/index.html').read_text(encoding='utf-8')
  self.assertIn('189-B', s)
if __name__=='__main__': unittest.main()
