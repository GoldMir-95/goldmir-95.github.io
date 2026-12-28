"""183-B: 홈 insertBefore 슬롯화 + 포켓몬 간헐 CLS 스파이크 예약 보강.

실측(headless Chromium, 느린4G+CPU4x+스크롤, 다크):
- 홈 ko 신규 @360 0.0035·@390 0.0045·@768 0.0079·@1280 0.0024,
  reopen @390 0.0037, 기존 유저 @390 0.0097 (179-B 예약 수준 유지).
- 포켓몬 @768 dark 5회 0.0057~0.0093 → align-content 교정 후 0.0025.
  187-C 간헐 0.7193은 로컬 미재현. 후보인 저장 상태(최근6+비교3) 채움은
  @768 0.0118 → 조기 마커 예약 후 0.0025, @390 0.0000~0.0058.
- 예약표 어긋남 실측(@340~1280 채움 후 높이): gift 115@390(예약 68),
  rank-rows 1416@390(예약 1130), quick 95@390(예약 65), 헤드 171@390(예약 98).

실행: python3 -m unittest discover -s tests/183b -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class HomeSlotTest(unittest.TestCase):
    def test_build_emits_slot_after_games(self):  # 189-B: #games 뒤로 이동
        build = read("scripts/build.py")
        slot = '<section class="nx172b nx172b-slot" data-nx172b-slot aria-hidden="true"></section>'
        self.assertIn(slot, build)
        self.assertGreater(build.index(slot), build.index('<section class="nh-sec nh-games" id="games">'))

    def test_js_fills_slot_in_place(self):
        js = read("site/static/js/nexa-172b.js")
        self.assertIn('home.querySelector("[data-nx172b-slot]")', js)
        self.assertIn("var section = slot || document.createElement(\"section\");", js)
        # 폴백도 182-B대로 appendChild만 (insertBefore 상단 삽입 CLS 금지)
        self.assertIn("if (!slot) {", js)
        self.assertEqual(js.count("home.insertBefore(section"), 0)
        self.assertIn("home.appendChild(section);", js)
        # 기존 유저 판정 시 빈 슬롯 예약 해제
        self.assertIn("if (slot) slot.remove();", js)
        self.assertIn('document.documentElement.removeAttribute("data-nx172-reserve");', js)

    def test_slot_reservation_replaces_games_margin(self):
        css = read("site/static/css/nexa-172b.css")
        self.assertIn(".nx172b-slot{display:none}", css)
        self.assertIn('html[data-nx172-reserve] .nx172b-slot{display:block;visibility:hidden}', css)
        self.assertNotIn("#games{margin-top:", css)
        # pinned 예약(179-B)은 그대로
        self.assertIn("html[data-nx-pinned-reserve] .nh-home .nh-pinned[hidden]", css)


class PokemonSpikeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("site/extra/pokemon/index.html")

    def test_width_corrected_reservations(self):
        for rule in (
            "@media (max-width:399px){.pk-gift-row:empty{min-height:115px}}",
            "@media (max-width:719px){.pk-gift-row:empty{min-height:94px}}",
            "@media (max-width:399px){#rank-rows:empty{min-height:1416px}}",
            "@media (max-width:369px){#rank-rows:empty{min-height:1551px}}",
            "@media (max-width:559px){#quick-weak:empty{min-height:95px}}",
            "@media (max-width:369px){.pk-cmp-tray:empty{min-height:63px}}",
            "@media (max-width:399px){#view-rank .card-head:has(>#rank-title):not(:has(>.nx141-autocalc)){min-height:171px}}",
            "@media (min-width:961px) and (max-width:1020px){#view-rank .card-head:has(>#rank-title):not(:has(>.nx141-autocalc)){min-height:73px}}",
            # 칩 도착 시 헤드 내부 제목이 위로 튀던 것(0.0057) 차단
            "align-content:flex-start}",
        ):
            self.assertIn(rule, self.html, rule)

    def test_seeded_state_early_marker(self):
        # head 조기 스크립트가 저장 키를 읽어 마커를 심는다
        self.assertIn("localStorage.getItem('nexa:pkm:recent:v1')", self.html)
        self.assertIn("localStorage.getItem('nexa:pkm:cmp:v1')", self.html)
        self.assertIn("setAttribute('data-pk-recent','')", self.html)
        self.assertIn("setAttribute('data-pk-cmp',String(Math.min(c.length,3)))", self.html)
        # [hidden]{display:none!important}(페이지 전역)를 이겨야 예약이 산다
        self.assertIn("html[data-pk-recent] #pk-recent[hidden]{display:flex!important;", self.html)
        self.assertIn("html[data-pk-cmp] .pk-cmp-tray{min-height:353px", self.html)
        self.assertIn('html[data-pk-cmp="3"] .pk-cmp-tray{min-height:379px}', self.html)
        # 첫 렌더에서 마커 해제(사용자가 비운 뒤 빈 예약 잔존 방지)
        self.assertIn("document.documentElement.removeAttribute('data-pk-recent');", self.html)
        self.assertIn("document.documentElement.removeAttribute('data-pk-cmp');", self.html)

    def test_expand_and_rail_pre_ready_reserve(self):
        self.assertIn("html:not(.pk-ready) .rank-expand[hidden]{display:block!important;visibility:hidden}",
                      self.html)
        self.assertIn("html:not(.pk-ready) .nx-rail{visibility:hidden;min-height:1932px}", self.html)
        self.assertIn("@media (max-width:829px){html:not(.pk-ready) .nx-rail{min-height:1675px}}",
                      self.html)
        self.assertIn("document.documentElement.classList.add('pk-ready');", self.html)


if __name__ == "__main__":
    unittest.main()
