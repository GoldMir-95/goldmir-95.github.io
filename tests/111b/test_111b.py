import pathlib, unittest
root=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_fav_44(self):
  s=(root/'site/static/css/style.css').read_text()
  self.assertIn('.quick-result-fav:focus-visible',s)
  i=s.index('.quick-result-fav {'); self.assertIn('width: 44px; height: 44px',s[i:i+300])
 def test_dock(self):
  s=(root/'site/static/css/nexa-oneflow.css').read_text()
  self.assertIn('.of-dock a span',s); self.assertIn('safe-area-inset-bottom',s)
 def test_fav_key_preserved(self):
  self.assertIn('nexa:favs:v1',(root/'site/static/js/search.js').read_text())
if __name__=='__main__': unittest.main()
