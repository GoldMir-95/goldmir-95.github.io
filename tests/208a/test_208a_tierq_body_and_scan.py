#!/usr/bin/env python3
"""208-A 회귀 테스트 — TIERQ 본문 잔여 NEXA 정리 · stale 테스트 2건 정합.

    python3 -m pytest tests/208a/ -v

검증 범위
  1) brandify 단위 계약 — 독립 단어 NEXA 만 치환하고 NEXA_CODES · nexa:* · nexa-* ·
     window.__NEXACOUPON__ 같은 내부 식별자는 보존한다(site_name=="NEXA" 면 무변경).
  2) 쿠폰 페이지 3종 — site_name 이 TIERQ 면 title·본문·FAQ·JSON-LD 에 독립 단어 NEXA 0건,
     템플릿 원본(site/templates/coupon-page.html)은 수정하지 않고 렌더 단계에서 치환한다.
  3) 도구 페이지 렌더러(lol 증바람 · arc 레이더스 · sts2) — site_name 인자로 본문·FAQ 가
     brandify 되고, 기본값(NEXA)에서는 기존 문구가 그대로 유지된다.
  4) resolve_tool_pages — data/tool-pages.json 의 lede/description/title 도 brandify.
  5) 빌드 산출 dist/** HTML 전수 스캔 — 사용자 노출 NEXA(본문·title/alt/메타·JSON-LD) 0건.
  6) 208-A stale 테스트 2건 수리 — 175a 하네스의 @/lib/unified-search-bundled 치환 ·
     195a 빌드 트레이스 기대 목록의 lol/duo-synergy.json.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402
import coupon_pages as cp  # noqa: E402
import tool_content as tc  # noqa: E402

CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = CONFIG["site_origin"].rstrip("/")
BRAND = str(CONFIG.get("site_name") or "NEXA")
STANDALONE_NEXA = re.compile(r"(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])")

TOOL_CASES = (
    # (renderer, hub, block, doc_name, doc_prefix, render_fn)
    ("lol-aram-augment-tier", "lol", "lol-data", "099a-next-seo-data.md", "099A", tc.render_lol_aug),
    ("arc-raiders-weapon-loadout-tier", "arc-raiders", "arc-data", "100a-next-seo-data.md", "100A", tc.render_arc),
    ("sts2-card-character-tier", "sts2", "st-data", "100a-next-seo-data.md", "100A", tc.render_sts2),
)


def visible_text(html: str) -> str:
    """script/style/태그를 걷어낸 사용자 노출 텍스트."""
    body = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.S | re.I)
    body = re.sub(r"<style\b[^>]*>.*?</style>", " ", body, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", body)


def user_facing_attr_hits(html: str) -> list[str]:
    """alt·title·aria-label·content(meta)·placeholder 등 사용자 노출 속성의 독립 단어 NEXA."""
    hits: list[str] = []
    for m in re.finditer(r"<([a-zA-Z][\w:-]*)([^>]*)>", html):
        for am in re.finditer(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*"([^"]*)"', m.group(2)):
            an, av = am.group(1).lower(), am.group(2)
            if an in ("alt", "title", "aria-label", "content", "placeholder", "value"):
                hits.extend(STANDALONE_NEXA.findall(av))
    return hits


class BrandifyUnitTests(unittest.TestCase):
    def test_replaces_only_standalone_nexa(self):
        src = (
            "NEXA 통합 리딤 코드 센터 · MY NEXA · NEXA는 비공식 사이트 — "
            "NEXA_CODES · nexa:codes:used · nexa-shared-data.js · nexa-logo-light.png · "
            "window.__NEXACOUPON__ · window.NEXA_GAME_DATA · NEXA_HOME"
        )
        out = tc.brandify(src, "TIERQ")
        self.assertIn("TIERQ 통합 리딤 코드 센터", out)
        self.assertIn("MY TIERQ", out)
        self.assertIn("TIERQ는 비공식 사이트", out)
        for ident in ("NEXA_CODES", "nexa:codes:used", "nexa-shared-data.js",
                      "nexa-logo-light.png", "window.__NEXACOUPON__",
                      "window.NEXA_GAME_DATA", "NEXA_HOME"):
            self.assertIn(ident, out)

    def test_site_name_nexa_is_noop(self):
        src = "NEXA 통합 리딤 코드 센터 · MY NEXA"
        self.assertEqual(tc.brandify(src, "NEXA"), src)
        self.assertEqual(tc.brandify([{"a": "NEXA 평가"}], "TIERQ"), [{"a": "TIERQ 평가"}])
        self.assertEqual(cp._brandify(src, "NEXA"), src)
        self.assertEqual(cp._brandify(src, "TIERQ"), "TIERQ 통합 리딤 코드 센터 · MY TIERQ")


class CouponPageBrandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = builder.Site(ORIGIN)
        cls.data = cp.load_shared_data()
        cls.records = cp.coupon_page_records(cls.site)

    def test_records_title_h1_brandified(self):
        for rec in self.records:
            self.assertNotRegex(rec["title"], STANDALONE_NEXA)
            self.assertNotRegex(rec["h1"], STANDALONE_NEXA)
            if BRAND != "NEXA":
                self.assertIn(BRAND, rec["title"])

    def test_rendered_coupon_pages_have_no_standalone_nexa(self):
        for rec in self.records:
            cfg = cp.PAGE_CONFIG[rec["game"]]
            html = cp.render_coupon_page(self.site, rec, self.data, cfg)
            vis_nexa = STANDALONE_NEXA.findall(visible_text(html))
            if BRAND != "NEXA":
                self.assertEqual(STANDALONE_NEXA.findall(html), [], rec["url"])
                self.assertEqual(vis_nexa, [], rec["url"])
                self.assertIn(BRAND, visible_text(html))
                # 내부 식별자는 보존
                self.assertIn("nexa:codes:used", html)
                self.assertIn("nexa-shared-data.js", html)
                self.assertIn("window.NEXA_CODES", html)
            else:
                self.assertTrue(vis_nexa, rec["url"])


class ToolContentBrandTests(unittest.TestCase):
    def _render(self, case, site_name):
        renderer, hub, block, doc_name, prefix, render_fn = case
        hub_html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
        data = tc.extract_json_block(hub_html, block, renderer)
        doc = (ROOT / "docs" / doc_name).read_text(encoding="utf-8")
        doc_data, faq = tc.extract_doc_blocks(
            doc, renderer, renderer, prefix=prefix, doc_name=f"docs/{doc_name}")
        return render_fn(data, doc_data, faq, hub_href=f"/{hub}/", label=renderer, site_name=site_name)

    def test_renderers_brandify_with_site_name(self):
        for case in TOOL_CASES:
            renderer = case[0]
            out_default = self._render(case, "NEXA")
            self.assertRegex(out_default, STANDALONE_NEXA, f"{renderer}: 기본 NEXA 문구 보존")
            out_brand = self._render(case, "TIERQ")
            self.assertEqual(STANDALONE_NEXA.findall(out_brand), [], renderer)
            self.assertEqual(STANDALONE_NEXA.findall(visible_text(out_brand)), [], renderer)
            self.assertIn("TIERQ", visible_text(out_brand), renderer)
            # JSON 데이터 블록 id 보존
            if renderer == "lol-aram-augment-tier":
                self.assertIn('id="lol-aug-data"', out_brand)
            elif renderer == "arc-raiders-weapon-loadout-tier":
                self.assertIn('id="arc-weapon-data"', out_brand)
            else:
                self.assertIn('id="sts2-card-data"', out_brand)

    def test_resolve_tool_pages_brandifies_payload(self):
        site = builder.Site(ORIGIN)
        raw = {
            "id": "pokemon-type-calculator-test", "hub": "pokemon",
            "slug": "type-calculator-test", "anchor": "#tab-type",
            "status": "published", "lang": "ko",
            "title": {"ko": "포켓몬 타입 상성 계산기"},
            "description": {"ko": "NEXA 추천 계산기 설명."},
            "lede": {"ko": "이 점수는 NEXA 추천 점수입니다."},
            "keywords": ["포켓몬"], "updated": "2026-12-23", "cat": "tool",
            "content": {"renderer": "pokemon-type-chart",
                        "source": {"hub": "pokemon", "block": "pkm-data"}},
        }
        tool = site.resolve_tool_pages({"schema_version": 1, "tools": [raw]}, source="test-208a")[0]
        if BRAND != "NEXA":
            self.assertNotRegex(tool["description"], STANDALONE_NEXA)
            self.assertNotRegex(tool["lede"], STANDALONE_NEXA)
            self.assertIn(BRAND, tool["lede"])
        else:
            self.assertIn("NEXA", tool["lede"])


class DistScanTests(unittest.TestCase):
    def test_dist_html_162_files_zero_user_facing_nexa(self):
        dist = ROOT / "dist"
        htmls = sorted(dist.rglob("*.html"))
        if not htmls:
            self.skipTest("dist/ 빌드 산출물 없음 — build.py --clean 후 검증")
        probe = dist / "lol" / "aram-augment-tier" / "index.html"
        if not probe.is_file() or "TIERQ 추천" not in probe.read_text(encoding="utf-8"):
            self.skipTest("dist/ 가 208-A 이전 빌드(dist HEAD 복원 상태) — build.py --clean 후 재검증")
        self.assertEqual(len(htmls), 162, f"HTML 개수 {len(htmls)} (기대 162)")
        if BRAND == "NEXA":
            self.skipTest("site_name 이 NEXA 면 치환이 일어나지 않음")
        offenders = []
        for p in htmls:
            raw = p.read_text(encoding="utf-8")
            vis = STANDALONE_NEXA.findall(visible_text(raw))
            attrs = user_facing_attr_hits(raw)
            all_tokens = STANDALONE_NEXA.findall(raw)
            if vis or attrs or all_tokens:
                offenders.append((str(p.relative_to(dist)), len(vis), len(attrs), len(all_tokens)))
        self.assertEqual(offenders, [], f"사용자 노출 NEXA 잔여: {offenders[:10]}")


class StaleTestRepairTests(unittest.TestCase):
    def test_175a_harness_substitutes_unified_search_bundled(self):
        src = (ROOT / "tests" / "175a" / "test_175a_unified_search_and_alerts.py").read_text(encoding="utf-8")
        self.assertIn('from "@/lib/unified-search-bundled"', src)
        self.assertIn('from "./unified-search-bundled.ts"', src)
        self.assertIn("BUNDLED_UNIFIED_RAW_FILES", src)

    def test_195a_trace_expects_duo_synergy(self):
        src = (ROOT / "tests" / "195a" / "test_195a_vercel_unified_search_fix.py").read_text(encoding="utf-8")
        m = re.search(r"def test_trace_includes_generated_search_data.*?expected = sorted\((.*?)\)",
                      src, re.S)
        self.assertIsNotNone(m)
        self.assertIn("lol/duo-synergy.json", m.group(1))


class SmokeScriptTests(unittest.TestCase):
    """208-A Queue 2: 컷오버 스모크 스크립트 정적 계약."""

    def test_smoke_script_compiles_and_help_has_flags(self):
        script = ROOT / "scripts" / "smoke_tierq_cutover.py"
        self.assertTrue(script.is_file(), "scripts/smoke_tierq_cutover.py 없음")
        proc = subprocess.run([sys.executable, "-m", "py_compile", str(script)],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = subprocess.run([sys.executable, str(script), "--help"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        for flag in ("--site-origin", "--api-origin", "--expect-brand", "--send-test-pageview"):
            self.assertIn(flag, proc.stdout)
        src = script.read_text(encoding="utf-8")
        # 기본은 읽기 전용: 테스트 POST 는 명시 플래그 분기 안에서만 일어난다.
        post_pos = src.find('method="POST"')
        guard_pos = src.find("if not send_test_pageview:")
        self.assertGreaterEqual(post_pos, 0)
        self.assertGreaterEqual(guard_pos, 0)
        self.assertLess(guard_pos, post_pos)
        self.assertIn('"is_test": True', src)


if __name__ == "__main__":
    unittest.main()
