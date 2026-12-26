"""109-B: PR #186(107-B 점프 칩)+PR #188(108-B 상호 연결) 결합 정적 회귀 감사.

실브라우저 없음 — CSS 오버플로 가드·산출물 마커·앵커 실재만 검증한다.
360/390/1280 실측(가로 스크롤·잘림·겹침)은 미검증.
"""
import pathlib, re, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from dist_guard import dist_state  # noqa: E402

class T(unittest.TestCase):
    def test_overflow_guards(self):
        style = (ROOT/'site/static/css/style.css').read_text()
        tool = (ROOT/'site/static/css/tool-pages.css').read_text()
        js = (ROOT/'site/static/js/tool-pages.js').read_text()
        # 긴 도구 제목 칩이 360px 폭을 밀어내지 않게
        self.assertIn('.guide-tool-links li { max-width: 100%; }', style)
        self.assertIn('overflow-wrap: anywhere', style)
        # 칩 가로 스와이프가 페이지로 전파되지 않게 (3종 스크롤러)
        self.assertEqual(style.count('overscroll-behavior-x: contain'), 2)
        self.assertEqual(tool.count('overscroll-behavior-x: contain'), 1)
        # 스크롤스파이가 뷰포트까지 스크롤시키지 않게
        self.assertIn('nav.scrollTo', js)
        self.assertNotIn('a.scrollIntoView', js)
        # 결합 마커 공존
        for m in ('.nh-jump', '.guide-toc ol', '.guide-tool-links a'):
            self.assertIn(m, style)
        self.assertIn('.tc-jump', tool)
        self.assertIn('.tc-answer', tool)

    def test_dist_combined(self):
        dist = ROOT/'dist'
        if dist_state(ROOT) != 'fresh':
            self.skipTest('dist 없음/낡음 — python3 scripts/build.py --clean 후 검증')
        home = (dist/'ko/index.html').read_text()
        self.assertIn('nh-jump', home)
        for aid in ('games', 'tools', 'guides'):
            self.assertIn(f'id="{aid}"', home)
        tool_pages = [p for p in dist.rglob('index.html')
                      if 'data-tool-guides' in p.read_text(errors='ignore')]
        self.assertEqual(len(tool_pages), 15)
        guide_pages = [p for p in dist.rglob('index.html')
                       if 'data-guide-tools' in p.read_text(errors='ignore')]
        self.assertGreaterEqual(len(guide_pages), 1)

if __name__ == '__main__':
    unittest.main()
