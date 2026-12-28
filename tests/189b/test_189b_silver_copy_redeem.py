"""189-B 묶음1: /silver-palace/ 결함 2건(PR #337 189-C 발견) 회귀.

1) '3줄 답변 복사' 버튼: 복사문(shareSummary)을 JSON.stringify로 onclick
   속성에 인라인하면, 임무 문구에 작은따옴표가 있는 경우
   (missions.json: constabulary-safe·all-becomes-clear의 next_action)
   속성값이 중간에서 끊겨 onclick·aria-label이 깨진다.
   → 복사문은 currentShareSummary 변수에 보관하고 버튼은 변수만 참조.
2) '바로 교환 ↗' 앵커 2건: 쿠폰 만료 강등(applyCouponExpiry)이
   removeAttribute("href")로 href를 지워 href 없는 앵커가 남았다.
   → href는 유지하고 숨김 + aria-hidden + tabindex=-1로 도달만 차단.

실행: python3 -m unittest discover -s tests/189b -v
"""
import html.parser
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
HTML = ROOT / "site/extra/silver-palace/index.html"
MISSIONS = ROOT / "data/game-data/silver-palace/missions.json"


class _AttrParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def _parse(fragment):
    p = _AttrParser()
    p.feed(fragment)
    return p.tags


class CopyButtonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = HTML.read_text(encoding="utf-8")

    def test_no_inline_summary_in_onclick(self):
        self.assertNotIn("JSON.stringify(shareSummary)", self.src)
        self.assertIn('let currentShareSummary = "";', self.src)
        self.assertIn("currentShareSummary = shareSummary;", self.src)
        self.assertIn(
            "onclick=\"copyText(currentShareSummary, "
            "\\'커뮤니티 답변 형식으로 복사했습니다.\\')\"",
            self.src,
        )

    def test_quote_in_mission_text_breaks_old_markup_only(self):
        rows = json.loads(MISSIONS.read_text(encoding="utf-8"))["rows"]
        quoted = [
            r for r in rows
            if "'" in (r["title"] + r["next_action"] + r["location_or_requirement"])
        ]
        # 결함 조건(따옴표 포함 임무 문구)이 실제 데이터에 존재함을 고정
        self.assertTrue(quoted, "따옴표 포함 임무가 없어 재현 조건 소멸")
        m = quoted[0]
        summary = (
            "[실버 팰리스] " + m["title"]
            + "\n▶ 다음 행동: " + m["next_action"]
            + "\n▶ 위치: " + m["location_or_requirement"]
            + "\n▶ 바로보기: https://example.invalid/missions/" + m["slug"] + "/"
        )
        # 구 방식: JSON 문자열을 작은따옴표 속성값에 인라인 → 속성 깨짐
        old = (
            "<button type=\"button\" onclick='copyText("
            + json.dumps(summary, ensure_ascii=False)
            + ", \"커뮤니티 답변 형식으로 복사했습니다.\")'"
            " aria-label=\"커뮤니티 3줄 답변 복사\">3줄 답변 복사</button>"
        )
        old_attrs = _parse(old)[0][1]
        # onclick이 첫 작은따옴표에서 잘리고 나머지가 가짜 속성으로 흘러나온다
        self.assertNotIn(
            "커뮤니티 답변 형식으로 복사했습니다", old_attrs.get("onclick", ""),
            "구 방식이 깨지지 않으면 이 테스트의 전제가 틀린 것",
        )
        self.assertGreater(len(old_attrs), 3)
        # 신 방식: 변수 참조만 → 따옴표 유무와 무관하게 속성 온전
        new = (
            "<button type=\"button\""
            " onclick=\"copyText(currentShareSummary, '커뮤니티 답변 형식으로 복사했습니다.')\""
            " aria-label=\"커뮤니티 3줄 답변 복사\">3줄 답변 복사</button>"
        )
        new_attrs = _parse(new)[0][1]
        self.assertEqual(new_attrs.get("aria-label"), "커뮤니티 3줄 답변 복사")
        self.assertEqual(
            new_attrs.get("onclick"),
            "copyText(currentShareSummary, '커뮤니티 답변 형식으로 복사했습니다.')",
        )


class RedeemAnchorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = HTML.read_text(encoding="utf-8")

    def test_static_redeem_anchors_have_href(self):
        anchors = re.findall(r"<a\b[^>]*data-coupon-redeem[^>]*>", self.src)
        # 197-B intentionally removed expired SILVERPALACE1214 redeem anchors
        self.assertEqual(len(anchors), 0)
        self.assertNotIn("SILVERPALACE1214", self.src)
        self.assertNotIn("gift/?code=", self.src)

    def test_no_anchor_without_href_anywhere(self):
        bad = [
            m.group(0) for m in re.finditer(r"<a\b[^>]*>", self.src)
            if "href=" not in m.group(0)
        ]
        self.assertEqual(bad, [])

    def test_expiry_keeps_href_and_blocks_reach(self):
        self.assertNotIn('removeAttribute("href")', self.src)
        block = re.search(
            r'card\.querySelectorAll\("\[data-coupon-redeem\]"\)\.forEach\(a => \{([^}]*)\}\)',
            self.src,
        )
        self.assertIsNotNone(block)
        body = block.group(1)
        self.assertIn('a.style.display = "none";', body)
        self.assertIn('a.setAttribute("aria-hidden", "true");', body)
        self.assertIn('a.setAttribute("tabindex", "-1");', body)


if __name__ == "__main__":
    unittest.main()
