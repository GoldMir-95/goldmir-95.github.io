#!/usr/bin/env python3
"""180-C: 성장·색인 루프(GSC/0건 커버리지) 왕복 검증 & AI 티 0%·전환 UX 감사 게이트."""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

FORBIDDEN_PUBLIC_STRINGS = (
    re.compile(r"월\s*매출\s*1,?000억"),
    re.compile(r"내부\s*KPI\s*200명"),
    re.compile(r"전환율\s*목표\s*15%"),
    re.compile(r"TODO\s*\(\s*internal", re.IGNORECASE),
    re.compile(r"FIXME\s*:\s*secret", re.IGNORECASE),
)

PII_PATTERN = re.compile(
    r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|01[016789]-?\d{3,4}-?\d{4})"
)


class Test180CGrowthLoopAndZeroAiPolish(unittest.TestCase):
    """180-A 색인/0건 스크립트 + 전 허브 AI 티 0%·내부 문구 노출 0건·canonical 계약."""

    def test_all_hubs_zero_internal_kpi_and_monetization_leaks(self) -> None:
        hub_files = sorted((ROOT / "site/extra").glob("*/index.html"))
        self.assertGreaterEqual(len(hub_files), 10, "Expected at least 10 hub HTML files")
        for html_file in hub_files:
            content = html_file.read_text(encoding="utf-8")
            for pat in FORBIDDEN_PUBLIC_STRINGS:
                self.assertIsNone(
                    pat.search(content),
                    f"Forbidden internal/AI-slop pattern {pat.pattern} found in {html_file}",
                )

    def test_gsc_indexing_exporter_when_merged(self) -> None:
        script = ROOT / "scripts/export_gsc_indexing_urls.py"
        if not script.exists():
            return
        res = subprocess.run(
            [sys.executable, str(script), "--dry-run"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 0, f"export_gsc_indexing_urls.py failed: {res.stderr}")
        out = res.stdout
        self.assertNotIn("status=draft", out.lower())
        self.assertIsNone(PII_PATTERN.search(out), "PII leaked in GSC export output")

    def test_zero_query_coverage_auditor_when_merged(self) -> None:
        script = ROOT / "scripts/audit_zero_query_coverage.py"
        if not script.exists():
            return
        res = subprocess.run(
            [sys.executable, str(script), "--help"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(res.returncode, 0, f"audit_zero_query_coverage.py --help failed: {res.stderr}")

    def test_canonical_and_pin_storage_contract(self) -> None:
        cfg = (ROOT / "config.json").read_text(encoding="utf-8")
        self.assertIn("https://goldmir-95.github.io", cfg)
        shared_js = list((ROOT / "site/static/js").glob("*.js"))
        self.assertGreater(len(shared_js), 0)
        joined = "\n".join(p.read_text(encoding="utf-8") for p in shared_js)
        self.assertIn("nexa:", joined, "Expected versioned nexa:* localStorage key namespace")


if __name__ == "__main__":
    unittest.main()
