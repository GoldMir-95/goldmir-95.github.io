"""108-B: 도구↔가이드↔허브 상호 연결 + 결과 카드 가독성 검증.

- data/tool-pages.json guides 선언이 실재 가이드를 가리키는지
- dist 빌드 산출물: 도구 15종 전부 가이드 카드, 매핑 가이드에 도구 카드
- 결과 요약 카드 CSS 마커
dist 가 없으면 산출물 검사는 SKIP (빌드 후 재실행 시 검증).
"""
import json, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
from dist_guard import dist_state  # noqa: E402

class T(unittest.TestCase):
    def test_mapping_valid(self):
        tools = json.loads((ROOT/'data/tool-pages.json').read_text())['tools']
        self.assertEqual(len(tools), 15)
        guide_slugs = {p.stem for p in (ROOT/'data/guides').glob('*.json')}
        mapped = [t for t in tools if t.get('guides')]
        self.assertGreaterEqual(len(mapped), 5)
        for t in mapped:
            for g in t['guides']:
                self.assertIn(g, guide_slugs, f"{t['id']} -> {g}")

    def test_css_readability(self):
        css = (ROOT/'site/static/css/tool-pages.css').read_text()
        self.assertIn('tabular-nums', css)
        self.assertIn('word-break: keep-all', css)
        style = (ROOT/'site/static/css/style.css').read_text()
        self.assertIn('.guide-tool-links a', style)
        self.assertIn('min-height: 44px', style)

    def test_dist_links(self):
        dist = ROOT/'dist'
        if dist_state(ROOT) != 'fresh':
            self.skipTest('dist 없음/낡음 — python3 scripts/build.py --clean 후 검증')
        tools = json.loads((ROOT/'data/tool-pages.json').read_text())['tools']
        for t in tools:
            page = dist/t['hub']/t['slug']/'index.html'
            self.assertTrue(page.exists(), str(page))
            html = page.read_text()
            self.assertIn('data-tool-guides="1"', html, t['id'])
            self.assertIn('data-tool-hub-cta="1"', html, t['id'])
            for g in t.get('guides') or []:
                self.assertIn(f'/guides/{g}/', html, f"{t['id']}->{g}")
        # 역방향: 매핑된 가이드 페이지에 도구 카드
        checked = 0
        for t in tools:
            for g in t.get('guides') or []:
                for cand in [dist/'ko'/'guides'/g/'index.html']:
                    html = cand.read_text()
                    self.assertIn('data-guide-tools="1"', html, g)
                    self.assertIn(f"/{t['hub']}/{t['slug']}/", html, f"{g}->{t['id']}")
                    checked += 1
        self.assertGreater(checked, 0)

if __name__ == '__main__':
    unittest.main()
