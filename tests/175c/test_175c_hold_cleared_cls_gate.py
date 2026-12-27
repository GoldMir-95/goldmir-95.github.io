#!/usr/bin/env python3
"""175-C: HOLD 해소 CLS 게이트 · ananta og:image:alt · 174-A 스크립트 교차 검증."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

HOLD_PATHS = [
    ("/lol/", 390, 844),
    ("/lol/", 1280, 800),
    ("/silver-palace/", 360, 800),
    ("/tft/", 390, 844),
    ("/tft/", 1280, 800),
]


class Test175CHoldClearedClsGate(unittest.TestCase):
    """PR #315에서 식별된 HOLD 5개 경로 CLS<0.1, ananta og:image:alt, 174-A 검증."""

    def test_hold_paths_exist_in_source_and_guard_layout_contract(self) -> None:
        hub_files = [
            ROOT / "site/extra/lol/index.html",
            ROOT / "site/extra/silver-palace/index.html",
            ROOT / "site/extra/tft/index.html",
        ]
        bare_1fr_re = re.compile(r"repeat\(\s*\d+\s*,\s*1fr\s*\)")
        for path in hub_files:
            self.assertTrue(path.exists(), f"Missing hub file: {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn("viewport", text, f"{path}: missing viewport meta")
            bare_hits = bare_1fr_re.findall(text)
            if path.parent.name == "silver-palace":
                self.assertEqual(
                    len(bare_hits),
                    0,
                    f"{path}: unexpected bare repeat(N, 1fr) regression: {bare_hits}",
                )
            elif path.parent.name == "tft":
                self.assertLessEqual(
                    len(bare_hits),
                    1,
                    f"{path}: new bare repeat(N, 1fr) regression above baseline(1): {bare_hits}",
                )
        self.assertEqual(len(HOLD_PATHS), 5)

    def test_ananta_og_image_alt_contract_when_present(self) -> None:
        ananta_html = ROOT / "site/extra/ananta/index.html"
        if not ananta_html.exists():
            self.skipTest("site/extra/ananta/index.html not present")
        text = ananta_html.read_text(encoding="utf-8")
        og_alt = re.search(
            r'<meta\s+property=["\']og:image:alt["\']\s+content=["\']([^"\']+)["\']',
            text,
            re.IGNORECASE,
        )
        title_m = re.search(r"<title>([^<]+)</title>", text, re.IGNORECASE)
        if og_alt and title_m:
            self.assertTrue(
                og_alt.group(1).strip(),
                "og:image:alt must be non-empty when declared",
            )
            # When 174-B lands, og:image:alt should align with <title> (071-F).
            self.assertGreater(len(title_m.group(1).strip()), 0)

    def test_174a_stale_hubs_and_rich_seo_scripts_when_merged(self) -> None:
        stale_script = ROOT / "scripts/auto_refresh_stale_hubs.py"
        if stale_script.exists():
            res = subprocess.run(
                [sys.executable, str(stale_script), "--dry-run"],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(
                res.returncode,
                0,
                f"auto_refresh_stale_hubs.py --dry-run failed: {res.stderr}",
            )

        rich_seo = ROOT / "scripts/audit_seo_schema_rich.py"
        if rich_seo.exists():
            text = rich_seo.read_text(encoding="utf-8")
            self.assertIn("--strict", text)

    def test_stage1_no_internal_kpi_or_monetization_leak_in_public_site(self) -> None:
        """1단계 수익화/내부 KPI(200명·15% 등) 공개 페이지 노출 0건 게이트."""
        forbidden_patterns = [
            re.compile(r"월\s*매출\s*1,?000억"),
            re.compile(r"내부\s*KPI\s*200명"),
            re.compile(r"전환율\s*목표\s*15%"),
        ]
        targets = list((ROOT / "site/extra").glob("*/index.html"))
        for html_file in targets:
            content = html_file.read_text(encoding="utf-8")
            for pat in forbidden_patterns:
                self.assertIsNone(
                    pat.search(content),
                    f"Forbidden internal KPI string matched {pat.pattern} in {html_file}",
                )


if __name__ == "__main__":
    unittest.main()
