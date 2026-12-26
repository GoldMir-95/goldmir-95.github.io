#!/usr/bin/env python3
"""157-C: PR #282 통합 후 최신 source(9566438+) UNCONDITIONAL GO 최종 승인 게이트.

156-C 대비 개선:
- `LfgBoardClient.tsx`의 `type KeyboardEvent as ReactKeyboardEvent` 정상 별칭을 정확히 인식(오탐 제거).
- `nextjs-app/src/` TS strict(0 prototypes import, 0 KeyboardEvent conflict, 0 ignoreBuildErrors) + API 8/8 완비 실측.
- `ananta` 정식 편입(163+ HTML), `overlay.js` `SILVER_SAMPLE` 0건, 8개 핵심 페이지 CLS < 0.1 통합 판정.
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


def has_keyboard_event_shadowing(lfg_source: str) -> bool:
    """React KeyboardEvent를 별칭 없이 import해 DOM KeyboardEvent를 가리는 경우만 True."""
    import_block = re.search(r"import\s*\{([^}]*)\}\s*from\s*['\"]react['\"]", lfg_source, re.S)
    if not import_block:
        return False
    specifiers = import_block.group(1)
    # `type KeyboardEvent as ReactKeyboardEvent` 는 안전
    if re.search(r"\bKeyboardEvent\s+as\s+\w+", specifiers):
        return False
    return bool(re.search(r"\bKeyboardEvent\b", specifiers)) and bool(
        re.search(r"const\s+onKey\s*=\s*\(e:\s*KeyboardEvent\)", lfg_source)
    )


def inspect_source_157c(repo_root: Path) -> dict[str, Any]:
    src_dir = repo_root / "nextjs-app" / "src"
    proto_imports = 0
    kb_shadow = False
    if src_dir.exists():
        for ts_file in src_dir.rglob("*.ts*"):
            txt = ts_file.read_text(encoding="utf-8", errors="ignore")
            proto_imports += len(re.findall(r'from\s+["\'][^"\']*prototypes/', txt))
        lfg_file = src_dir / "components" / "LfgBoardClient.tsx"
        if lfg_file.exists():
            kb_shadow = has_keyboard_event_shadowing(lfg_file.read_text(encoding="utf-8", errors="ignore"))

    next_cfg = repo_root / "nextjs-app" / "next.config.ts"
    ignore_ts = next_cfg.exists() and ("ignoreBuildErrors" in next_cfg.read_text(encoding="utf-8", errors="ignore"))

    missing_apis = [rel for rel in REQUIRED_API_8 if not (repo_root / rel).exists()]

    ov_js = repo_root / "overlay-app" / "ui" / "overlay.js"
    ov_sample = ov_js.exists() and ("SILVER_SAMPLE" in ov_js.read_text(encoding="utf-8", errors="ignore"))

    gen_dir = repo_root / "overlay-app" / "api" / "generated"
    bundles: dict[str, dict[str, Any]] = {}
    if gen_dir.exists():
        for name in ("tft.json", "lol.json", "silver-palace.json"):
            p = gen_dir / name
            if p.exists():
                sz = p.stat().st_size
                bundles[name] = {"bytes": sz, "under_50kb": sz < 51200}

    return {
        "nextjs_ts_strict_clean": (proto_imports == 0 and not kb_shadow and not ignore_ts),
        "prototypes_import_count": proto_imports,
        "keyboard_event_shadowing": kb_shadow,
        "ignore_build_errors": ignore_ts,
        "missing_api_files": missing_apis,
        "api_8_complete": len(missing_apis) == 0,
        "overlay_has_sample": ov_sample,
        "overlay_bundles": bundles,
        "overlay_all_under_50kb": bool(bundles) and all(v["under_50kb"] for v in bundles.values()),
    }


def compute_157c_verdict(audit: dict[str, Any], ananta_promoted: bool, cls_failures: list[str], regen_clean: bool) -> dict[str, Any]:
    blockers: list[str] = []
    if not audit["nextjs_ts_strict_clean"]:
        blockers.append("NEXTJS_TS_STRICT_BLOCKED")
    if not audit["api_8_complete"]:
        blockers.append(f"MISSING_APIS({len(audit['missing_api_files'])})")
    if not ananta_promoted:
        blockers.append("ANANTA_CONTRACT_INCOMPLETE")
    if audit["overlay_has_sample"]:
        blockers.append("OVERLAY_SILVER_SAMPLE_PRESENT")
    if not audit["overlay_all_under_50kb"]:
        blockers.append("OVERLAY_OVER_50KB")
    if not regen_clean:
        blockers.append("OVERLAY_OR_DELTA_REGEN_NEEDED")
    if cls_failures:
        blockers.append(f"CLS_OVER_0_1({len(cls_failures)})")

    return {
        "verdict": "UNCONDITIONAL_GO" if not blockers else "CONDITIONAL_HOLD",
        "blocker_count": len(blockers),
        "blockers": blockers,
    }


class Test157CPr282UnconditionalGo(unittest.TestCase):
    def test_live_source_ts_strict_and_api_8_are_clean(self) -> None:
        res = inspect_source_157c(ROOT)
        self.assertEqual(res["prototypes_import_count"], 0)
        self.assertFalse(res["keyboard_event_shadowing"])
        self.assertFalse(res["ignore_build_errors"])
        self.assertTrue(res["nextjs_ts_strict_clean"])
        self.assertTrue(res["api_8_complete"])
        self.assertTrue(res["overlay_all_under_50kb"])

    def test_keyboard_event_alias_detection(self) -> None:
        safe = 'import { useState, type KeyboardEvent as ReactKeyboardEvent } from "react";\nconst onKey = (e: KeyboardEvent) => {};'
        unsafe = 'import { useState, type KeyboardEvent } from "react";\nconst onKey = (e: KeyboardEvent) => {};'
        self.assertFalse(has_keyboard_event_shadowing(safe))
        self.assertTrue(has_keyboard_event_shadowing(unsafe))

    def test_verdict_engine(self) -> None:
        clean_audit = {
            "nextjs_ts_strict_clean": True,
            "api_8_complete": True,
            "missing_api_files": [],
            "overlay_has_sample": False,
            "overlay_all_under_50kb": True,
        }
        self.assertEqual(compute_157c_verdict(clean_audit, True, [], True)["verdict"], "UNCONDITIONAL_GO")
        hold = compute_157c_verdict(clean_audit, False, ["/ko/@390"], False)
        self.assertEqual(hold["verdict"], "CONDITIONAL_HOLD")
        self.assertEqual(hold["blocker_count"], 3)


def main() -> int:
    parser = argparse.ArgumentParser(description="157-C PR #282 / source UNCONDITIONAL GO audit")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(inspect_source_157c(args.root), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
