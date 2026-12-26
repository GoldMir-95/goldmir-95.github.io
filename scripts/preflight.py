#!/usr/bin/env python3
"""NEXA 원클릭 프리커밋 검증기 (다음 작업자/AI용).

커밋 전에 필수 검증 4종 + 정적 코드 품질 가드 + 금지 파일 스테이징 검사를 한 번에 실행합니다.

사용법:
  python3 scripts/preflight.py                  # 5종 검증 실행
  python3 scripts/preflight.py --restore-dist   # 검증 통과 후 dist/ 자동 원복
  python3 scripts/preflight.py --strict-quality # 경고(unsafe onerror·bare 1fr)까지 엄격 차단
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN_STAGED_PREFIXES = (
    "dist/",
    ".github/workflows/",
)


def run_step(label: str, cmd: list[str]) -> bool:
    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    dt = time.monotonic() - t0
    ok = proc.returncode == 0
    status = "PASS" if ok else f"FAIL({proc.returncode})"
    lines = [ln for ln in (proc.stdout + "\n" + proc.stderr).splitlines() if ln.strip()]
    tail = lines[-1] if lines else ""
    print(f"[{status:7}] {label:22} ({dt:5.2f}s)  {tail}")
    if not ok:
        for ln in lines[-12:]:
            print(f"    | {ln}")
    return ok


def check_forbidden_staged() -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return []
    bad = []
    for path in proc.stdout.splitlines():
        if any(path.startswith(pref) for pref in FORBIDDEN_STAGED_PREFIXES):
            bad.append(path)
    return bad


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXA one-command pre-commit preflight")
    parser.add_argument("--restore-dist", action="store_true", help="Restore dist/ after passing")
    parser.add_argument("--strict-quality", action="store_true", help="Run verify_site_quality.py --strict")
    args = parser.parse_args()

    bad_staged = check_forbidden_staged()
    if bad_staged:
        print(f"[BLOCK  ] 금지 파일이 git stage에 포함됨 ({len(bad_staged)}건): {', '.join(bad_staged[:5])}")
        print("          해제: git reset HEAD -- dist .github/workflows")
        return 1

    quality_cmd = [sys.executable, "tests/verify_site_quality.py"]
    if args.strict_quality:
        quality_cmd.append("--strict")

    steps = [
        ("1. build --clean", [sys.executable, "scripts/build.py", "--clean"]),
        ("2. check_build", [sys.executable, "scripts/check_build.py"]),
        ("3. run_js_tests", [sys.executable, "-W", "error", "tests/run_js_tests.py"]),
        ("4. verify_images", [sys.executable, "tests/verify_images.py"]),
        ("5. site_quality", quality_cmd),
    ]

    all_ok = True
    for label, cmd in steps:
        if not run_step(label, cmd):
            all_ok = False
            break

    if all_ok and args.restore_dist:
        subprocess.run(["git", "checkout", "--", "dist"], cwd=str(ROOT), check=False)
        subprocess.run(["git", "clean", "-fd", "dist"], cwd=str(ROOT), stdout=subprocess.DEVNULL, check=False)
        print("[CLEAN  ] dist/ 원복 완료 (커밋 제외 보장)")

    print("[PREFLIGHT]", "ALL PASS — 커밋 가능" if all_ok else "FAILED — 위 오류를 먼저 수정하세요")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
