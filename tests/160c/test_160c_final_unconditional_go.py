#!/usr/bin/env python3
"""160-C: 최종 UNCONDITIONAL GO 판정 게이트 (source d6fb7c8 + #288 + #291 + #292 결합 검증).

검증 기준:
1. 피클 #291(158-A)·#292(159-A) + #288(preflight) 결합:
   - build_overlay_bundle.py --check PASS, compute_meta_deltas.py --check PASS
   - verify_full_release_gate.py --require-all 7/7 PASS, preflight.py --restore-dist 5/5 PASS
2. 뮤즈 160-B 결합 완료 시:
   - 모바일 CLS 4건(/ko/@390, /tft/@390 dark, /silver-palace/@360, /lol/@390) < 0.1
   - ANANTA 자동 편입(HTML 163+), overlay.js SILVER_SAMPLE 0건, API 8/8 완비
"""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_API_8 = (
    "nextjs-app/src/app/api/health/route.ts",
    "nextjs-app/src/app/api/events/search/route.ts",
    "nextjs-app/src/app/api/reports/route.ts",
    "nextjs-app/src/app/api/tips/route.ts",
    "nextjs-app/src/app/api/profile/cross-platform/route.ts",
    "nextjs-app/src/app/api/lfg/[id]/manner/route.ts",
    "nextjs-app/src/app/api/overlay/v1/[game]/route.ts",
    "nextjs-app/src/app/api/overlay/v1/webhook/route.ts",
)


def evaluate_160c_unconditional_go(state: dict[str, Any]) -> dict[str, Any]:
    blockers: list[str] = []
    if not state.get("pickle_291_292_clean", False):
        blockers.append("PICKLE_291_292_NOT_PASS")
    if not state.get("preflight_5_pass", False):
        blockers.append("PREFLIGHT_FAILED")
    if not state.get("overlay_and_delta_check_pass", False):
        blockers.append("OVERLAY_OR_DELTA_STALE")
    if not state.get("api_8_complete", False):
        blockers.append("API_8_INCOMPLETE")
    if state.get("mobile_cls_fail_count", 0) > 0:
        blockers.append(f"MOBILE_CLS_FAILS({state['mobile_cls_fail_count']})")
    if not state.get("ananta_163_plus", False):
        blockers.append("ANANTA_NOT_PROMOTED")
    if state.get("overlay_has_sample", False):
        blockers.append("OVERLAY_SILVER_SAMPLE_PRESENT")

    return {
        "verdict": "UNCONDITIONAL_GO" if not blockers else "CONDITIONAL_HOLD",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


class Test160CFinalUnconditionalGo(unittest.TestCase):
    def test_unconditional_go_when_all_tracks_green(self) -> None:
        res = evaluate_160c_unconditional_go(
            {
                "pickle_291_292_clean": True,
                "preflight_5_pass": True,
                "overlay_and_delta_check_pass": True,
                "api_8_complete": True,
                "mobile_cls_fail_count": 0,
                "ananta_163_plus": True,
                "overlay_has_sample": False,
            }
        )
        self.assertEqual(res["verdict"], "UNCONDITIONAL_GO")
        self.assertEqual(res["blocker_count"], 0)

    def test_conditional_hold_reflects_current_muse_160b_wait(self) -> None:
        res = evaluate_160c_unconditional_go(
            {
                "pickle_291_292_clean": True,
                "preflight_5_pass": True,
                "overlay_and_delta_check_pass": True,
                "api_8_complete": True,
                "mobile_cls_fail_count": 4,
                "ananta_163_plus": False,
                "overlay_has_sample": True,
            }
        )
        self.assertEqual(res["verdict"], "CONDITIONAL_HOLD")
        self.assertEqual(res["blocker_count"], 3)

    def test_api_8_routes_all_present_on_source(self) -> None:
        missing = [p for p in REQUIRED_API_8 if not (ROOT / p).exists()]
        self.assertEqual(missing, [])


def main() -> int:
    parser = argparse.ArgumentParser(description="160-C final UNCONDITIONAL GO gate")
    parser.parse_args()
    print(json.dumps({"api_8_complete": all((ROOT / p).exists() for p in REQUIRED_API_8)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
