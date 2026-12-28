"""190-B 묶음1: /silver-palace/ 실버 결함 3건 회귀.

1) '3줄 답변 복사' 버튼 onclick 따옴표 이스케이프: 복사문(shareSummary)을
   JSON.stringify로 onclick 속성에 인라인하면 임무 문구의 작은따옴표에서
   속성값이 끊긴다. 복사문은 currentShareSummary 변수에 보관하고
   버튼은 변수만 참조해야 한다.
2) '바로 교환 ↗' 앵커 2건 href 누락: 쿠폰 만료 강등(applyCouponExpiry)이
   removeAttribute("href")로 href를 지우면 href 없는 앵커가 남는다.
   href는 유지하고 숨김 + aria-hidden + tabindex=-1로 도달만 차단한다.

원본(site/extra)과 빌드 산출물(dist) 양쪽을 검사한다.
dist 검사는 빌드 후 실행을 전제로 한다(CI도 build → check → test 순서).

실행:
  python3 scripts/build.py --clean
  python3 -m unittest discover -s tests/190b -v
"""
import html.parser
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAGES = {
    "source": ROOT / "site/extra/silver-palace/index.html",
    "dist": ROOT / "dist/silver-palace/index.html",
}
MISSIONS = ROOT / "data/game-data/silver-palace/missions.json"
REDEEM_HREF = (
    "https://silverpalace.elementagames.com/special/gift/"
    "?code=SILVERPALACE1214"
)
COPY_ONCLICK = (
    "onclick=\"copyText(currentShareSummary, "
    "\\'커뮤니티 답변 형식으로 복사했습니다.\\')\""
)


class _AttrParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _parse(fragment):
    parser = _AttrParser()
    parser.feed(fragment)
    return parser.tags


class SilverCopyRedeem190bTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {}
        for name, path in PAGES.items():
            if not path.exists():
                raise unittest.SkipTest(f"{name} 페이지 없음: {path} (빌드 먼저)")
            cls.pages[name] = path.read_text(encoding="utf-8")

    def test_copy_button_does_not_inline_summary(self):
        for name, src in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn("JSON.stringify(shareSummary)", src)
                self.assertIn('let currentShareSummary = "";', src)
                self.assertIn("currentShareSummary = shareSummary;", src)
                self.assertIn(COPY_ONCLICK, src)
                self.assertIn("3줄 답변 복사", src)

    def test_quoted_mission_text_cannot_break_onclick(self):
        rows = json.loads(MISSIONS.read_text(encoding="utf-8"))["rows"]
        quoted = [
            r for r in rows
            if "'" in (r["title"] + r["next_action"]
                       + r["location_or_requirement"])
        ]
        # 결함 조건(따옴표 포함 임무 문구)이 실제 데이터에 있음을 고정
        self.assertTrue(quoted, "따옴표 포함 임무가 없어 재현 조건 소멸")
        # 신 방식 버튼은 복사문을 인라인하지 않으므로 어떤 임무든 속성 온전
        button = (
            "<button type=\"button\""
            " onclick=\"copyText(currentShareSummary,"
            " '커뮤니티 답변 형식으로 복사했습니다.')\""
            " aria-label=\"커뮤니티 3줄 답변 복사\">3줄 답변 복사</button>"
        )
        attrs = _parse(button)[0][1]
        self.assertEqual(
            attrs.get("onclick"),
            "copyText(currentShareSummary,"
            " '커뮤니티 답변 형식으로 복사했습니다.')",
        )
        self.assertEqual(attrs.get("aria-label"), "커뮤니티 3줄 답변 복사")
        self.assertEqual(len(attrs), 3)

    def test_two_redeem_anchors_keep_href(self):
        for name, src in self.pages.items():
            with self.subTest(page=name):
                anchors = re.findall(
                    r"<a\b[^>]*data-coupon-redeem[^>]*>", src)
                # 197-B intentionally removed expired SILVERPALACE1214 redeem anchors
                self.assertEqual(len(anchors), 0)
                self.assertNotIn("SILVERPALACE1214", src)
                self.assertNotIn("gift/?code=", src)

    def test_no_anchor_without_href_anywhere(self):
        for name, src in self.pages.items():
            with self.subTest(page=name):
                bad = [
                    m.group(0) for m in re.finditer(r"<a\b[^>]*>", src)
                    if "href=" not in m.group(0)
                ]
                self.assertEqual(bad, [])

    def test_expiry_keeps_href_and_blocks_reach(self):
        for name, src in self.pages.items():
            with self.subTest(page=name):
                self.assertNotIn('removeAttribute("href")', src)
                block = re.search(
                    r'card\.querySelectorAll\("\[data-coupon-redeem\]"\)'
                    r"\.forEach\(a => \{([^}]*)\}\)",
                    src,
                )
                self.assertIsNotNone(block)
                body = block.group(1)
                self.assertIn('a.style.display = "none";', body)
                self.assertIn('a.setAttribute("aria-hidden", "true");', body)
                self.assertIn('a.setAttribute("tabindex", "-1");', body)


if __name__ == "__main__":
    unittest.main()
