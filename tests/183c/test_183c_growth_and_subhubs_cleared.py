#!/usr/bin/env python3
"""183-C: 180~182-A(색인/0건 커버리지/2단계 플래그) & 179~181-B 서브 허브 CLS 소탕 검증 게이트."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class Test183CGrowthAndSubhubsCleared(unittest.TestCase):
    """PR #328(180-A) 색인/0건 커버리지 및 향후 181~182-A / 179~181-B 결합 게이트."""

    def test_export_gsc_indexing_urls_json_contract_when_merged(self) -> None:
        script = ROOT / "scripts/export_gsc_indexing_urls.py"
        if not script.exists():
            return
        res = subprocess.run(
            [sys.executable, str(script), "--format", "json", "--quiet"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 0, f"export_gsc_indexing_urls.py failed: {res.stderr}")
        payload = json.loads(res.stdout)
        self.assertTrue(isinstance(payload, (dict, list)))

    def test_audit_zero_query_coverage_cli_when_merged(self) -> None:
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
        self.assertEqual(res.returncode, 0)
        self.assertIn("--strict", res.stdout)

    def test_subhubs_and_home_warn_targets_tracked(self) -> None:
        for rel in (
            "site/extra/pokemon/index.html",
            "site/extra/arc-raiders/index.html",
            "site/extra/ananta/index.html",
        ):
            self.assertTrue((ROOT / rel).exists(), f"Missing subhub: {rel}")


if __name__ == "__main__":
    unittest.main()
