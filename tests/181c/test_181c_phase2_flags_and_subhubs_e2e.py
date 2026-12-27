#!/usr/bin/env python3
"""181-C: 2단계 Feature Flag 격리 · 서브 허브 3종(포켓몬·아크·ANANTA) · 성장 SQL 읽기 전용 게이트."""

from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

KPI_MIN_BROWSERS = 200
KPI_MIN_RESEARCH_RATE = 0.15

MUTATING_SQL_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)


def evaluate_phase2_flag_eligibility(
    first_search_browsers: int,
    research_rate_14d_kst: float,
) -> bool:
    """1차 KPI(첫 검색 브라우저 >= 200 AND 14일 KST 재검색률 >= 15%) 통과 여부."""
    return (
        first_search_browsers >= KPI_MIN_BROWSERS
        and research_rate_14d_kst >= KPI_MIN_RESEARCH_RATE
    )


class Test181CPhase2FlagsAndSubhubsE2E(unittest.TestCase):
    """181-A/B Feature Flag 안전 토글, 서브 허브 3종, 성장 SQL 읽기 전용 계약 검증."""

    def test_phase2_kpi_gate_blocks_unqualified_and_allows_qualified(self) -> None:
        self.assertFalse(evaluate_phase2_flag_eligibility(199, 0.25))
        self.assertFalse(evaluate_phase2_flag_eligibility(250, 0.149))
        self.assertFalse(evaluate_phase2_flag_eligibility(0, 0.0))
        self.assertTrue(evaluate_phase2_flag_eligibility(200, 0.15))
        self.assertTrue(evaluate_phase2_flag_eligibility(500, 0.22))

    def test_subhubs_three_sources_exist_and_have_viewport(self) -> None:
        subhubs = (
            ROOT / "site/extra/pokemon/index.html",
            ROOT / "site/extra/arc-raiders/index.html",
            ROOT / "site/extra/ananta/index.html",
        )
        for path in subhubs:
            self.assertTrue(path.exists(), f"Missing subhub HTML: {path}")
            text = path.read_text(encoding="utf-8")
            self.assertIn("viewport", text, f"{path}: missing viewport meta")
            self.assertGreater(len(text), 500)

    def test_toggle_phase2_flags_script_defaults_to_dry_run_when_merged(self) -> None:
        script = ROOT / "scripts/toggle_phase2_flags.py"
        if not script.exists():
            return
        src = script.read_text(encoding="utf-8")
        self.assertIn("dry", src.lower(), "toggle_phase2_flags.py must support dry-run default")
        self.assertIn("ugc_enabled_games", src)
        self.assertIn("lfg_enabled_games", src)

    def test_analytics_growth_trend_sql_strictly_readonly_when_merged(self) -> None:
        sql_path = ROOT / "nextjs-app/supabase/analytics_growth_trend.sql"
        if not sql_path.exists():
            return
        raw = sql_path.read_text(encoding="utf-8")
        # Strip SQL line/block comments before checking for mutating DDL/DML
        cleaned = re.sub(r"--[^\n]*", "", raw)
        cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL)
        self.assertIn("SELECT", cleaned.upper())
        self.assertIsNone(
            MUTATING_SQL_RE.search(cleaned),
            "analytics_growth_trend.sql must be strictly read-only SELECT",
        )


if __name__ == "__main__":
    unittest.main()
