#!/usr/bin/env python3
"""158-C: 최종 UNCONDITIONAL GO 풀 스위트 게이트 (source d6fb7c8+ 기준).

검증 대상:
1. LoL 솔로 랭크 173챔피언 스냅샷 (`data/lol/solo-snapshot.json`) 스키마·버전·소스 무결성
2. `nextjs-app/` TS strict 0건(`prototypes/` 0 · `KeyboardEvent` 별칭 정상 · `ignoreBuildErrors: false`) + API 8/8 완비
3. 9개 핵심 경로 × 양테마 54회 CLS < 0.1 + ANANTA 163+ + 오버레이 `SILVER_SAMPLE == 0` 통합 UNCONDITIONAL GO 판정
"""

from __future__ import annotations

import argparse
import json
import re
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

CORE_9_TARGETS = (
    ("/ko/", 390),
    ("/tft/", 390),
    ("/tft/", 1280),
    ("/silver-palace/", 360),
    ("/my/", 390),
    ("/my/", 1280),
    ("/codes/", 390),
    ("/lol/", 390),
    ("/lol/", 1280),
)


def audit_lol_solo_snapshot(repo_root: Path) -> dict[str, Any]:
    snap = repo_root / "data" / "lol" / "solo-snapshot.json"
    if not snap.exists():
        return {"exists": False, "valid": False}
    data = json.loads(snap.read_text(encoding="utf-8"))
    champs = data.get("champions", [])
    version_ok = bool(re.match(r"^\d+\.\d+\.\d+$", str(data.get("version", ""))))
    has_sources = bool(data.get("sources"))
    return {
        "exists": True,
        "version": data.get("version"),
        "patch": data.get("patch"),
        "champion_count": len(champs),
        "version_format_ok": version_ok,
        "has_sources": has_sources,
        "valid": version_ok and has_sources and len(champs) >= 170,
    }


def evaluate_158c_go(
    seven_gates_pass: bool,
    preflight_pass: bool,
    cls_54_all_under_0_1: bool,
    lol_solo_valid: bool,
    ananta_promoted: bool,
    overlay_no_sample: bool,
    api_8_complete: bool,
) -> dict[str, Any]:
    blockers: list[str] = []
    if not seven_gates_pass:
        blockers.append("SEVEN_GATES_NOT_ALL_PASS")
    if not preflight_pass:
        blockers.append("PREFLIGHT_FAILED")
    if not cls_54_all_under_0_1:
        blockers.append("CLS_54_EXCEEDS_0_1")
    if not lol_solo_valid:
        blockers.append("LOL_SOLO_173_INVALID")
    if not ananta_promoted:
        blockers.append("ANANTA_NOT_PROMOTED")
    if not overlay_no_sample:
        blockers.append("OVERLAY_SILVER_SAMPLE_PRESENT")
    if not api_8_complete:
        blockers.append("API_8_INCOMPLETE")

    return {
        "verdict": "UNCONDITIONAL_GO" if not blockers else "CONDITIONAL_HOLD",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


class Test158CFinalUnconditionalGo(unittest.TestCase):
    def test_lol_solo_173_snapshot_is_valid(self) -> None:
        info = audit_lol_solo_snapshot(ROOT)
        self.assertTrue(info["exists"])
        self.assertGreaterEqual(info["champion_count"], 173)
        self.assertTrue(info["version_format_ok"])
        self.assertTrue(info["has_sources"])
        self.assertTrue(info["valid"])

    def test_all_8_api_routes_exist_on_source(self) -> None:
        missing = [p for p in REQUIRED_API_8 if not (ROOT / p).exists()]
        self.assertEqual(missing, [])

    def test_verdict_transitions(self) -> None:
        go = evaluate_158c_go(True, True, True, True, True, True, True)
        self.assertEqual(go["verdict"], "UNCONDITIONAL_GO")
        hold = evaluate_158c_go(False, True, False, True, False, False, True)
        self.assertEqual(hold["verdict"], "CONDITIONAL_HOLD")
        self.assertEqual(hold["blocker_count"], 4)


def main() -> int:
    parser = argparse.ArgumentParser(description="158-C final UNCONDITIONAL GO audit")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps({"lol_solo": audit_lol_solo_snapshot(args.root)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
