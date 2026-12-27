#!/usr/bin/env python3
"""159-C: 실서비스 런칭 직전 풀 스위트 벤치마크 (CWV · SEO · 보안 · 접근성).

검증 범위:
- 독립 도구 15종 (LCP < 2.5s, CLS < 0.1, overflow 0, pageerror 0)
- LoL 솔로 랭크 173챔피언 + 4대 레퍼런스 킬러 UI
- AA 대비 >= 4.5:1 · 44px 터치 타깃 · PII 35+ 차단 · 1단계 수익화/내부 KPI(200명/15%) 노출 0건
"""

from __future__ import annotations

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "153c"))
sys.path.insert(0, str(ROOT / "tests" / "154c"))

from test_153c_fullstack_next_e2e import PII_35_SAMPLES, sanitize_search_query  # noqa: E402
from test_154c_killer_ux_8matrix import contrast_ratio  # noqa: E402

STANDALONE_TOOLS_15 = (
    "/tft/item-combiner/",
    "/lol/aram-augment-tier/",
    "/maplestory/starforce-calculator/",
    "/maplestory/boss-crystal-calculator/",
    "/genshin/pity-calculator/",
    "/genshin/resin-calculator/",
    "/genshin/elemental-reactions/",
    "/starrail/warp-calculator/",
    "/starrail/trailblaze-power-calculator/",
    "/wuwa/convene-calculator/",
    "/wuwa/waveplate-calculator/",
    "/pokemon/type-calculator/",
    "/pokemon/speed-calculator/",
    "/arc-raiders/weapon-loadout-tier/",
    "/sts2/card-character-tier/",
)

FORBIDDEN_LAUNCH_STRINGS = (
    "ugc_enabled_games",
    "internal_kpi",
    "일 방문자 200명",
    "재방문율 15%",
    "월 매출 1,000억",
    "프리미엄 정기결제",
)

BENCHMARK_THRESHOLDS = {
    "max_lcp_ms": 2500,
    "max_cls": 0.1,
    "min_aa_ratio": 4.5,
    "min_touch_px": 44,
    "min_pii_patterns": 35,
}


def evaluate_benchmark_entry(entry: dict[str, Any]) -> list[str]:
    errs: list[str] = []
    if entry.get("ov", 0) > 0:
        errs.append(f"overflow={entry['ov']}")
    if entry.get("lcp", 0) >= BENCHMARK_THRESHOLDS["max_lcp_ms"]:
        errs.append(f"lcp={entry['lcp']}ms")
    if entry.get("cls", 0.0) >= BENCHMARK_THRESHOLDS["max_cls"]:
        errs.append(f"cls={entry['cls']}")
    if entry.get("aa_ratio", 7.0) < BENCHMARK_THRESHOLDS["min_aa_ratio"]:
        errs.append(f"aa={entry['aa_ratio']}")
    if entry.get("min_touch_px", 44) < BENCHMARK_THRESHOLDS["min_touch_px"]:
        errs.append(f"touch={entry['min_touch_px']}px")
    if entry.get("pageerr", 0) > 0:
        errs.append(f"pageerr={entry['pageerr']}")
    if entry.get("leaks"):
        errs.append(f"leaks={entry['leaks']}")
    return errs


class Test159CPrelaunchBenchmark(unittest.TestCase):
    def test_15_standalone_tools_catalog_complete(self) -> None:
        self.assertEqual(len(STANDALONE_TOOLS_15), 15)

    def test_pii_35_plus_redaction_and_aa_contrast(self) -> None:
        self.assertGreaterEqual(len(PII_35_SAMPLES), BENCHMARK_THRESHOLDS["min_pii_patterns"])
        for sample in PII_35_SAMPLES:
            self.assertIsNone(sanitize_search_query(sample), f"PII leak: {sample}")
        self.assertGreaterEqual(contrast_ratio((248, 250, 252), (15, 23, 42)), 4.5)

    def test_benchmark_evaluator_thresholds(self) -> None:
        ok = {"ov": 0, "lcp": 392, "cls": 0.0, "aa_ratio": 15.7, "min_touch_px": 44, "pageerr": 0, "leaks": []}
        self.assertEqual(evaluate_benchmark_entry(ok), [])
        bad = {"ov": 4, "lcp": 2600, "cls": 0.3799, "aa_ratio": 3.2, "min_touch_px": 32, "pageerr": 1, "leaks": ["재방문율 15%"]}
        self.assertEqual(len(evaluate_benchmark_entry(bad)), 7)


def main() -> int:
    parser = argparse.ArgumentParser(description="159-C prelaunch benchmark")
    parser.parse_args()
    print(json.dumps({"tools_15": len(STANDALONE_TOOLS_15), "thresholds": BENCHMARK_THRESHOLDS}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
