"""[162-A 마무리] ANANTA 1줄 마감 회귀 테스트 — `data/apps.json` `pending_apps.ananta.tools[0].href = \"#tab-calc\"`.

    python3 -m pytest tests/162a_ananta/ -q

검증 층
  1) `data/apps.json` pending_apps.ananta.tools 에 `#tab-` 앵커 도구가 1개 이상 있다(계산기 = `#tab-calc`).
  2) `scripts.build.extra_app_contract_missing("ananta")` 의 도구 앵커 조건이 실제 메타로 해소됐다.
     계약을 모두 채운 임시 HTML 픽스처 + 실제 apps.json·i18n.json 이면 missing == [] · 편입 1회(멱등).
  3) 소스 `site/extra/ananta/index.html` 에 `id="tab-…"` 앵커가 생기면(PR #295 병합 후) 모든 `#` 도구 href 의
     앵커 대상이 그 HTML 에 있어야 한다.
  4) `pending_apps.ananta.updated` 와 소스 HTML JSON-LD `dateModified` 가 어긋나지 않는다(한쪽만 바꾸면 실패).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build as nexa_build  # noqa: E402

APPS_PATH = ROOT / "data" / "apps.json"
ANANTA_HTML = ROOT / "site" / "extra" / "ananta" / "index.html"

# PR #295(158-B) site/extra/ananta/index.html 이 채운 계약 표지와 같은 최소 HTML.
COMPLETE_ANANTA_HTML = (
    '<!doctype html><html lang="ko"><head>'
    '<link rel="canonical" href="{{ORIGIN}}{{BASE}}/ananta/">'
    '<link rel="alternate" hreflang="ko" href="{{ORIGIN}}{{BASE}}/ananta/">'
    '<meta property="og:title" content="ANANTA(무한대) 허브 | NEXA">'
    '<meta property="og:image" content="{{ORIGIN}}{{BASE}}/assets/img/og-default.png">'
    '<meta name="google-adsense-account" content="ca-pub-5619557886268899">'
    '<script type="application/ld+json">{"@type":"WebApplication","dateModified":"2026-12-26"}</script>'
    "</head><body><header>{{NAV}}<button type=\"button\" data-nx-nav-toggle>메뉴</button></header>"
    '<main><a class="card" id="tab-calc" href="{{BASE}}/ko/ananta/tools/calculator/">계산기</a>'
    '<a href="{{BASE}}/">NEXA 홈</a></main></body></html>'
)


def apps_payload() -> dict:
    return json.loads(APPS_PATH.read_text(encoding="utf-8"))


class AnantaFinishTests(unittest.TestCase):
    def test_pending_apps_ananta_has_tab_anchor_tool(self):
        entry = apps_payload()["pending_apps"]["ananta"]
        tools = entry["tools"]
        hrefs = [t["href"] for t in tools]
        # 162-A 마무리 1줄: 계산기 href 만 #tab-calc 로 바꾸고, 지도·캐릭터는 기존 registry 경로 그대로.
        self.assertEqual(hrefs, ["#tab-calc", "/ko/ananta/map/", "/ko/ananta/characters/"])
        anchors = [h for h in hrefs if h.startswith("#tab-")]
        self.assertGreaterEqual(len(anchors), 1, "extra_app_contract_missing 은 #tab- 앵커 도구 ≥1 을 요구")
        calc = tools[0]
        self.assertEqual(calc["label"]["ko"], "계산기")
        self.assertEqual(calc["label"]["en"], "Calculator")
        self.assertEqual(calc["cat"], "tool")
        self.assertEqual(calc["href"], "#tab-calc")
        # 상태 메타는 그대로(updated 를 바꾸면 소스 HTML dateModified 도 함께 바꿔야 한다).
        self.assertEqual(entry["status"], "upcoming")
        self.assertEqual(entry["updated"], "2026-12-26")
        self.assertIn("예약", entry["pending_reason"])
        self.assertIn("EXTRA_APPS", entry["pending_reason"])

    def test_contract_tool_condition_resolved_with_real_metadata(self):
        missing = nexa_build.extra_app_contract_missing("ananta")
        self.assertFalse(
            [m for m in missing if "pending_apps.ananta.tools" in m],
            f"#tab- 앵커 도구 조건이 실제 data/apps.json 으로 해소돼야 한다 → {missing}",
        )
        # 계약을 모두 채운 HTML 픽스처 + 실제 apps.json·i18n.json 이면 0건 · ananta 편입.
        with tempfile.TemporaryDirectory() as tmp:
            extra = pathlib.Path(tmp) / "extra"
            (extra / "ananta").mkdir(parents=True)
            (extra / "ananta" / "index.html").write_text(COMPLETE_ANANTA_HTML, encoding="utf-8")
            apps_copy = dict(nexa_build.EXTRA_APPS)
            apps_copy.pop("ananta", None)
            with mock.patch.object(nexa_build, "EXTRA_DIR", extra), \
                    mock.patch.object(nexa_build, "EXTRA_APPS", apps_copy):
                self.assertEqual(nexa_build.extra_app_contract_missing("ananta"), [])
                self.assertEqual(nexa_build.register_ready_extra_apps(), ["ananta"])
                self.assertIn("ananta", apps_copy)
                self.assertEqual(nexa_build.register_ready_extra_apps(), [], "멱등 — 두 번 편입하지 않는다")

    def test_tab_anchor_targets_exist_when_source_html_declares_tab_anchors(self):
        if not ANANTA_HTML.is_file():
            self.skipTest("site/extra/ananta/index.html 없음")
        html = ANANTA_HTML.read_text(encoding="utf-8")
        if 'id="tab-' not in html:
            self.skipTest("PR #295 계약 HTML 병합 전 — 탭 앵커는 #295 가 추가한다")
        anchor_ids = set(re.findall(r'id="(tab-[A-Za-z0-9_-]+)"', html))
        entry = apps_payload()["pending_apps"]["ananta"]
        hash_hrefs = [t["href"] for t in entry["tools"] if str(t.get("href", "")).startswith("#")]
        self.assertIn("#tab-calc", hash_hrefs)
        for href in hash_hrefs:
            self.assertIn(href[1:], anchor_ids,
                          f"data/apps.json {href} 앵커 대상이 site/extra/ananta/index.html 에 없다 → {sorted(anchor_ids)}")

    def test_updated_matches_source_jsonld_date_modified(self):
        if not ANANTA_HTML.is_file():
            self.skipTest("site/extra/ananta/index.html 없음")
        html = ANANTA_HTML.read_text(encoding="utf-8")
        m = re.search(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})"', html)
        if not m:
            self.skipTest("소스 HTML 에 JSON-LD dateModified 없음(PR #295 계약 HTML 병합 전)")
        entry = apps_payload()["pending_apps"]["ananta"]
        self.assertEqual(entry["updated"], m.group(1),
                         "pending_apps.ananta.updated 와 소스 HTML dateModified 는 함께 바뀌어야 한다")


if __name__ == "__main__":
    unittest.main()
