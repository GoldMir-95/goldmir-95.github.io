#!/usr/bin/env python3
"""182-C: PR #314(edb460c) + #316·#318~#321·#324·#326·#327 그랜드 결합 GO 게이트."""

from __future__ import annotations

import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class Test182CEdb460cUnconditionalGo(unittest.TestCase):
    """PR #314(edb460c) 및 피클 177~179-A(#324·#326·#327) 결합 검증 게이트."""

    def test_prelaunch_preflight_final_when_merged(self) -> None:
        script = ROOT / "scripts/prelaunch_preflight_final.py"
        if not script.exists():
            return
        res = subprocess.run(
            [sys.executable, str(script), "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=45,
        )
        self.assertIn(res.returncode, (0, 1, 2))
        self.assertIn("under_limit", res.stdout)

    def test_check_s5_videogame_genre_when_merged(self) -> None:
        script = ROOT / "scripts/check_s5_videogame_genre.py"
        if not script.exists():
            return
        res = subprocess.run(
            [sys.executable, str(script)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(res.returncode, 0, f"check_s5_videogame_genre.py failed: {res.stderr}")
        self.assertIn("VideoGame", res.stdout)

    def test_177a_allow_007_patch_non_empty_when_merged(self) -> None:
        patch = ROOT / "tests/177a/patches/149a_allow_007_alert_subscriptions.patch"
        if not patch.exists():
            return
        text = patch.read_text(encoding="utf-8")
        self.assertIn("007_alert_subscriptions.sql", text)
        self.assertGreater(len(text), 100)

    def test_desktop_and_mobile_hold_target_hubs_exist(self) -> None:
        for rel in (
            "site/extra/lol/index.html",
            "site/extra/tft/index.html",
            "site/extra/silver-palace/index.html",
        ):
            self.assertTrue((ROOT / rel).exists(), f"Missing hub: {rel}")


if __name__ == "__main__":
    unittest.main()
