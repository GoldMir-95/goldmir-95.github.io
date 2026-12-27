"""188-B 묶음3: /silver-palace/ @360 간헐 CLS 0.1127 차단 회귀.

원인: #roster-grid가 HTML에서 비어 있고 본문 끝 인라인 스크립트
(renderSquad→renderRoster)가 채운다. 채워지기 전에 첫 페인트가 나가면
아래 DETAILS.nx-intro-more와 ASIDE.nx-rail이 그리드 높이만큼 밀린다.
해법은 arc-raiders #wrows(181-B)와 같은 :empty 예약 높이 — 채워진 뒤에는
적용되지 않아 필터로 카드가 줄어도 빈 공간이 남지 않는다.

예약값은 캐릭터 20명·최종 스타일(nexa-chrome.css ≤520px 카드
padding-bottom:38px 포함) 기준 헤드리스 실측 gridH의 올림 단계값이다.
실측 gridH: @320 3461.8 · @350 2388.1 · @360 2338.1 · @375 2263.5 ·
@390 2106.4 · @400 2060.7 · @420 2015.1 · @480 2015.1 · @560 1935.1 ·
@600 1674.4 · @640 1351.3 · @768 1407.3 · @900 1002.0 · @1040 799.4 ·
@1100 1407.3 · @1280 1002.0. 로스터 인원·카드 높이가 바뀌면 재실측할 것.

실행: python3 -m unittest discover -s tests/188b -v
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = ROOT / "site/extra/silver-palace/index.html"

# (max-width 또는 None=기본, 예약 min-height px) — CSS 등장 순서 그대로
EXPECTED = [
    (None, 1003),
    (1167, 1408),
    (1040, 800),
    (1004, 1003),
    (811, 1408),
    (640, 1352),
    (606, 1675),
    (589, 1878),
    (565, 1936),
    (520, 2016),
    (414, 2045),
    (404, 2061),
    (399, 2107),
    (389, 2264),
    (369, 2339),
    (359, 2389),
    (349, 3462),
]

# 폭 → 실측 gridH 올림 (예약이 이 값과 같아야 채움 전후 아래 콘텐츠가 안 밀린다)
MEASURED = {
    320: 3462, 350: 2389, 360: 2339, 375: 2264, 390: 2107, 400: 2061,
    420: 2016, 480: 2016, 560: 1936, 600: 1675, 640: 1352, 768: 1408,
    900: 1003, 1040: 800, 1100: 1408, 1280: 1003,
}


def reserve_rules(html):
    """(max-width|None, px) 목록을 CSS 등장 순서로 파싱한다."""
    rules = []
    pattern = re.compile(
        r"(?:@media \(max-width: (\d+)px\) \{ )?"
        r"#roster-grid:empty \{ min-height: (\d+)px; \}"
    )
    for m in pattern.finditer(html):
        rules.append((int(m.group(1)) if m.group(1) else None, int(m.group(2))))
    return rules


def reserve_at(rules, width):
    value = None
    for max_width, px in rules:
        if max_width is None or width <= max_width:
            value = px
    return value


class SilverRosterClsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = HTML.read_text(encoding="utf-8")
        cls.rules = reserve_rules(cls.html)

    def test_reserve_table_exact_and_descending(self):
        self.assertEqual(self.rules, EXPECTED)
        widths = [w for w, _ in self.rules if w is not None]
        self.assertEqual(widths, sorted(widths, reverse=True))

    def test_reserve_matches_measured_grid_height(self):
        for width, expected in MEASURED.items():
            with self.subTest(width=width):
                self.assertEqual(reserve_at(self.rules, width), expected)

    def test_360_reserve_covers_measured_2338(self):
        # 간헐 CLS 0.1127이 보고된 폭 — 예약이 실측 2338.1px를 덮어야 한다
        self.assertGreaterEqual(reserve_at(self.rules, 360), 2339)

    def test_only_empty_state_reserves_height(self):
        # 무조건 min-height면 필터로 카드가 줄 때 빈 공간이 남는다
        for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", self.html):
            if "#roster-grid" in selector and "min-height" in body:
                self.assertIn(":empty", selector, selector.strip())

    def test_grid_starts_empty_before_details_and_rail(self):
        grid = '<div id="roster-grid" class="db-grid"></div>'
        self.assertIn(grid, self.html)
        self.assertLess(self.html.index(grid),
                        self.html.index('<details class="nx-intro-more">',
                                        self.html.index(grid)))
        self.assertLess(self.html.index(grid),
                        self.html.index('<aside class="nx-rail"'))

    def test_roster_count_still_20(self):
        # 인원이 바뀌면 예약 높이가 어긋나므로 재실측을 강제한다
        data = json.loads(
            (ROOT / "data/game-data/silver-palace/characters.json")
            .read_text(encoding="utf-8"))
        self.assertEqual(len(data["roster"]), 20)


if __name__ == "__main__":
    unittest.main()
