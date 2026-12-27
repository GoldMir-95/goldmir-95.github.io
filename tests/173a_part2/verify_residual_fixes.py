#!/usr/bin/env python3
"""173-A 보완 — 결합 트리 잔여 테스트 호환 패치 3종 검증기.

세 패치는 각각 다른 열린 PR 브랜치에 있는 파일을 고친다(그 PR 들은 건드리지 않는다 — 이 저장소의
`tests/173a_part2/patches/*.patch` 로만 보관한다).

    ① PR #306 (169-A)  scripts/test_disaster_recovery.py         → tests/169a 4 failed
    ② PR #305 (166-A)  tests/166a/test_166a_ops_health_digest.py → tests/166a 2 failed
    ③ PR #291 (158-A)  tests/158a/test_158a_lol_solo_and_gate.py → tests/158a 1 failed
    ④ PR #316 (173-A)  tests/173a/test_173a_analytics_dimensions.py → tests/173a 1 failed (#307 병합 판본 route import)

사용법
-----
    # 1) 정적 검사 + 원격 git ref(있으면)에 패치 적용·컴파일 확인
    python3 tests/173a_part2/verify_residual_fixes.py --check-refs

    # 2) 결합 트리(스크래치 워크트리)에 패치를 적용하고 대상 스위트 3종을 실제로 실행
    python3 tests/173a_part2/verify_residual_fixes.py --combined-tree /path/to/combined-wt --run-tests
    (실행 뒤 패치는 자동으로 되돌린다 — `git checkout -- <3파일>`)

`--json` 을 붙이면 결과를 JSON 하나로 출력한다. 종료 코드: 모든 검사 통과(또는 ref 부재로 skip)면 0,
하나라도 실패면 1.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATCH_DIR = HERE / "patches"

PATCHES = [
    {
        "id": "169a",
        "pr": 306,
        "branch": "feat/169a-disaster-recovery-and-master-runbook",
        "head": "be637214d3d1c6f3fae784c8060a23a24532914d",
        "file": "scripts/test_disaster_recovery.py",
        "suite": "tests/169a",
        "patch": "169a_306_disaster_recovery_202_headers.patch",
        "tokens": ["okHeaders", "NO_STORE", "status: 202", "NextResponse.json(response"],
    },
    {
        "id": "166a",
        "pr": 305,
        "branch": "feat/166a-tft-buildup-i18n-ops-digest",
        "head": "90e69afc0ee83a47060ce41a237f033f816908b1",
        "file": "tests/166a/test_166a_ops_health_digest.py",
        "suite": "tests/166a",
        "patch": "166a_305_overlay_bundle_sizes.patch",
        "tokens": ["35944", "37557", "31536", "36007", "37687", "35,944 B", "9,306 B", "33,889 B"],
    },
    {
        "id": "158a",
        "pr": 291,
        "branch": "feat/158a-bundle-gate-lol-solo-cleanup",
        "head": "5a8a343cdd58c78adab07d42839907fbfd09c124",
        "file": "tests/158a/test_158a_lol_solo_and_gate.py",
        "suite": "tests/158a",
        "patch": "158a_291_env_compat_lol_baseline_state.patch",
        "tokens": ["lol_baseline_state", "recorded_previous", "PINNED_TFT_AS_OF"],
    },
    {
        "id": "173a",
        "pr": 316,
        "branch": "feat/173a-analytics-dimensions-006",
        "head": "aeb02ccc1134d388b2de8efbb7da7215a7296371",
        "file": "tests/173a/test_173a_analytics_dimensions.py",
        "suite": "tests/173a",
        "patch": "173a_316_node_harness_307_imports.patch",
        "tokens": ["cache-headers-stub", "rate-limit-stub", "CACHE_HEADERS_STUB", "RATE_LIMIT_STUB"],
    },
]


def _run(cmd: list[str], cwd: Path, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)


def patch_path(spec: dict) -> Path:
    return PATCH_DIR / spec["patch"]


def check_patch_static(spec: dict) -> dict:
    """패치 파일 존재·헤더·hunk·필수 토큰 확인."""
    p = patch_path(spec)
    errors: list[str] = []
    if not p.is_file():
        return {"id": spec["id"], "ok": False, "errors": [f"패치 파일 없음: {p}"]}
    text = p.read_text(encoding="utf-8")
    if f"--- a/{spec['file']}" not in text:
        errors.append("--- a/<file> 헤더 없음")
    if f"+++ b/{spec['file']}" not in text:
        errors.append("+++ b/<file> 헤더 없음")
    if "@@" not in text:
        errors.append("hunk 헤더(@@) 없음")
    for token in spec["tokens"]:
        if token not in text:
            errors.append(f"패치에 필수 토큰 없음: {token}")
    return {"id": spec["id"], "ok": not errors, "errors": errors}


def apply_patch_to_text(spec: dict, original: str) -> tuple[bool, str, str]:
    """원본 파일 텍스트에 패치를 `git apply --check` → `git apply` 로 적용하고 패치된 텍스트를 돌려준다."""
    with tempfile.TemporaryDirectory(prefix="173a-p2-patch-") as td:
        tmp = Path(td)
        target = tmp / spec["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(original, encoding="utf-8")
        chk = _run(["git", "apply", "--check", str(patch_path(spec))], cwd=tmp, timeout=60)
        if chk.returncode != 0:
            return False, "", (chk.stderr or chk.stdout).strip()[-500:]
        app = _run(["git", "apply", str(patch_path(spec))], cwd=tmp, timeout=60)
        if app.returncode != 0:
            return False, "", (app.stderr or app.stdout).strip()[-500:]
        return True, target.read_text(encoding="utf-8"), ""


def check_patch_against_ref(spec: dict, repo: Path) -> dict:
    """원격 브랜치 ref 가 있으면 그 판본에 패치를 적용·컴파일하고 필수 토큰을 확인한다. 없으면 skip."""
    ref = f"origin/{spec['branch']}"
    has_ref = _run(["git", "rev-parse", "--verify", "--quiet", ref], cwd=repo, timeout=30)
    if has_ref.returncode != 0:
        return {"id": spec["id"], "ok": True, "skipped": True, "reason": f"git ref 없음: {ref} (fetch 후 재실행)"}
    show = _run(["git", "show", f"{ref}:{spec['file']}"], cwd=repo, timeout=60)
    if show.returncode != 0:
        return {"id": spec["id"], "ok": False, "errors": [f"{ref}:{spec['file']} 추출 실패"]}
    ok, patched, err = apply_patch_to_text(spec, show.stdout)
    if not ok:
        return {"id": spec["id"], "ok": False, "errors": [f"패치 적용 실패: {err}"]}
    try:
        compile(patched, spec["file"], "exec")
    except SyntaxError as exc:  # pragma: no cover
        return {"id": spec["id"], "ok": False, "errors": [f"패치 결과 문법 오류: {exc}"]}
    missing = [t for t in spec["tokens"] if t not in patched]
    return {
        "id": spec["id"], "ok": not missing, "skipped": False, "ref": ref,
        "tokens_present": not missing, "errors": [f"패치 결과 토큰 누락: {t}" for t in missing],
    }


def check_combined_tree(tree: Path, run_tests: bool = True) -> dict:
    """결합 트리(스크래치 워크트리)에 패치 3종을 적용하고 대상 스위트를 실행한 뒤 원상복구한다."""
    tree = tree.resolve()
    result: dict = {"tree": str(tree), "suites": [], "applied": [], "restored": False, "ok": False, "errors": []}
    if not tree.is_dir():
        result["errors"].append("결합 트리 경로 없음")
        return result
    missing_dirs = [s["suite"] for s in PATCHES if not (tree / s["suite"]).is_dir()]
    if missing_dirs:
        result["errors"].append(f"결합 트리에 대상 스위트가 없음(병합 전?): {missing_dirs}")
        return result
    if _run(["git", "rev-parse", "--is-inside-work-tree"], cwd=tree, timeout=30).returncode != 0:
        result["errors"].append("결합 트리가 git 워크트리가 아님(원상복구 불가)")
        return result

    # 적용 전 파일이 깨끗한지 확인한다(사용자 변경을 덮지 않는다).
    dirty = _run(["git", "status", "--short", "--", *[s["file"] for s in PATCHES]], cwd=tree, timeout=30).stdout.strip()
    if dirty:
        result["errors"].append(f"대상 파일에 이미 변경이 있음 — 중단: {dirty}")
        return result

    try:
        for spec in PATCHES:
            chk = _run(["git", "apply", "--check", str(patch_path(spec))], cwd=tree, timeout=60)
            if chk.returncode != 0:
                result["errors"].append(f"{spec['id']} apply --check 실패: {(chk.stderr or chk.stdout).strip()[-400:]}")
                return result
            app = _run(["git", "apply", str(patch_path(spec))], cwd=tree, timeout=60)
            if app.returncode != 0:
                result["errors"].append(f"{spec['id']} apply 실패: {(app.stderr or app.stdout).strip()[-400:]}")
                return result
            result["applied"].append(spec["id"])

        if run_tests:
            for spec in PATCHES:
                proc = _run([sys.executable, "-m", "pytest", spec["suite"], "-q"], cwd=tree, timeout=600)
                tail = (proc.stdout or "").strip().splitlines()[-1:] or [""]
                result["suites"].append({"id": spec["id"], "suite": spec["suite"], "returncode": proc.returncode,
                                         "summary": tail[0],
                                         "stderr": (proc.stderr or "").strip()[-400:] if proc.returncode else ""})
        result["ok"] = not result["errors"] and all(s["returncode"] == 0 for s in result["suites"])
    finally:
        restore = _run(["git", "checkout", "--", *[s["file"] for s in PATCHES]], cwd=tree, timeout=60)
        result["restored"] = restore.returncode == 0
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="173-A 보완 — 결합 트리 잔여 테스트 호환 패치 검증기")
    ap.add_argument("--repo", default=str(ROOT), help="git 브랜치 ref 를 읽을 저장소 경로(기본: 이 저장소)")
    ap.add_argument("--check-refs", action="store_true", help="정적 검사 + git ref 판본에 패치 적용 확인")
    ap.add_argument("--combined-tree", default=None, help="결합 트리 스크래치 워크트리 경로")
    ap.add_argument("--run-tests", action="store_true", help="--combined-tree 와 함께: 대상 스위트 3종 실행")
    ap.add_argument("--json", action="store_true", help="JSON 출력")
    args = ap.parse_args(argv)

    out: dict = {"static": [check_patch_static(s) for s in PATCHES], "ok": True}
    if any(not r["ok"] for r in out["static"]):
        out["ok"] = False
    if args.check_refs:
        out["refs"] = [check_patch_against_ref(s, Path(args.repo).resolve()) for s in PATCHES]
        if any(not r["ok"] for r in out["refs"]):
            out["ok"] = False
    if args.combined_tree:
        out["combined"] = check_combined_tree(Path(args.combined_tree), run_tests=args.run_tests)
        if not out["combined"]["ok"]:
            out["ok"] = False

    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for r in out["static"]:
            print(f"[static] {r['id']}: {'OK' if r['ok'] else 'FAIL ' + '; '.join(r['errors'])}")
        for r in out.get("refs", []):
            if r.get("skipped"):
                print(f"[ref]    {r['id']}: SKIP — {r['reason']}")
            else:
                print(f"[ref]    {r['id']}: {'OK' if r['ok'] else 'FAIL ' + '; '.join(r['errors'])}")
        if "combined" in out:
            c = out["combined"]
            print(f"[combined] {c['tree']}: applied={c['applied']} restored={c['restored']} ok={c['ok']}")
            for s in c["suites"]:
                print(f"           {s['suite']}: rc={s['returncode']} {s['summary']}")
            for e in c["errors"]:
                print(f"           ERROR: {e}")
        print("RESULT:", "PASS" if out["ok"] else "FAIL")
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
