"""179-B: 홈 CLS 모바일 예약·루틴 스트립·pinned 예약 + 운영 카드 프리플라이트.

실측 근거(headless Chromium, 스로틀링): 수정 전 /ko/ CLS @360 1.0486·@390 1.0436
(177-B 예약이 >=768px뿐), 기존 유저 @390 0.2804(루틴 스트립 188px + pinned 100px).
실행: python3 -m unittest discover -s tests/179b -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class HomeClsReservationTest(unittest.TestCase):
    def test_mobile_172_reserve_per_lang_width(self):
        # 183-B: #games margin-top 예약을 빌드 슬롯(.nx172b-slot) min-height로 이전.
        # 값은 카드 실측 높이(179-B margin 표에서 붕괴 보정 6px 제거).
        css = read("site/static/css/nexa-172b.css")
        for sel in (
            'html[lang="ko"][data-nx172-reserve="full"] .nx172b-slot{min-height:883px}',
            'html[lang="ko"][data-nx172-reserve="full"] .nx172b-slot{min-height:902px}',
            'html[lang="en"][data-nx172-reserve="full"] .nx172b-slot{min-height:925px}',
            'html[lang="zh-Hant"][data-nx172-reserve="full"] .nx172b-slot{min-height:827px}',
            'html[data-nx172-reserve="reopen"] .nx172b-slot{min-height:44px}',
            # 데스크톱 카드 실측 552px
            'html[data-nx172-reserve="full"] .nx172b-slot{min-height:552px}',
            # 마커 없으면 슬롯 자체가 사라져 기존 유저 빈 공간 없음
            '.nx172b-slot{display:none}',
        ):
            self.assertIn(sel, css)
        # 구 margin 예약 잔존 금지(슬롯과 이중 예약 방지)
        self.assertNotIn('#games{margin-top:', css)

    def test_pinned_reserve_marker_and_css(self):
        base = read("site/templates/base.html")
        # favs 마커는 기존 유저 조기 return보다 먼저 심어야 한다
        self.assertLess(base.index("data-nx-pinned-reserve"),
                        base.index("if(!st&&fc>=1&&vc>=3)return;"))
        css = read("site/static/css/nexa-172b.css")
        self.assertIn(
            'html[data-nx-pinned-reserve] .nh-home .nh-pinned[hidden]{display:block!important;visibility:hidden;min-height:100px}',
            css)
        self.assertIn(
            'html[data-nx-pinned-reserve] .nh-home .nh-pinned[hidden]{min-height:104px}',
            css)

    def test_routine_strip_fixed_height_and_reserve(self):
        css = read("site/static/css/nexa-132b.css")
        self.assertIn(".nx138-routine{display:flex;flex-wrap:nowrap;overflow-x:auto;", css)
        self.assertIn("height:44px", css)
        self.assertIn(
            ".nh-home:not(:has(>.nx138-routine)):not(.nx138-nostrip)>.nh-jump{padding-bottom:60px}",
            css)
        js = read("site/static/js/nexa-132b.js")
        # 배너 없음/ fetch 실패 시 예약 해제
        self.assertEqual(js.count('home.classList.add("nx138-nostrip")'), 2)


class OpsPreflightTest(unittest.TestCase):
    def test_preflight_not_rendered_publicly(self):
        # 184-B: 프리플라이트 체크리스트는 공개 화면에서 제거됐다.
        js = read("site/static/js/nexa-168-169b.js")
        self.assertNotIn("PREFLIGHT_ITEMS", js)
        self.assertNotIn("프리플라이트", js)


if __name__ == "__main__":
    unittest.main()
