"""184-B: 공개 허브 가시 DOM 내부 개발 라벨 0건 + ANANTA 홈 링크 계약.

185-C 게이트: 작업 번호(164-B 등)·SSOT·검증 PENDING·KPI 임계(200명·15%)·
내부 운영/반영 체크리스트가 공개 화면 텍스트에 남으면 안 된다.
코드 주석·id·class 는 제외하고, 가시 텍스트(텍스트 노드 + title/alt/
aria-label/placeholder/meta content)와 JS 가 렌더하는 문자열만 본다.
게임 수치로서의 15%·리딤 코드 상태로서의 미검증은 사용자 정보라 대상이 아니다.

ANANTA(182-A): 루트 / 는 /en/ 으로 리다이렉트되므로 ko 허브 홈은
{{BASE}}/ko/ 가 실제 계약이다. build.py 예약 계약과 check_build 독립 허브
검사가 이를 인정해야 한다.

실행: python3 scripts/build.py --clean 후
      python3 -m unittest discover -s tests/184b -v
"""
import pathlib
import re
import sys
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from dist_guard import dist_state  # noqa: E402

INTERNAL = re.compile(
    r"\b\d{3}-[A-Z]\b|SSOT|\bPENDING\b|검증\s*PENDING|200명"
    r"|프리플라이트|데이터 매니페스트|반영 체크|운영 상태 · 장애 복구"
    r"|병합 순서·충돌|빌드·테스트 검증|빌드·검사 오류|홈 CLS"
    r"|\bKPI\b|NO-GO|게이트\s*(PASS|FAIL|통과|실패)"
)


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.texts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "template", "svg"):
            self.skip += 1
        for k, v in attrs:
            if k in ("title", "alt", "aria-label", "placeholder", "content") and v:
                self.texts.append(v.strip())

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "template", "svg") and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip and d.strip():
            self.texts.append(d.strip())


def strip_js_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$", "", src)


class VisibleLabelGateTest(unittest.TestCase):
    @unittest.skipUnless(dist_state(ROOT) == "fresh", "dist 빌드 후 실행")
    def test_dist_visible_text_has_no_internal_labels(self):
        hits = []
        for f in sorted((ROOT / "dist").rglob("*.html")):
            p = VisibleText()
            p.feed(f.read_text(encoding="utf-8", errors="ignore"))
            for t in p.texts:
                if INTERNAL.search(t):
                    hits.append(f"{f.relative_to(ROOT)}: {t[:120]}")
        self.assertEqual(hits, [])

    def test_js_rendered_strings_have_no_internal_labels(self):
        # 주석 제외한 JS 소스 전체에서 내부 라벨 문자열이 렌더 경로에 없어야 한다.
        hits = []
        for f in sorted((ROOT / "site/static/js").glob("nexa-*.js")):
            code = strip_js_comments(f.read_text(encoding="utf-8"))
            for m in INTERNAL.finditer(code):
                hits.append(f"{f.name}: {m.group(0)}")
        self.assertEqual(hits, [])


class AnantaHomeLinkTest(unittest.TestCase):
    def test_ananta_source_brand_links_ko_home(self):
        src = (ROOT / "site/extra/ananta/index.html").read_text(encoding="utf-8")
        self.assertIn('class="nx-brand" href="{{BASE}}/ko/"', src)

    def test_all_extra_hubs_brand_link_ko_home(self):
        for f in sorted((ROOT / "site/extra").glob("*/index.html")):
            src = f.read_text(encoding="utf-8")
            self.assertIn('class="nx-brand" href="{{BASE}}/ko/"', src, str(f))

    def test_build_contract_accepts_ko_home(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import build  # noqa: E402

        missing = build.extra_app_contract_missing("ananta")
        self.assertFalse(any("홈 링크" in m for m in missing), missing)
        patterns = dict(build.EXTRA_APP_PENDING_CONTRACT)["허브 홈 링크"]
        self.assertTrue(any("{lang}" in p for p in patterns), patterns)

    def test_check_build_uses_lang_home(self):
        src = (ROOT / "scripts/check_build.py").read_text(encoding="utf-8")
        self.assertIn('f\'href="{BASE}/{app["lang"]}/"\'', src)


if __name__ == "__main__":
    unittest.main()
