"""107-B: 도구 섹션 점프·가이드 목차 칩·홈 점프 존재 검증 (소스 기준)."""
import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
    def test_tool_jump(self):
        js=(ROOT/'site/static/js/tool-pages.js').read_text()
        css=(ROOT/'site/static/css/tool-pages.css').read_text()
        self.assertIn('initJumpNav',js); self.assertIn('tc-jump',js)
        self.assertIn('IntersectionObserver',js)
        self.assertIn('.tc-jump',css); self.assertIn('min-height: 44px',css)
        self.assertIn('scroll-margin-top',css)
    def test_guide_home(self):
        css=(ROOT/'site/static/css/style.css').read_text()
        build=(ROOT/'scripts/build.py').read_text()
        self.assertIn('.guide-toc ol',css); self.assertIn('.nh-jump',css)
        self.assertIn('class="nh-jump"',build)
        for a in ('#games','#tools','#guides'): self.assertIn(a,build)
if __name__=='__main__': unittest.main()
