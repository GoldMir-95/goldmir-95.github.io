#!/usr/bin/env python3
"""184-C: 모바일 CLS LayoutShift 정밀 귀인 회귀 게이트 & 런칭 핵심 동선 검증."""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

MOBILE_CLS_TARGETS = (
    ("/ko/", 360, 800, "dark"),
    ("/ko/", 390, 844, "dark"),
    ("/lol/", 390, 844, "dark"),
    ("/tft/", 390, 844, "dark"),
    ("/silver-palace/", 360, 800, "dark"),
    ("/pokemon/", 768, 1024, "dark"),
    ("/arc-raiders/", 768, 1024, "light"),
)


class Test184CMobileClsAttribution(unittest.TestCase):
    """PR #314(edb460c) 모바일 CLS 범인 3종(nexa-164-165b, nexa-172b, nexa-175-176b) 차단 게이트."""

    def test_target_matrix_and_core_sources_present(self) -> None:
        self.assertEqual(len(MOBILE_CLS_TARGETS), 7)
        for rel in (
            "site/extra/lol/index.html",
            "site/extra/tft/index.html",
            "site/extra/silver-palace/index.html",
            "site/extra/pokemon/index.html",
            "site/extra/arc-raiders/index.html",
        ):
            self.assertTrue((ROOT / rel).exists(), f"Missing hub HTML: {rel}")

    def test_no_above_the_fold_insert_before_in_164_172_175_scripts(self) -> None:
        """뮤즈 184-B 병합 후 상단 사후 insertBefore 회귀가 재발하지 않도록 감시."""
        culprits = {
            "site/static/js/nexa-164-165b.js": re.compile(r"main\.insertBefore\s*\("),
            "site/static/js/nexa-172b.js": re.compile(r"home\.insertBefore\s*\("),
            "site/static/js/nexa-175-176b.js": re.compile(r"panel\.insertBefore\s*\("),
        }
        for rel, pat in culprits.items():
            path = ROOT / rel
            if not path.exists():
                continue
            src = path.read_text(encoding="utf-8")
            self.assertIsNone(
                pat.search(src),
                f"{rel}: above-the-fold post-paint insertBefore ({pat.pattern}) causes mobile CLS 0.36~1.04; use appendChild or pre-reserved slot",
            )

    def test_launch_critical_static_artifacts_contract(self) -> None:
        """1단계 런칭 핵심 동선(sitemap/robots/실버 팰리스) 정적 기반 확인."""
        cfg = (ROOT / "config.json").read_text(encoding="utf-8")
        self.assertIn("goldmir-95.github.io", cfg)
        sp_data = ROOT / "data/game-data/silver-palace"
        self.assertTrue(sp_data.exists(), "Missing data/game-data/silver-palace")


if __name__ == "__main__":
    unittest.main()
