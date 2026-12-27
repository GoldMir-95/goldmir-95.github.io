"""177-B 묶음1: PR #322 잔여 HOLD(5개 경로 CLS · ananta og:image:alt) 해소 회귀 테스트.

173~174-B는 CLS 예약도 ananta og도 건드리지 않아 HOLD가 남아 있었다
(신선도 배지는 position:absolute라 시프트를 만들지 않지만, 기존 시프트도 없애지 못한다).
실측 근거·수치는 docs/177b-bundle1-hold.md.

실행: python3 -m unittest discover -s tests/177b -v
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class ClsReservationTest(unittest.TestCase):
    def test_164_card_no_reservation_after_appendchild(self):
        # 188-B: 182-B에서 마운트가 #main appendChild(맨 아래)로 바뀌어
        # 177-B 예약이 주입 순간 풀리며 오히려 시프트를 만들었다
        # (실측 @1280 lol 0.1497·tft 0.167). 예약은 없어야 한다.
        css = read("site/static/css/nexa-164-165b.css")
        for sel in (
            'html[data-nxs-game="lol"] #main:not(:has(>.nx164)) #view-mayhem{margin-top:533px}',
            'html[data-nxs-game="tft"] #main:not(:has(>.nx164)) #view-decks{margin-top:278px}',
            'html[data-nxs-game="silver-palace"] #main:not(:has(>.nx164)) .lineup{margin-top:543px}',
        ):
            self.assertNotIn(sel, css)
        self.assertNotIn(":not(:has(>.nx164))", css)
        # 전제: 카드는 여전히 #main 맨 아래에 붙는다(위 콘텐츠를 밀지 않음)
        js = read("site/static/js/nexa-164-165b.js")
        self.assertIn("main.appendChild(wrap)", js)

    def test_172_home_reservation_gated_by_early_marker(self):
        css = read("site/static/css/nexa-172b.css")
        # 183-B에서 #games margin 예약 → 빌드 슬롯 min-height로 전환됐다
        self.assertIn(
            'html[data-nx172-reserve="full"] .nx172b-slot{min-height:552px}',
            css,
        )
        self.assertIn(
            'html[data-nx172-reserve="reopen"] .nx172b-slot{min-height:44px}',
            css,
        )
        base = read("site/templates/base.html")
        # 조기 스크립트는 172 CSS보다 앞에 있고, 172b.js와 같은 키·판정을 쓴다
        self.assertLess(base.index("data-nx172-reserve"), base.index("nexa-172b.css"))
        for token in (
            "nexa:172b-checklist:v1",
            "nexa:favs:v1",
            "nexa:visited:v1",
            "fc>=1&&vc>=3",
            'st&&st.dismissed?"reopen":"full"',
        ):
            self.assertIn(token, base)

    def test_starrail_hero_side_fixed(self):
        html = read("site/extra/starrail/index.html")
        self.assertIn(
            "@media (min-width: 881px) { .sr-hero-side { width: 372px; min-height: 598px; } }",
            html,
        )

    def test_arc_reservations(self):
        html = read("site/extra/arc-raiders/index.html")
        self.assertIn(".arc-quickbar { min-height: 80px; }", html)
        self.assertIn("#owned-strip { min-height: 51px; }", html)
        self.assertIn("html { scrollbar-gutter: stable; }", html)
        # 빈 비교 트레이는 처음부터 is-empty — JS가 붙이며 높이가 붕괴하지 않는다
        self.assertIn('<div class="cmp-tray is-empty" id="cmp-tray">', html)

    def test_173_badge_stays_absolute(self):
        # 173~174-B 배지는 흐름 밖에 있어 CLS를 만들지 않는다(해소책은 아니었다)
        css = read("site/static/css/nexa-173-174b.css")
        self.assertIn(".nx173-fresh{position:absolute", css)


class AnantaOgTest(unittest.TestCase):
    def test_extra_source_has_og_image_alt(self):
        html = read("site/extra/ananta/index.html")
        self.assertIn('<meta property="og:image" content="{{ORIGIN}}{{BASE}}/assets/img/og.png">', html)
        self.assertIn('<meta property="og:image:alt" content="ANANTA(무한대) 허브 | NEXA">', html)
        self.assertIn('<meta name="twitter:image:alt" content="ANANTA(무한대) 허브 | NEXA">', html)

    def test_dist_ananta_has_og_image_alt(self):
        for rel in ("dist/ananta/index.html", "dist/ko/ananta/index.html"):
            path = ROOT / rel
            if not path.exists():
                self.skipTest(f"{rel} 없음 — 먼저 scripts/build.py --clean")
            self.assertIn('property="og:image:alt" content="', path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
