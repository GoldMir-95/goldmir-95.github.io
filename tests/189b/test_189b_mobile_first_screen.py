"""189-B 묶음2: 모바일 390px 첫화면 압축 (PR #337 발견).

- /ko/ 신규 유저: 172 온보딩 슬롯(예약 883px@390)이 #games 앞이라 h1 774px·
  첫 카드 1032px. 슬롯을 #games 뒤로 이동 — 예약 min-height·JS 제자리 채움은
  그대로라 CLS 무변화, h1/첫 카드가 슬롯 높이만큼 위로 온다.
- /lol/: 140-B flex order로 3택 비교기 전체가 챔피언 선택 앞이라 #champ-q
  1254px. 모바일(<=768px)에서만 champ-pick/cmp-card order 스왑.
  데스크톱 비교기 우선은 유지.

실행: python3 -m unittest discover -s tests/189b -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class HomeFirstScreenTest(unittest.TestCase):
    def test_slot_after_games_before_tools(self):
        build = read("scripts/build.py")
        slot = '<section class="nx172b nx172b-slot" data-nx172b-slot aria-hidden="true"></section>'
        self.assertEqual(build.count(slot), 1)
        self.assertGreater(build.index(slot),
                           build.index('<section class="nh-sec nh-games" id="games">'))
        self.assertLess(build.index(slot), build.index("{self.hub_tools_teaser(lang)}"))

    def test_reserve_unchanged_no_cls(self):
        css = read("site/static/css/nexa-172b.css")
        # 예약표 그대로 (이동만으로 CLS 방지 유지)
        self.assertIn('html[lang="ko"][data-nx172-reserve="full"] .nx172b-slot{min-height:883px}', css)
        self.assertIn(".nx172b-slot{display:none}", css)
        js = read("site/static/js/nexa-172b.js")
        self.assertIn('home.querySelector("[data-nx172b-slot]")', js)
        self.assertEqual(js.count("home.insertBefore(section"), 0)

    def test_step_text_no_longer_says_below(self):
        js = read("site/static/js/nexa-172b.js")
        for stale in ("아래 게임 목록", "list below", "下方遊戲列表"):
            self.assertNotIn(stale, js)


class LolFirstScreenTest(unittest.TestCase):
    def test_mobile_champ_pick_before_compare(self):
        h = read("site/extra/lol/index.html")
        # 데스크톱 140-B 유지
        self.assertIn("#view-mayhem>.cmp-card{order:1}", h)
        self.assertIn("#view-mayhem>.champ-pick{order:3}", h)
        # 모바일 스왑은 768px 블록 안에만
        mobile = h.split("189-B 모바일 첫화면")[1].split("}")[0:3]
        block = "}".join(mobile)
        self.assertIn("#view-mayhem>.champ-pick{order:1}", block)
        self.assertIn("#view-mayhem>.cmp-card{order:3}", block)
        self.assertEqual(h.count("#view-mayhem>.champ-pick{order:1}"), 1)
        # DOM 순서·id 무변화 (앵커/JS 영향 없음)
        self.assertLess(h.index('id="champ-q"'), h.index('data-component="LolAugmentCompare"'))


if __name__ == "__main__":
    unittest.main()
