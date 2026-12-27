"""183-B 보완: 포켓몬 TOP10 핵심 섹션(nx166) 간헐 CLS 스파이크 차단.

원인 특정(서버 지연 재현, @768x1024 dark): nexa-166-167b.js를 3초 지연하고
scrollY=2200에서 대기하면 defer append된 566px 섹션이 prerender-summary·
우측 레일을 밀어 CLS 0.4867 (187-C 간헐 0.7193과 같은 기전 — 도착 타이밍과
스크롤 위치에 따라 크기만 달라진다). 평소 도착이 빠르면 0.0057 수준이라
간헐로 보였다. 해법은 182-B와 동일: #view-rank 말단 예약 슬롯 + 바로 뒤
파서 블로킹 스크립트가 아래 콘텐츠 파싱 전에 슬롯을 섹션으로 교체.

홈 /ko/ @360·390은 지연 주입(172b·132b·배너 fetch 등 3초)에서도 최대
0.0045로 179-B 예약이 충분해 보강 없음(실측 기록은 이 파일 주석으로 고정).

실행: python3 -m unittest discover -s tests/183b -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class PokemonNx166SlotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("site/extra/pokemon/index.html")
        cls.js = read("site/static/js/nexa-166-167b.js")

    def test_slot_inside_view_rank_before_blocking_script(self):
        slot = '<div data-nx166-slot="pokemon" aria-hidden="true"></div>'
        script = '<script src="{{BASE}}/assets/js/nexa-166-167b.js?v={{BUILD_ID}}"></script>'
        self.assertIn(slot, self.html)
        self.assertIn(script, self.html)
        # 슬롯은 view-rank 안, 스크립트는 슬롯 바로 뒤(파서 블로킹)
        self.assertLess(self.html.index('id="view-rank"'), self.html.index(slot))
        self.assertLess(self.html.index(slot), self.html.index(script))
        self.assertLess(self.html.index(script), self.html.index('id="view-type"'))

    def test_no_defer_mount_at_body_end(self):
        self.assertNotIn(
            '<script src="{{BASE}}/assets/js/nexa-166-167b.js?v={{BUILD_ID}}" defer></script>',
            self.html,
        )
        self.assertEqual(self.html.count("nexa-166-167b.js"), 1)

    def test_mount_replaces_slot_immediately(self):
        self.assertIn('host.querySelector("[data-nx166-slot]")', self.js)
        self.assertIn("slot.parentNode.replaceChild(wrap.firstChild, slot)", self.js)
        self.assertIn('if (document.querySelector("[data-nx166-slot]")) mount();', self.js)
        # 슬롯 없는 tft·arc는 기존 append/DCL 경로 유지
        self.assertIn("else host.appendChild(wrap.firstChild);", self.js)


if __name__ == "__main__":
    unittest.main()
