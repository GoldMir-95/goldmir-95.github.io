#!/usr/bin/env python3
"""156-C: 최종 UNCONDITIONAL GO 판정 통합 게이트 (피클 #277·#279·#280 + 뮤즈 156-B 결합 검증).

판정 기준 (전 항목 충족 시 UNCONDITIONAL_GO):
1. 원클릭 7게이트 (`scripts/verify_full_release_gate.py --require-all`) 전수 PASS
2. `nextjs-app/src/` 외부 `prototypes/` import 0건 · `LfgBoardClient` `KeyboardEvent` 충돌 0건 · API 8종 완비
3. `ananta` 정적 빌드 자동 편입 (`HTML >= 163`, `extra_app_contract_missing == []`)
4. 4대 허브 8매트릭스 32/32 PASS (`/tft/@390 light`, `/silver-palace/@360 light` CLS < 0.1 포함)
5. 인게임 오버레이 `SILVER_SAMPLE` 0건 · 3개 번들 `< 50KB` · `ETag 304` 소비
6. 깨진 이미지 0건 · 1단계 수익화/내부 KPI 노출 0건
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

SEVEN_GATES = (
    "static_build",
    "core_hub_links",
    "seo_indexing",
    "migration_ready",
    "overlay_bundle",
    "meta_deltas",
    "nextjs",
)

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


def evaluate_unconditional_go(snapshot: dict[str, Any]) -> dict[str, Any]:
    blockers: list[str] = []

    gates = snapshot.get("seven_gates", {})
    for g in SEVEN_GATES:
        if gates.get(g) != "PASS":
            blockers.append(f"GATE_{g.upper()}_NOT_PASS({gates.get(g, 'MISSING')})")

    if snapshot.get("prototypes_import_count", 0) > 0:
        blockers.append(f"PROTOTYPES_IMPORTS({snapshot['prototypes_import_count']})")
    if snapshot.get("keyboard_event_conflict", False):
        blockers.append("KEYBOARDEVENT_STRICT_CONFLICT")
    if snapshot.get("missing_api_count", 0) > 0:
        blockers.append(f"MISSING_API_ROUTES({snapshot['missing_api_count']})")
    if not snapshot.get("ananta_in_extra_apps", False) or snapshot.get("html_count", 0) < 163:
        blockers.append(f"ANANTA_NOT_PROMOTED(html={snapshot.get('html_count', 0)})")
    if snapshot.get("matrix_passed", 0) < 32 or snapshot.get("matrix_total", 32) != 32:
        blockers.append(f"MATRIX_8_INCOMPLETE({snapshot.get('matrix_passed', 0)}/{snapshot.get('matrix_total', 32)})")
    if snapshot.get("max_cls", 0.0) >= 0.1:
        blockers.append(f"CLS_EXCEEDED({snapshot['max_cls']})")
    if snapshot.get("overlay_has_sample", False):
        blockers.append("OVERLAY_HARDCODED_SAMPLE")
    if not snapshot.get("overlay_all_under_50kb", False):
        blockers.append("OVERLAY_OVER_50KB")
    if snapshot.get("broken_images", 0) > 0:
        blockers.append(f"BROKEN_IMAGES({snapshot['broken_images']})")
    if snapshot.get("kpi_leaks", 0) > 0:
        blockers.append(f"KPI_LEAKS({snapshot['kpi_leaks']})")

    if not blockers:
        verdict = "UNCONDITIONAL_GO"
    elif gates.get("static_build") == "PASS":
        verdict = "STATIC_V1_GO_FULLSTACK_HOLD"
    else:
        verdict = "NO_GO"

    return {
        "verdict": verdict,
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


def inspect_combined_workspace(repo_root: Path) -> dict[str, Any]:
    src_dir = repo_root / "nextjs-app" / "src"
    proto_imports = 0
    kb_conflict = False
    if src_dir.exists():
        for f in src_dir.rglob("*.ts*"):
            txt = f.read_text(encoding="utf-8", errors="ignore")
            proto_imports += len(re.findall(r'from\s+["\'][^"\']*prototypes/', txt))
        lfg = src_dir / "components" / "LfgBoardClient.tsx"
        if lfg.exists():
            txt = lfg.read_text(encoding="utf-8", errors="ignore")
            kb_conflict = bool(
                re.search(r"type\s+KeyboardEvent\b.*from\s+['\"]react['\"]", txt, re.S)
                and re.search(r"const\s+onKey\s*=\s*\(e:\s*KeyboardEvent\)", txt)
            )

    missing_apis = [p for p in REQUIRED_API_8 if not (repo_root / p).exists()]

    ov_js = repo_root / "overlay-app" / "ui" / "overlay.js"
    ov_sample = ov_js.exists() and ("SILVER_SAMPLE" in ov_js.read_text(encoding="utf-8", errors="ignore"))

    gen_dir = repo_root / "overlay-app" / "api" / "generated"
    under_50kb = True
    if gen_dir.exists():
        for name in ("tft.json", "lol.json", "silver-palace.json"):
            p = gen_dir / name
            if not p.exists() or p.stat().st_size >= 51200:
                under_50kb = False
    else:
        under_50kb = False

    return {
        "prototypes_import_count": proto_imports,
        "keyboard_event_conflict": kb_conflict,
        "missing_api_count": len(missing_apis),
        "missing_apis": missing_apis,
        "overlay_has_sample": ov_sample,
        "overlay_all_under_50kb": under_50kb,
    }


class Test156CUnconditionalGoGate(unittest.TestCase):
    def test_unconditional_go_when_all_criteria_met(self) -> None:
        snap = {
            "seven_gates": {g: "PASS" for g in SEVEN_GATES},
            "prototypes_import_count": 0,
            "keyboard_event_conflict": False,
            "missing_api_count": 0,
            "ananta_in_extra_apps": True,
            "html_count": 163,
            "matrix_passed": 32,
            "matrix_total": 32,
            "max_cls": 0.0274,
            "overlay_has_sample": False,
            "overlay_all_under_50kb": True,
            "broken_images": 0,
            "kpi_leaks": 0,
        }
        res = evaluate_unconditional_go(snap)
        self.assertEqual(res["verdict"], "UNCONDITIONAL_GO")
        self.assertEqual(res["blocker_count"], 0)

    def test_conditional_hold_reflects_156c_empirical_state(self) -> None:
        snap = {
            "seven_gates": {
                "static_build": "PASS",
                "core_hub_links": "PASS",
                "seo_indexing": "PASS",
                "migration_ready": "PASS",
                "overlay_bundle": "FAIL",
                "meta_deltas": "FAIL",
                "nextjs": "FAIL",
            },
            "prototypes_import_count": 14,
            "keyboard_event_conflict": True,
            "missing_api_count": 0,  # Resolved by Pickle PR #280
            "ananta_in_extra_apps": False,
            "html_count": 162,
            "matrix_passed": 30,
            "matrix_total": 32,
            "max_cls": 0.8477,
            "overlay_has_sample": True,
            "overlay_all_under_50kb": True,
            "broken_images": 0,
            "kpi_leaks": 0,
        }
        res = evaluate_unconditional_go(snap)
        self.assertEqual(res["verdict"], "STATIC_V1_GO_FULLSTACK_HOLD")
        self.assertNotIn("MISSING_API_ROUTES(0)", res["blockers"])
        self.assertIn("PROTOTYPES_IMPORTS(14)", res["blockers"])
        self.assertIn("KEYBOARDEVENT_STRICT_CONFLICT", res["blockers"])
        self.assertIn("OVERLAY_HARDCODED_SAMPLE", res["blockers"])

    def test_seven_gates_and_api_8_lists_complete(self) -> None:
        self.assertEqual(len(SEVEN_GATES), 7)
        self.assertEqual(len(REQUIRED_API_8), 8)


def main() -> int:
    parser = argparse.ArgumentParser(description="156-C UNCONDITIONAL GO gate")
    parser.add_argument("--root", type=Path, default=ROOT, help="Combined worktree root")
    parser.add_argument("--run-gate", action="store_true", help="Also invoke verify_full_release_gate.py --require-all")
    args = parser.parse_args()

    info = inspect_combined_workspace(args.root)
    if args.run_gate and (args.root / "scripts" / "verify_full_release_gate.py").exists():
        proc = subprocess.run(
            [sys.executable, "scripts/verify_full_release_gate.py", "--require-all"],
            cwd=str(args.root),
            capture_output=True,
            text=True,
        )
        info["verify_full_release_gate_exit"] = proc.returncode
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
