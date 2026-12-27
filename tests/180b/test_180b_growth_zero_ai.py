"""180-B: 운영 화면 AI 티·내부 KPI/수익화·경쟁 브랜드 전면 표기 0건 + 0건 검색 대안.

실행: python3 -m unittest discover -s tests/180b -v
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8", errors="ignore")


def site_files():
    for p in sorted((ROOT / "site").rglob("*")):
        if p.suffix in (".html", ".js") and "icons" not in p.name and "images" not in p.name:
            yield p


def strip_comments(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(l for l in text.splitlines() if not l.strip().startswith("//"))


class ForbiddenWordingTest(unittest.TestCase):
    def test_no_editorial_jargon(self):
        bad = ["편집 추천", "편집 평가", "편집 티어", "편집 카운터", "편집 점수",
               "편집 판단", "NEXA 편집", "에디터 추천", "에디터 평가"]
        targets = list(site_files()) + [
            ROOT / "scripts/tool_content.py", ROOT / "data/tool-pages.json",
            *sorted((ROOT / "data/guides").glob("*.json")),
            *sorted((ROOT / "data/lol").glob("*.json")),
            ROOT / "docs/099a-next-seo-data.md", ROOT / "docs/100a-next-seo-data.md",
        ]
        for p in targets:
            text = p.read_text(encoding="utf-8", errors="ignore")
            for word in bad:
                self.assertFalse(word in text, f"{p.relative_to(ROOT)}: {word}")

    def test_no_internal_kpi_or_monetization_visible(self):
        bad = ["수익화", "KPI", "전환율", "리텐션", "그로스 해킹", "퍼널",
               "DAU", "MAU", "월매출", "쿠팡 파트너스", "제휴 수익", "광고 수익",
               "로컬 색인", "검색 API 결과", "API 연결 실패", "동기화 상태",
               "부모 판단", "posEstimated=true"]
        for p in site_files():
            text = strip_comments(p.read_text(encoding="utf-8", errors="ignore"))
            for word in bad:
                self.assertFalse(word in text, f"{p.relative_to(ROOT)}: {word}")

    def test_no_competitor_brand_front(self):
        # 작은 출처 링크(href/src)만 허용, 브랜드명 전면 표기는 금지
        for p in site_files():
            text = strip_comments(p.read_text(encoding="utf-8", errors="ignore"))
            for brand in ["OP.GG", "TFT Analytics", "MetaSRC",
                          "MetaTFT", "arcraidershub"]:
                self.assertFalse(brand in text, f"{p.relative_to(ROOT)}: {brand}")
            self.assertFalse(re.search(r"(?<![A-Za-z])PS순", text), f"{p.relative_to(ROOT)}: PS순")
            for m in re.finditer(r"(op\.gg|lol\.ps|jeungba\.gg|lolchess\.gg)", text):
                before = text[max(0, m.start() - 30):m.start()]
                self.assertRegex(before, r'((href|src|url)["\']?\s*[:=]\s*["\']|[\[,]\s*["\'])https://$',
                                 f"{p.relative_to(ROOT)}: {m.group(0)} 출처 링크 아님")

    def test_honesty_labels_kept(self):
        lol = read("site/extra/lol/index.html")
        self.assertIn("NEXA 추천", lol)
        self.assertTrue("실경기 표본 없음" in lol or "공식 승률이 아닙니다" in lol)
        self.assertIn("NEXA 평가", read("site/extra/sts2/index.html"))


class ZeroResultTest(unittest.TestCase):
    def test_main_search_alternatives(self):
        js = read("site/static/js/search.js")
        self.assertIn("function suggest(", js)          # 비슷한 항목 제안
        self.assertIn("emptyCtas", js)                   # 인기 도구 CTA
        self.assertIn("data-search-chip", js)            # 제안 칩 클릭 재검색

    def test_game_filter_zero_result_clear_button(self):
        js = read("site/static/js/nexa-175-176b.js")
        self.assertIn("data-nx175-clear", js)
        self.assertIn("모든 게임에서 다시 찾기", js)
        self.assertIn('select.value = ""; run()', js)

    def test_hub_empty_hints(self):
        for rel in ["site/extra/genshin/index.html", "site/extra/starrail/index.html",
                    "site/extra/wuwa/index.html", "site/extra/ananta/index.html"]:
            self.assertIn("초성", read(rel), rel)
        self.assertIn("clearSearch()", read("site/extra/feed/index.html"))


if __name__ == "__main__":
    unittest.main()
