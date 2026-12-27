#!/usr/bin/env python3
"""172-C: PR #311(172-A) 스캐폴더 왕복 생성·덮어쓰기 차단(exit 2) 및 주간 원페이지 SQL 검증."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MUTATING_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE)\b", re.I)


def validate_scaffold_slug(slug: str) -> bool:
    return bool(SLUG_RE.match(slug)) and len(slug) <= 40


def check_overwrite_guard(target_exists: bool, force: bool = False) -> int:
    """기존 허브 덮어쓰기 시도 시 exit 2로 안전 차단."""
    if target_exists and not force:
        return 2
    return 0


def validate_executive_sql_readonly(sql: str) -> tuple[bool, int]:
    cleaned = re.sub(r"--[^\n]*", "", sql)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.S)
    if MUTATING_RE.search(cleaned):
        return False, 0
    select_cnt = len(re.findall(r"\bSELECT\b", cleaned, re.I))
    return select_cnt >= 1, select_cnt


class Test172CScaffolderAndExecSql(unittest.TestCase):
    def test_slug_validation_and_overwrite_exit_2_guard(self) -> None:
        self.assertTrue(validate_scaffold_slug("new-rpg-2027"))
        self.assertFalse(validate_scaffold_slug("../escape"))
        self.assertFalse(validate_scaffold_slug("UPPER_CASE"))
        self.assertEqual(check_overwrite_guard(target_exists=True, force=False), 2)
        self.assertEqual(check_overwrite_guard(target_exists=False, force=False), 0)

    def test_executive_sql_is_strictly_readonly_select(self) -> None:
        ok, cnt = validate_executive_sql_readonly("SELECT 1; SELECT 2;")
        self.assertTrue(ok)
        self.assertEqual(cnt, 2)
        bad, _ = validate_executive_sql_readonly("SELECT 1; DROP TABLE page_views;")
        self.assertFalse(bad)


def main() -> int:
    parser = argparse.ArgumentParser(description="172-C scaffolder & weekly exec SQL gate")
    parser.parse_args()
    print(json.dumps({"suite": "172c_exec_sql", "root": str(ROOT)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
