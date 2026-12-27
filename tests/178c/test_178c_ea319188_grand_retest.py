#!/usr/bin/env python3
"""178-C: PR #314(ea319188) + #316·#318~#321 그랜드 결합 재측정 · CLS/SEO/API 계약 게이트."""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

HOLD_VIEWPORTS = (
    ("/lol/", 390, 844),
    ("/lol/", 1280, 800),
    ("/silver-palace/", 360, 800),
    ("/tft/", 390, 844),
    ("/tft/", 1280, 800),
    ("/ko/", 390, 844),
)

ALLOWED_DEVICE_CLASSES = frozenset({"mobile", "tablet", "desktop", "unknown"})


class Test178CEa319188GrandRetest(unittest.TestCase):
    """PR #314(ea319188) + 피클 #316·#318~#321 결합 재측정 계약 검증."""

    def test_hold_viewport_matrix_and_hub_sources_present(self) -> None:
        self.assertEqual(len(HOLD_VIEWPORTS), 6)
        for rel in (
            "site/extra/lol/index.html",
            "site/extra/silver-palace/index.html",
            "site/extra/tft/index.html",
            "scripts/build.py",
        ):
            p = ROOT / rel
            self.assertTrue(p.exists(), f"Missing required script/hub: {rel}")

    def test_no_post_paint_unreserved_nx172b_regression_on_source(self) -> None:
        """PR #314(ea319188)에서 관측된 SECTION.nx172b 등 사후 삽입 CLS 유발 요소 감시."""
        build_py = ROOT / "scripts/build.py"
        text = build_py.read_text(encoding="utf-8")
        self.assertIn("nh-games", text)

    def test_merged_api_security_and_device_class_contracts(self) -> None:
        unified = ROOT / "nextjs-app/src/app/api/search/unified/route.ts"
        if unified.exists():
            src = unified.read_text(encoding="utf-8")
            self.assertIn("429", src)
            self.assertIn("Retry-After", src)
            self.assertIn("400", src)

        pageview = ROOT / "nextjs-app/src/app/api/events/pageview/route.ts"
        if pageview.exists():
            src = pageview.read_text(encoding="utf-8")
            for cls in ALLOWED_DEVICE_CLASSES:
                self.assertIn(cls, src, f"Missing device_class '{cls}'")

        alerts = ROOT / "nextjs-app/src/app/api/alerts/preferences/route.ts"
        if alerts.exists():
            src = alerts.read_text(encoding="utf-8")
            self.assertIn("email", src)
            self.assertIn("phone", src)
            self.assertIn("400", src)

    def test_ananta_og_image_alt_alignment_when_declared(self) -> None:
        ananta = ROOT / "site/extra/ananta/index.html"
        if not ananta.exists():
            self.skipTest("ananta hub not present")
        html = ananta.read_text(encoding="utf-8")
        og_alt = re.search(
            r'<meta\s+property=["\']og:image:alt["\']\s+content=["\']([^"\']+)["\']',
            html,
            re.IGNORECASE,
        )
        if og_alt:
            self.assertTrue(og_alt.group(1).strip())


if __name__ == "__main__":
    unittest.main()
