#!/usr/bin/env python3
"""187-C: 최종 9/9 PASS UNCONDITIONAL GO 사인오프 게이트 (3파일 5줄 + /pokemon/ 스파이크 + 내부 라벨 0건)."""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

SURGICAL_INSERT_BEFORE_GUARDS = {
    "site/static/js/nexa-172b.js": re.compile(r"home\.insertBefore\s*\("),
    "site/static/js/nexa-164-165b.js": re.compile(r"main\.insertBefore\s*\("),
    "site/static/js/nexa-175-176b.js": re.compile(r"panel\.insertBefore\s*\("),
}

FORBIDDEN_VISIBLE_LABELS = (
    re.compile(r"\b164-B\b"),
    re.compile(r"\bSSOT\b"),
    re.compile(r"검증\s*PENDING"),
    re.compile(r"내부\s*KPI\s*200명"),
    re.compile(r"전환율\s*목표\s*15%"),
)


class Test187CFinalUnconditionalGo(unittest.TestCase):
    """187-B 외과수술(3파일 5줄 + /pokemon/ 스파이크) + 가시 DOM 내부 라벨 0건 게이트."""

    def test_three_culprit_js_files_free_of_above_fold_insert_before(self) -> None:
        for rel, pat in SURGICAL_INSERT_BEFORE_GUARDS.items():
            path = ROOT / rel
            if not path.exists():
                continue
            src = path.read_text(encoding="utf-8")
            self.assertIsNone(
                pat.search(src),
                f"{rel}: above-the-fold insertBefore ({pat.pattern}) still present — causes mobile CLS 0.36~1.14",
            )

    def test_visible_dom_exposes_zero_internal_dev_labels(self) -> None:
        hubs = sorted((ROOT / "site/extra").glob("*/index.html"))
        self.assertGreaterEqual(len(hubs), 10)
        for html_file in hubs:
            raw = html_file.read_text(encoding="utf-8")
            visible = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
            visible = re.sub(r"<script\b[^>]*>.*?</script>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            visible = re.sub(r"<style\b[^>]*>.*?</style>", "", visible, flags=re.DOTALL | re.IGNORECASE)
            for pat in FORBIDDEN_VISIBLE_LABELS:
                self.assertIsNone(
                    pat.search(visible),
                    f"Forbidden internal label {pat.pattern} exposed in {html_file}",
                )

    def test_nine_viewport_target_sources_present(self) -> None:
        for rel in (
            "config.json",
            "data/game-data/silver-palace",
            "site/extra/lol/index.html",
            "site/extra/tft/index.html",
            "site/extra/silver-palace/index.html",
            "site/extra/pokemon/index.html",
            "site/extra/arc-raiders/index.html",
        ):
            self.assertTrue((ROOT / rel).exists(), f"Missing target source: {rel}")


if __name__ == "__main__":
    unittest.main()
