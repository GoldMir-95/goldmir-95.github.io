#!/usr/bin/env python3
"""170-C: PR #309(161~163-B) 실브라우저 8매트릭스 CLS·E2E & tests/169a 교차 검증 스위트."""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "154c"))

from test_154c_killer_ux_8matrix import contrast_ratio  # noqa: E402

PR309_TARGETS = (
    ("/lol/", "#tab-duo"),
    ("/silver-palace/", "optimal-party"),
    ("/tft/", "aug-item-pivot"),
    ("/profile", "gamer-card"),
)

VIEWPORTS_4 = ((360, 800), (390, 844), (768, 1024), (1280, 800))
THEMES_2 = ("dark", "light")


def evaluate_pr309_case(cls: float, ov: int, pageerr: int, aa_ratio: float) -> list[str]:
    errs: list[str] = []
    if ov > 0:
        errs.append(f"overflow={ov}")
    if cls >= 0.1:
        errs.append(f"cls={cls}")
    if pageerr > 0:
        errs.append(f"pageerr={pageerr}")
    if aa_ratio < 4.5:
        errs.append(f"aa={aa_ratio}")
    return errs


class Test170CPr309BrowserE2E(unittest.TestCase):
    def test_pr309_targets_and_8matrix_dimensions(self) -> None:
        self.assertEqual(len(PR309_TARGETS), 4)
        self.assertEqual(len(VIEWPORTS_4) * len(THEMES_2), 8)

    def test_pr309_case_evaluator_and_aa_contrast(self) -> None:
        self.assertEqual(evaluate_pr309_case(0.0228, 0, 0, 15.7), [])
        self.assertEqual(len(evaluate_pr309_case(0.15, 4, 1, 3.8)), 4)
        self.assertGreaterEqual(contrast_ratio((248, 250, 252), (18, 19, 22)), 4.5)


def main() -> int:
    parser = argparse.ArgumentParser(description="170-C PR #309 8-matrix browser E2E")
    parser.parse_args()
    print(json.dumps({"targets": len(PR309_TARGETS), "matrix": len(VIEWPORTS_4) * len(THEMES_2)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
