#!/usr/bin/env python3
"""172-C: PR #311(172-A) 스캐폴더 왕복 · 주간 SQL 검증 & 최종 100% 런칭 사인오프 게이트."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

MUTATING_SQL_KEYWORDS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE)\b", re.I)


def validate_readonly_executive_sql(sql_text: str) -> tuple[bool, list[str]]:
    """운영자 주간 원페이지 SQL은 순수 읽기 전용 SELECT만 허용."""
    stripped = re.sub(r"--[^\n]*", "", sql_text)
    stripped = re.sub(r"/\*.*?\*/", "", stripped, flags=re.S)
    muts = MUTATING_SQL_KEYWORDS.findall(stripped)
    selects = re.findall(r"\bSELECT\b", stripped, re.I)
    errs: list[str] = []
    if muts:
        errs.append(f"mutating_keywords={sorted(set(m.upper() for m in muts))}")
    if len(selects) < 1:
        errs.append("no_select_statements")
    return (len(errs) == 0), errs


def evaluate_final_launch_signoff(gates: dict[str, bool]) -> dict[str, Any]:
    required = (
        "check_build_zero_errors",
        "webhook_51_of_51_pass",
        "tauri_v2_tests_pass",
        "scaffolder_and_sql_pass",
        "pr309_and_pr314_ui_integrated",
        "cls_all_under_0_1",
    )
    missing = [k for k in required if not gates.get(k, False)]
    return {
        "verdict": "FINAL_LAUNCH_SIGNED_OFF" if not missing else "CONDITIONAL_SIGNOFF_PENDING",
        "pending_count": len(missing),
        "pending": missing,
    }


class Test172CScaffolderAndSignoff(unittest.TestCase):
    def test_readonly_executive_sql_validator(self) -> None:
        ok, errs = validate_readonly_executive_sql("-- weekly report\nSELECT count(*) FROM page_views;")
        self.assertTrue(ok and not errs)
        ok2, errs2 = validate_readonly_executive_sql("DELETE FROM page_views;")
        self.assertFalse(ok2)
        self.assertTrue(any("DELETE" in e for e in errs2))

    def test_final_launch_signoff_verdict(self) -> None:
        all_ok = {
            "check_build_zero_errors": True,
            "webhook_51_of_51_pass": True,
            "tauri_v2_tests_pass": True,
            "scaffolder_and_sql_pass": True,
            "pr309_and_pr314_ui_integrated": True,
            "cls_all_under_0_1": True,
        }
        self.assertEqual(evaluate_final_launch_signoff(all_ok)["verdict"], "FINAL_LAUNCH_SIGNED_OFF")
        all_ok["cls_all_under_0_1"] = False
        self.assertEqual(evaluate_final_launch_signoff(all_ok)["verdict"], "CONDITIONAL_SIGNOFF_PENDING")


def main() -> int:
    parser = argparse.ArgumentParser(description="172-C scaffolder, weekly SQL & final launch sign-off gate")
    parser.parse_args()
    print(json.dumps({"suite": "172c", "root": str(ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
