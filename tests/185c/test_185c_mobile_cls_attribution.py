#!/usr/bin/env python3
"""185-C: 모바일 CLS 정밀 귀인 게이트 · '매일 켜는 이유' 리텐션 UX · 내부 개발 라벨 노출 0건 게이트."""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

FORBIDDEN_DEV_LABELS = (
    re.compile(r"\b164-B\b"),
    re.compile(r"\bSSOT\b"),
    re.compile(r"검증\s*PENDING"),
    re.compile(r"내부\s*KPI\s*200명"),
    re.compile(r"전환율\s*목표\s*15%"),
)

ABOVE_FOLD_INSERT_BEFORE_GUARDS = {
    "site/static/js/nexa-164-165b.js": re.compile(r"main\.insertBefore\s*\("),
    "site/static/js/nexa-172b.js": re.compile(r"home\.insertBefore\s*\("),
    "site/static/js/nexa-175-176b.js": re.compile(r"panel\.insertBefore\s*\("),
}


class Test185CMobileClsAndRetentionGo(unittest.TestCase):
    """185-C 모바일 CLS 3파일 차단 + 내부 라벨 0건 + 리텐션 영속성 기반 검증."""

    def test_public_hubs_expose_zero_internal_dev_or_kpi_labels(self) -> None:
        hub_files = sorted((ROOT / "site/extra").glob("*/index.html"))
        self.assertGreaterEqual(len(hub_files), 10)
        for html_file in hub_files:
            content = html_file.read_text(encoding="utf-8")
            # Strip HTML comments, <script>, and <style> blocks to inspect user-visible text
            visible = re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL)
            visible = re.sub(r"<script\b[^>]*>.*?</script>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            visible = re.sub(r"<style\b[^>]*>.*?</style>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            for pat in FORBIDDEN_DEV_LABELS:
                self.assertIsNone(
                    pat.search(visible),
                    f"Forbidden internal dev/ops label {pat.pattern} found in visible DOM of {html_file}",
                )

    def test_no_above_the_fold_insert_before_regressions(self) -> None:
        for rel, pat in ABOVE_FOLD_INSERT_BEFORE_GUARDS.items():
            path = ROOT / rel
            if not path.exists():
                continue
            src = path.read_text(encoding="utf-8")
            self.assertIsNone(
                pat.search(src),
                f"{rel}: above-the-fold insertBefore ({pat.pattern}) causes mobile CLS 0.36~1.14; replace with appendChild",
            )

    def test_retention_local_storage_namespace_and_kst_reset_hooks(self) -> None:
        js_files = list((ROOT / "site/static/js").glob("*.js"))
        self.assertGreater(len(js_files), 0)
        joined = "\n".join(p.read_text(encoding="utf-8") for p in js_files)
        self.assertIn("nexa:", joined)
        self.assertTrue(
            ("05:00" in joined) or ("KST" in joined) or ("nexa:fav" in joined) or ("nexa:pin" in joined),
            "Expected KST reset or favorites/pin retention key in site/static/js",
        )


if __name__ == "__main__":
    unittest.main()
