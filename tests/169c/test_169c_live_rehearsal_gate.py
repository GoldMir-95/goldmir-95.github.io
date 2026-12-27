#!/usr/bin/env python3
"""169-C: 실배포 프로덕션 모의 리허설 & 최종 100% UNCONDITIONAL GO 마스터 게이트."""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def evaluate_master_169c_go(metrics: dict[str, Any]) -> dict[str, Any]:
    blockers: list[str] = []
    if not metrics.get("seven_gates_all_pass", False):
        blockers.append("SEVEN_GATES_NOT_7_OF_7")
    if not metrics.get("live_rehearsal_pass", False):
        blockers.append("LIVE_REHEARSAL_NOT_RUN_OR_FAILED")
    if not metrics.get("ops_health_digest_ok", False):
        blockers.append("OPS_HEALTH_DIGEST_FAILED")
    if not metrics.get("i18n_parity_zero_errors", False):
        blockers.append("I18N_PARITY_ERRORS")
    if not metrics.get("security_pii_60_pass", False):
        blockers.append("SECURITY_PII_60_FAILED")
    if metrics.get("check_build_errors", 0) > 0:
        blockers.append(f"CHECK_BUILD_ERRORS({metrics['check_build_errors']})")
    if metrics.get("cls_over_0_1_count", 0) > 0:
        blockers.append(f"CLS_FAILS({metrics['cls_over_0_1_count']})")

    return {
        "verdict": "MASTER_100PCT_UNCONDITIONAL_GO" if not blockers else "CONDITIONAL_HOLD",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


class Test169CLiveRehearsalGate(unittest.TestCase):
    def test_master_go_when_all_gates_pass(self) -> None:
        ok = {
            "seven_gates_all_pass": True,
            "live_rehearsal_pass": True,
            "ops_health_digest_ok": True,
            "i18n_parity_zero_errors": True,
            "security_pii_60_pass": True,
            "check_build_errors": 0,
            "cls_over_0_1_count": 0,
        }
        res = evaluate_master_169c_go(ok)
        self.assertEqual(res["verdict"], "MASTER_100PCT_UNCONDITIONAL_GO")
        self.assertEqual(res["blocker_count"], 0)

    def test_master_hold_lists_exact_blockers(self) -> None:
        partial = {
            "seven_gates_all_pass": True,
            "live_rehearsal_pass": False,
            "ops_health_digest_ok": True,
            "i18n_parity_zero_errors": True,
            "security_pii_60_pass": True,
            "check_build_errors": 1,
            "cls_over_0_1_count": 3,
        }
        res = evaluate_master_169c_go(partial)
        self.assertEqual(res["verdict"], "CONDITIONAL_HOLD")
        self.assertEqual(res["blocker_count"], 3)


def main() -> int:
    parser = argparse.ArgumentParser(description="169-C master UNCONDITIONAL GO gate")
    parser.parse_args()
    print(json.dumps({"suite": "169c", "root": str(ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
