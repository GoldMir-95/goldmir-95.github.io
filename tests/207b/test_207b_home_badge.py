"""207-B 묶음 A: 홈 게임 카드 'N일 전 갱신' 배지↔기능 칩 겹침 수리 회귀 테스트.

재현 근거(수정 전):
  · 배지 .nx173-fresh 는 JS(nexa-173-174b.js)가 [data-updated] 카드에
    appendChild 하고 CSS 로 position:absolute;right:10px;bottom:10px
    (min-height:24px) — 카드 하단에서 10~34px 띠를 차지한다.
  · 홈 카드 .nh-card 는 padding:0 0 9px 이고 마지막 줄이 기능 칩
    .nh-chips(칩 높이 약 24px)라 칩 줄이 하단 9~33px 띠에 있다.
  · 두 띠가 겹치므로 칩이 오른쪽까지 차는 카드에서 배지가 칩·+N 을 가린다.

수리: 홈 카드에서만 배지를 커버 우상단(top:7px)으로 이동한다.
좌상단은 즐겨찾기 ★(44x44px)가 점유하므로 max-width 로 ★ 영역 침범도 막는다.

실행: python3 -m pytest tests/207b/test_207b_home_badge.py -q
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BADGE_CSS = (ROOT / "site/static/css/nexa-173-174b.css").read_text(encoding="utf-8")
HOME_CSS = (ROOT / "site/static/css/nexa-home-dark.css").read_text(encoding="utf-8")
BADGE_JS = (ROOT / "site/static/js/nexa-173-174b.js").read_text(encoding="utf-8")


def rule_body(css, selector):
    """selector{...} 본문을 반환(없으면 None). 주석은 제거하고 찾는다."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return m.group(1) if m else None


def decl(body, prop):
    m = re.search(r"(?:^|;)\s*" + re.escape(prop) + r"\s*:\s*([^;]+)", body or "")
    return m.group(1).strip() if m else None


class HomeBadgeOverlapTest(unittest.TestCase):
    def test_badge_is_appended_to_updated_cards(self):
        # 마크업 계약: 배지는 [data-updated] 카드의 직계 자식으로 붙는다.
        self.assertIn('querySelectorAll("[data-updated]")', BADGE_JS)
        self.assertIn('badge.className = "nx173-fresh is-" + f.level', BADGE_JS)
        self.assertIn("card.appendChild(badge)", BADGE_JS)

    def test_generic_badge_stays_bottom_right_for_other_cards(self):
        # 홈 외 카드(.game-card 등) 동작은 바꾸지 않는다.
        body = rule_body(BADGE_CSS, ".nx173-fresh")
        self.assertIsNotNone(body)
        self.assertEqual(decl(body, "position"), "absolute")
        self.assertEqual(decl(body, "bottom"), "10px")
        self.assertEqual(decl(body, "right"), "10px")

    def test_home_badge_moves_to_cover_top_right(self):
        body = rule_body(BADGE_CSS, ".nh-card>.nx173-fresh")
        self.assertIsNotNone(body, "홈 카드 전용 배지 규칙이 없음")
        self.assertEqual(decl(body, "top"), "7px")
        self.assertEqual(decl(body, "right"), "7px")
        # bottom 을 풀어야 칩 줄(하단 띠)과 세로로 분리된다.
        self.assertEqual(decl(body, "bottom"), "auto")

    def test_home_rule_beats_mobile_generic_rule(self):
        # 520px 이하 generic 규칙(.nx173-fresh{right:8px;bottom:8px})이
        # 홈 규칙을 덮지 못하도록 클래스 특이도가 더 높아야 한다.
        mobile = re.search(
            r"@media \(max-width:520px\)\{(\.nx173-fresh)\{([^}]*)\}\}", BADGE_CSS)
        self.assertIsNotNone(mobile)
        self.assertIn("bottom:8px", mobile.group(2))
        home_classes = ".nh-card>.nx173-fresh".count(".")
        generic_classes = mobile.group(1).count(".")
        self.assertGreater(home_classes, generic_classes)

    def test_badge_cannot_reach_favorite_star(self):
        # 좌상단 ★ 는 44x44px(top:0;left:0). 배지 max-width 가
        # 카드 폭-56px 이고 right:7px 이므로 배지 왼쪽 끝은 최소 49px 지점.
        fav = rule_body(HOME_CSS, ".nh-card .game-fav")
        self.assertIsNotNone(fav)
        self.assertEqual(decl(fav, "width"), "44px")
        self.assertEqual(decl(fav, "left"), "0")
        body = rule_body(BADGE_CSS, ".nh-card>.nx173-fresh")
        self.assertEqual(decl(body, "max-width"), "calc(100% - 56px)")
        self.assertEqual(decl(body, "overflow"), "hidden")
        self.assertEqual(decl(body, "text-overflow"), "ellipsis")
        self.assertGreaterEqual(56 - 7, 44)  # 배지 좌측 최소 위치 >= ★ 폭

    def test_geometry_desktop_and_mobile(self):
        # 칩 줄 띠(하단 기준)와 배지 띠(상단 기준)가 겹치지 않음을 수치로 확인.
        # .nh-grid > .nh-card 같은 부분 규칙이 먼저 잡히므로 padding 있는 본문을 찾는다.
        bodies = re.findall(r"\.nh-card\s*\{([^}]*)\}",
                            re.sub(r"/\*.*?\*/", "", HOME_CSS, flags=re.S))
        paddings = [decl(b, "padding") for b in bodies]
        self.assertIn("0 0 9px", paddings)
        # 1280: 4열, 390: 2열(gap 8px, wrap 100%-16px) — 어느 폭에서도
        # 배지는 top:7px+높이 24px 로 커버(16:9) 안에 있고 칩 줄은 맨 아래다.
        for card_w in (290, (390 - 16 - 8) / 2):
            cover_h = card_w * 9 / 16
            self.assertLess(7 + 24, cover_h)  # 배지가 커버를 벗어나지 않음
            badge_max_w = card_w - 56
            self.assertGreater(badge_max_w, 0)
            # 배지 왼쪽 끝(최악) = 49px 로 ★(0~44px)와 겹치지 않음
            self.assertGreaterEqual(card_w - 7 - badge_max_w, 44)


if __name__ == "__main__":
    unittest.main()
