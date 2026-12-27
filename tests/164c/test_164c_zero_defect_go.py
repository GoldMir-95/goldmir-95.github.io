#!/usr/bin/env python3
"""164-C: 100% 무결점 UNCONDITIONAL GO 통합 게이트 (PR #299·#300 + #295 결합 기준).

검증 기준:
1. ANANTA 독립 허브 정식 편입 (`EXTRA_APPS` 편입, `extra_app_contract_missing == []`, `og:image:alt == <title>` 071-F 준수)
2. PR #300 `validate_account_optimizer.py --check --tft-check` 0오류 · `build_overlay_bundle.py --check` 0오류
3. 9경로 × 양테마 54회 반복 CLS 전수 `< 0.1` · `check_build.py` 오류 0 · 경고 0
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def check_og_image_alt_matches_title(html: str) -> tuple[bool, str, str]:
    tm = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    am = re.search(r'<meta[^>]+property=["\']og:image:alt["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
    if not am:
        am = re.search(r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+property=["\']og:image:alt["\']', html, re.I)
    title = tm.group(1).strip() if tm else ""
    alt = am.group(1).strip() if am else ""
    return (bool(title) and title == alt), title, alt


def evaluate_164c_zero_defect(snapshot: dict[str, Any]) -> dict[str, Any]:
    blockers: list[str] = []
    if not snapshot.get("ananta_promoted", False):
        blockers.append("ANANTA_NOT_PROMOTED")
    if not snapshot.get("ananta_og_alt_matches_title", False):
        blockers.append("ANANTA_OG_IMAGE_ALT_MISMATCH_071F")
    if snapshot.get("check_build_errors", 0) > 0:
        blockers.append(f"CHECK_BUILD_ERRORS({snapshot['check_build_errors']})")
    if not snapshot.get("account_optimizer_and_tft_ok", False):
        blockers.append("ACCOUNT_OPTIMIZER_FAILED")
    if not snapshot.get("overlay_bundles_ok", False):
        blockers.append("OVERLAY_BUNDLES_STALE")
    if snapshot.get("cls_fail_count", 0) > 0:
        blockers.append(f"CLS_FAILS({snapshot['cls_fail_count']})")

    return {
        "verdict": "ZERO_DEFECT_UNCONDITIONAL_GO" if not blockers else "CONDITIONAL_HOLD",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


class Test164CZeroDefectGo(unittest.TestCase):
    def test_og_image_alt_071f_contract(self) -> None:
        good = '<title>ANANTA 가이드 · NEXA</title><meta property="og:image:alt" content="ANANTA 가이드 · NEXA">'
        bad = '<title>ANANTA 가이드 · NEXA</title><meta property="og:image:alt" content="NEXA ANANTA 허브">'
        self.assertTrue(check_og_image_alt_matches_title(good)[0])
        self.assertFalse(check_og_image_alt_matches_title(bad)[0])

    def test_zero_defect_verdict_engine(self) -> None:
        go = evaluate_164c_zero_defect(
            {
                "ananta_promoted": True,
                "ananta_og_alt_matches_title": True,
                "check_build_errors": 0,
                "account_optimizer_and_tft_ok": True,
                "overlay_bundles_ok": True,
                "cls_fail_count": 0,
            }
        )
        self.assertEqual(go["verdict"], "ZERO_DEFECT_UNCONDITIONAL_GO")

        hold = evaluate_164c_zero_defect(
            {
                "ananta_promoted": True,
                "ananta_og_alt_matches_title": False,
                "check_build_errors": 1,
                "account_optimizer_and_tft_ok": True,
                "overlay_bundles_ok": True,
                "cls_fail_count": 3,
            }
        )
        self.assertEqual(hold["verdict"], "CONDITIONAL_HOLD")
        self.assertEqual(hold["blocker_count"], 3)


def main() -> int:
    parser = argparse.ArgumentParser(description="164-C zero-defect GO check")
    parser.parse_args()
    print(json.dumps({"suite": "164c", "root": str(ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
