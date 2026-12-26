#!/usr/bin/env python3
"""155-A — NEXA 최종 통합 릴리스 원클릭 검증 게이트.

단일 명령으로 아래 7개 게이트를 **순서대로** 실행하고 요약 표(텍스트/JSON)와
종료 코드를 돌려줍니다. 실패한 게이트가 있어도 나머지 게이트는 계속 실행해
전체 상태를 한 번에 보여줍니다.

게이트 (지시서 155-A 전 항목)
  1. 정적 빌드      scripts/build.py --clean (--skip-build 로 생략) → scripts/check_build.py
                    → tests/run_js_tests.py → scripts/verify_images.py (없으면 tests/verify_images.py)
  2. 링크 감사      scripts/audit_core_hub_links.py --strict
  3. SEO 색인       scripts/check_seo_indexing.py
  4. 이관 준비      scripts/verify_nextjs_migration_ready.py
  5. 오버레이 번들  scripts/build_overlay_bundle.py --check
  6. 패치 델타      scripts/compute_meta_deltas.py --check
  7. nextjs-app     npx tsc --noEmit & npm run build (nextjs-app/package.json 존재 시 · --skip-nextjs)
  ↑ 2~7 은 아직 `source` 에 병합되지 않았으면 NOT_PRESENT_SKIP 으로 정직하게 표기합니다.

종료 코드
  0 = GO        실행 대상 게이트 전부 통과 (스킵·미설치·미병합 0)
  1 = NO-GO     하나 이상 FAIL · 또는 --require-all 에서 누락/스킵/미설치 존재
  2 = 선택 스킵/미설치 안내   실패 0 이지만 --skip-build/--skip-nextjs 스킵 ·
                              node/npm 미설치 · 아직 병합 전 도구(NOT_PRESENT_SKIP)가 있음

사용 예
  python3 scripts/verify_full_release_gate.py
  python3 scripts/verify_full_release_gate.py --skip-build --skip-nextjs
  python3 scripts/verify_full_release_gate.py --require-all --json-out reports/release-gate.json
  python3 scripts/verify_full_release_gate.py --dry-run
  python3 scripts/verify_full_release_gate.py --restore-dist
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from pathlib import Path

TASK_ID = "155-A"
SCHEMA = "nexa.full-release-gate.v1"

EXIT_GO = 0
EXIT_NO_GO = 1
EXIT_PARTIAL = 2

ST_PASS = "PASS"
ST_FAIL = "FAIL"
ST_NOT_PRESENT = "NOT_PRESENT_SKIP"
ST_SKIPPED = "SKIPPED"
ST_NOT_INSTALLED = "NOT_INSTALLED"
ST_PLANNED = "PLANNED"
ST_PARTIAL = "PARTIAL"

SKIP_LIKE = (ST_NOT_PRESENT, ST_SKIPPED, ST_NOT_INSTALLED, ST_PARTIAL)
TAIL_LINES = 25

DECISION_GO = "GO"
DECISION_NO_GO = "NO-GO"
DECISION_PARTIAL = "GO_PARTIAL"
DECISION_DRY_RUN = "DRY-RUN"

GATE_ORDER = (
    "static_build",
    "link_audit",
    "seo_indexing",
    "migration_ready",
    "overlay_bundle",
    "meta_deltas",
    "nextjs",
)

GATE_TITLES = {
    "static_build": "정적 빌드",
    "link_audit": "링크 감사",
    "seo_indexing": "SEO 색인",
    "migration_ready": "이관 준비",
    "overlay_bundle": "오버레이 번들",
    "meta_deltas": "패치 델타",
    "nextjs": "nextjs-app 검증",
}

RESTORE_HINT = "git checkout HEAD -- dist && git clean -fd -- dist  (또는 이 스크립트에 --restore-dist)"


# --------------------------------------------------------------------------- 공통 유틸
def _now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def _display_width(text: str) -> int:
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def _pad(text: str, width: int) -> str:
    text = str(text)
    return text + " " * max(0, width - _display_width(text))


def _truncate(text: str, width: int) -> str:
    text = str(text)
    if _display_width(text) <= width:
        return text
    out = ""
    used = 0
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        if used + w > width - 1:
            break
        out += ch
        used += w
    return out + "…"


def _tail(text: str, lines: int = TAIL_LINES) -> str:
    rows = [line.rstrip() for line in (text or "").splitlines() if line.strip()]
    if not rows:
        return ""
    return "\n".join(rows[-lines:])


def _git_info(root: Path) -> dict:
    info = {"head": None, "branch": None, "is_repo": False}
    if not (root / ".git").exists():
        return info
    info["is_repo"] = True
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short=8", "HEAD"],
            capture_output=True, text=True, timeout=15,
        )
        if head.returncode == 0:
            info["head"] = head.stdout.strip()
        br = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=15,
        )
        if br.returncode == 0:
            info["branch"] = br.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def _dist_status(root: Path) -> list[str] | None:
    """`git status --porcelain -- dist` 행 목록. git 저장소가 아니면 None."""
    if not (root / ".git").exists():
        return None
    try:
        r = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--", "dist"],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sorted(line for line in r.stdout.splitlines() if line.strip())


def _restore_dist(root: Path) -> dict:
    """dist/ 를 git HEAD 상태로 되돌린다 (추적 파일 복원 + 미추적 산출물 삭제)."""
    out = {"attempted": True, "ok": False, "detail": ""}
    if not (root / ".git").exists():
        out["detail"] = "git 저장소가 아니라 dist 를 복원할 수 없음"
        return out
    try:
        co = subprocess.run(
            ["git", "-C", str(root), "checkout", "HEAD", "--", "dist"],
            capture_output=True, text=True, timeout=120,
        )
        cl = subprocess.run(
            ["git", "-C", str(root), "clean", "-fdq", "--", "dist"],
            capture_output=True, text=True, timeout=120,
        )
        after = _dist_status(root)
        out["ok"] = (co.returncode == 0 and cl.returncode == 0 and after == [])
        out["detail"] = (co.stderr.strip() or cl.stderr.strip()
                         or ("복원 완료 — dist 변경 0" if out["ok"] else "복원 후에도 변경 잔존"))
    except (OSError, subprocess.SubprocessError) as exc:  # pragma: no cover - 방어
        out["detail"] = f"복원 실패: {exc}"
    return out


# --------------------------------------------------------------------------- 게이트 정의
def _script_step(step_id: str, title: str, scripts: list[str], args: list[str] | None = None,
                 *, optional: bool = False, skip_reason: str | None = None) -> dict:
    return {
        "id": step_id,
        "title": title,
        "kind": "script",
        "scripts": list(scripts),
        "args": list(args or []),
        "optional": optional,
        "skip_reason": skip_reason,
    }


def _exec_step(step_id: str, title: str, cmd: list[str], requires: str,
               *, cwd: str = "nextjs-app", skip_reason: str | None = None) -> dict:
    return {
        "id": step_id,
        "title": title,
        "kind": "exec",
        "cmd": list(cmd),
        "requires": requires,
        "cwd": cwd,
        "optional": False,
        "skip_reason": skip_reason,
    }


def build_gates(*, skip_build: bool = False, skip_nextjs: bool = False) -> list[dict]:
    """7개 게이트 명세를 순서대로 만든다 (파일 존재 여부는 실행 단계에서 판정)."""
    gates: list[dict] = [
        {
            "id": "static_build",
            "title": GATE_TITLES["static_build"],
            "optional": False,
            "steps": [
                _script_step("build", "정적 빌드(--clean)", ["scripts/build.py"], ["--clean"],
                             optional=False,
                             skip_reason="--skip-build" if skip_build else None),
                _script_step("check_build", "빌드 검사", ["scripts/check_build.py"], optional=False),
                _script_step("js_tests", "JS 테스트", ["tests/run_js_tests.py"], optional=False),
                _script_step("verify_images", "이미지 검증",
                             ["scripts/verify_images.py", "tests/verify_images.py"], optional=True),
            ],
        },
        {
            "id": "link_audit",
            "title": GATE_TITLES["link_audit"],
            "optional": True,
            "steps": [_script_step("audit_core_hub_links", "3대 허브 링크 감사(--strict)",
                                   ["scripts/audit_core_hub_links.py"], ["--strict"], optional=True)],
        },
        {
            "id": "seo_indexing",
            "title": GATE_TITLES["seo_indexing"],
            "optional": True,
            "steps": [_script_step("check_seo_indexing", "SEO 색인 점검",
                                   ["scripts/check_seo_indexing.py"], optional=True)],
        },
        {
            "id": "migration_ready",
            "title": GATE_TITLES["migration_ready"],
            "optional": True,
            "steps": [_script_step("verify_nextjs_migration_ready", "Next.js 이관 사전 게이트",
                                   ["scripts/verify_nextjs_migration_ready.py"], optional=True)],
        },
        {
            "id": "overlay_bundle",
            "title": GATE_TITLES["overlay_bundle"],
            "optional": True,
            "steps": [_script_step("build_overlay_bundle", "오버레이 경량 번들 검증(--check)",
                                   ["scripts/build_overlay_bundle.py"], ["--check"], optional=True)],
        },
        {
            "id": "meta_deltas",
            "title": GATE_TITLES["meta_deltas"],
            "optional": True,
            "steps": [_script_step("compute_meta_deltas", "패치 변동 델타 검증(--check)",
                                   ["scripts/compute_meta_deltas.py"], ["--check"], optional=True)],
        },
        {
            "id": "nextjs",
            "title": GATE_TITLES["nextjs"],
            "optional": True,
            "pkg": "nextjs-app/package.json",
            "skip_reason": "--skip-nextjs" if skip_nextjs else None,
            "steps": [
                _exec_step("tsc", "npx tsc --noEmit", ["npx", "tsc", "--noEmit"], "npx",
                           skip_reason="--skip-nextjs" if skip_nextjs else None),
                _exec_step("build", "npm run build", ["npm", "run", "build"], "npm",
                           skip_reason="--skip-nextjs" if skip_nextjs else None),
            ],
        },
    ]
    order = {gid: i for i, gid in enumerate(GATE_ORDER)}
    gates.sort(key=lambda g: order.get(g["id"], 999))
    return gates


# --------------------------------------------------------------------------- 실행
def _empty_step(step: dict, *, cwd: str) -> dict:
    return {
        "id": step["id"],
        "title": step["title"],
        "status": None,
        "cmd": step.get("cmd"),
        "cwd": cwd,
        "script": None,
        "exit_code": None,
        "duration_s": 0.0,
        "reason": "",
        "missing_scripts": [],
        "output_tail": "",
    }


def _process_step(step: dict, root: Path, opts: dict) -> dict:
    cwd_rel = step.get("cwd", ".")
    res = _empty_step(step, cwd=cwd_rel)

    if step.get("skip_reason"):
        res["status"] = ST_SKIPPED
        res["reason"] = f"{step['skip_reason']} 로 건너뜀"
        res["cmd"] = step.get("cmd") or (
            [step["scripts"][0], *step["args"]] if step.get("scripts") else None)
        return res

    if step["kind"] == "script":
        found = None
        for rel in step["scripts"]:
            if (root / rel).is_file():
                found = rel
                break
        if found is None:
            res["missing_scripts"] = list(step["scripts"])
            res["cmd"] = [step["scripts"][0], *step["args"]]
            if step.get("optional", True):
                res["status"] = ST_NOT_PRESENT
                res["reason"] = "스크립트 없음(아직 병합 전): " + " · ".join(step["scripts"])
            else:
                res["status"] = ST_FAIL
                res["reason"] = "핵심 스크립트 누락: " + " · ".join(step["scripts"])
            return res
        res["script"] = found
        display_cmd = [found, *step["args"]]
        actual_cmd = [sys.executable, str(root / found), *step["args"]]
    else:  # exec (npx / npm)
        exe = step["requires"]
        path = shutil.which(exe)
        res["cmd"] = list(step["cmd"])
        if path is None:
            res["status"] = ST_NOT_INSTALLED
            res["reason"] = f"{exe} 미설치 (PATH 에 없음)"
            return res
        display_cmd = list(step["cmd"])
        actual_cmd = [path, *step["cmd"][1:]]

    res["cmd"] = display_cmd
    if opts["dry_run"]:
        res["status"] = ST_PLANNED
        res["reason"] = "dry-run — 실행하지 않음"
        return res

    cwd = root / cwd_rel
    started = time.monotonic()
    try:
        proc = subprocess.run(
            actual_cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=opts["timeout"],
        )
        res["duration_s"] = round(time.monotonic() - started, 2)
        res["exit_code"] = proc.returncode
        combined = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
        res["output_tail"] = _tail(combined)
        if proc.returncode == 0:
            res["status"] = ST_PASS
        else:
            res["status"] = ST_FAIL
            res["reason"] = f"종료 코드 {proc.returncode}"
    except subprocess.TimeoutExpired as exc:
        res["duration_s"] = round(time.monotonic() - started, 2)
        res["status"] = ST_FAIL
        res["exit_code"] = None
        res["reason"] = f"타임아웃 {opts['timeout']}초 초과"
        out = exc.stdout or ""
        err = exc.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        res["output_tail"] = _tail(out + "\n" + err)
    except FileNotFoundError:
        res["status"] = ST_NOT_INSTALLED
        res["reason"] = f"실행 파일 없음: {actual_cmd[0]}"
    except OSError as exc:  # pragma: no cover - 방어
        res["duration_s"] = round(time.monotonic() - started, 2)
        res["status"] = ST_FAIL
        res["reason"] = f"실행 오류: {exc}"
    return res


def _aggregate_steps(statuses: list[str]) -> str:
    if ST_FAIL in statuses:
        return ST_FAIL
    if not statuses:
        return ST_SKIPPED
    if all(s == ST_PASS for s in statuses):
        return ST_PASS
    if ST_PLANNED in statuses:
        return ST_PLANNED
    if all(s == ST_SKIPPED for s in statuses):
        return ST_SKIPPED
    if all(s == ST_NOT_PRESENT for s in statuses):
        return ST_NOT_PRESENT
    if all(s == ST_NOT_INSTALLED for s in statuses):
        return ST_NOT_INSTALLED
    return ST_PARTIAL


def _process_gate(gate: dict, root: Path, opts: dict) -> dict:
    g = {
        "id": gate["id"],
        "title": gate["title"],
        "status": None,
        "duration_s": 0.0,
        "reason": "",
        "missing_tools": [],
        "steps": [],
    }

    # nextjs-app 처럼 패키지 파일 존재가 게이트 선행 조건인 경우
    if gate.get("pkg") and not gate.get("skip_reason") and not (root / gate["pkg"]).is_file():
        reason = f"{gate['pkg']} 없음(아직 병합 전)"
        g["status"] = ST_NOT_PRESENT
        g["reason"] = reason
        g["missing_tools"] = [gate["pkg"]]
        for step in gate["steps"]:
            row = _empty_step(step, cwd=step.get("cwd", "."))
            row["status"] = ST_NOT_PRESENT
            row["cmd"] = step.get("cmd")
            row["reason"] = reason
            g["steps"].append(row)
        return g

    started = time.monotonic()
    for step in gate["steps"]:
        g["steps"].append(_process_step(step, root, opts))
    g["duration_s"] = round(time.monotonic() - started, 2)

    g["status"] = _aggregate_steps([s["status"] for s in g["steps"]])
    missing: list[str] = []
    for step in g["steps"]:
        for rel in step.get("missing_scripts") or []:
            if rel not in missing:
                missing.append(rel)
    g["missing_tools"] = missing

    if g["status"] == ST_NOT_PRESENT:
        g["reason"] = "아직 병합 전 도구: " + " · ".join(missing)
    elif g["status"] == ST_SKIPPED:
        g["reason"] = next((s["reason"] for s in g["steps"] if s["reason"]), "건너뜀")
    elif g["status"] == ST_NOT_INSTALLED:
        g["reason"] = next((s["reason"] for s in g["steps"] if s["status"] == ST_NOT_INSTALLED), "미설치")
    elif g["status"] == ST_PARTIAL:
        skipped = [f"{s['id']}({s['status']})" for s in g["steps"] if s["status"] != ST_PASS]
        g["reason"] = "일부 건너뜀: " + ", ".join(skipped)
    return g


def _decide(gates: list[dict], *, require_all: bool, dry_run: bool) -> tuple[str, int, list[str]]:
    blockers = [g for g in gates if g["status"] != ST_PASS]
    fails = [g for g in gates if g["status"] == ST_FAIL]
    skip_like = [g for g in gates if g["status"] in SKIP_LIKE]

    if dry_run:
        reasons: list[str] = ["dry-run — 명령은 실행하지 않고 계획만 출력"]
        if require_all and blockers:
            reasons.append("--require-all: 실행 불가/누락 게이트 " + ", ".join(
                f"{g['id']}({g['status']})" for g in blockers))
            return DECISION_DRY_RUN, EXIT_NO_GO, reasons
        return DECISION_DRY_RUN, EXIT_GO, reasons

    if fails:
        return DECISION_NO_GO, EXIT_NO_GO, [
            "실패 게이트: " + ", ".join(f"{g['id']}({g['status']})" for g in fails)
        ]
    if require_all and blockers:
        return DECISION_NO_GO, EXIT_NO_GO, [
            "--require-all: GO 요건 미충족 — " + ", ".join(
                f"{g['id']}({g['status']})" for g in blockers)
        ]
    if skip_like:
        return DECISION_PARTIAL, EXIT_PARTIAL, [
            "실패 0 · 선택 스킵/미설치/미병합 안내: " + ", ".join(
                f"{g['id']}({g['status']})" for g in skip_like)
        ]
    return DECISION_GO, EXIT_GO, ["모든 게이트 통과"]


# --------------------------------------------------------------------------- 출력
DECISION_TEXT = {
    DECISION_GO: "GO (exit 0) — 모든 게이트 통과",
    DECISION_NO_GO: "NO-GO (exit 1) — 릴리스 불가",
    DECISION_PARTIAL: "부분 검증 (exit 2) — 실패 0 · 선택 스킵/미설치/미병합 안내 있음",
    DECISION_DRY_RUN: "DRY-RUN — 계획만 출력",
}


def _render_text(report: dict) -> str:
    lines: list[str] = []
    lines.append("=" * 88)
    lines.append(f"[{TASK_ID}] NEXA 최종 통합 릴리스 게이트 — 요약")
    lines.append(f"  root : {report['root']}")
    git = report.get("git") or {}
    if git.get("is_repo"):
        lines.append(f"  git  : {git.get('branch')} @ {git.get('head')}")
    m = report["mode"]
    lines.append(
        "  모드 : skip_build=%d · skip_nextjs=%d · require_all=%d · dry_run=%d · restore_dist=%d"
        % (m["skip_build"], m["skip_nextjs"], m["require_all"], m["dry_run"], m["restore_dist"])
    )
    lines.append("-" * 88)

    w_idx, w_gate, w_status, w_time = 3, 30, 18, 8
    lines.append(
        _pad("#", w_idx) + " " + _pad("게이트", w_gate) + " " +
        _pad("상태", w_status) + " " + _pad("시간", w_time) + " 요약"
    )
    for i, g in enumerate(report["gates"], start=1):
        steps = g["steps"]
        passed = sum(1 for s in steps if s["status"] == ST_PASS)
        if g["status"] == ST_PASS:
            detail = f"{passed}/{len(steps)} 통과"
        elif g["status"] == ST_FAIL:
            bad = [s["id"] for s in steps if s["status"] == ST_FAIL]
            detail = "실패: " + ", ".join(bad)
        else:
            detail = g.get("reason") or ""
        gate_label = f"{g['id']} · {g['title']}"
        lines.append(
            _pad(i, w_idx) + " " + _pad(_truncate(gate_label, w_gate), w_gate) + " " +
            _pad(g["status"], w_status) + " " +
            _pad(f"{g['duration_s']:.1f}s" if g["duration_s"] else "-", w_time) + " " +
            detail
        )

    lines.append("-" * 88)
    counts = report["summary"]
    lines.append(
        "게이트 집계: PASS %d · FAIL %d · NOT_PRESENT_SKIP %d · SKIPPED %d · "
        "NOT_INSTALLED %d · PARTIAL %d · PLANNED %d (총 %d)"
        % (counts["pass"], counts["fail"], counts["not_present_skip"], counts["skipped"],
           counts["not_installed"], counts["partial"], counts["planned"], counts["total"])
    )
    if report.get("missing_tools"):
        lines.append("미병합/누락 도구: " + ", ".join(report["missing_tools"]))
    lines.append("")
    lines.append("판정: " + DECISION_TEXT.get(report["decision"], report["decision"]))
    for reason in report.get("reasons", []):
        lines.append("  · " + reason)
    lines.append(f"종료 코드: {report['exit_code']} · 총 소요 {report['elapsed_s']:.1f}s")

    # 상세
    lines.append("")
    lines.append("[상세]")
    for i, g in enumerate(report["gates"], start=1):
        lines.append(f" {i}. {g['id']} ({g['title']}) — {g['status']}")
        for s in g["steps"]:
            cmd_txt = " ".join(s.get("cmd") or []) if isinstance(s.get("cmd"), list) else ""
            extra = s.get("reason") or ""
            lines.append(
                "    - " + _pad(s["status"], 16) + " " + _pad(s["id"], 30) +
                f"{s['duration_s']:.2f}s  {cmd_txt}" + (f"   [{extra}]" if extra else "")
            )
            if s["status"] == ST_FAIL and s.get("output_tail"):
                lines.append("      └ 출력 마지막 줄:")
                for row in s["output_tail"].splitlines():
                    lines.append("        " + row)

    dist = report.get("dist") or {}
    if dist.get("checked"):
        lines.append("")
        if dist.get("dirty"):
            lead = "실행 후 dist/ 변경" if dist.get("changed_by_run") else "dist/ 에 기존 변경(빌드 산출물)"
            lines.append(f"[dist 안내] {lead} {dist.get('after_count', 0)}건 — 커밋하지 마세요. 복원: {RESTORE_HINT}")
            if dist.get("restore_attempted"):
                ok = "성공" if dist.get("restore_ok") else "실패"
                lines.append(f"[dist 복원] --restore-dist {ok}: {dist.get('restore_detail', '')}")
        else:
            lines.append("[dist 안내] dist/ 변경 0건 (HEAD 와 동일)")
    lines.append("=" * 88)
    return "\n".join(lines)


# --------------------------------------------------------------------------- main
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(
        description="155-A NEXA 최종 통합 릴리스 원클릭 검증 게이트",
    )
    ap.add_argument("--root", default=str(default_root), help="저장소 루트 (기본: 이 스크립트의 상위)")
    ap.add_argument("--skip-build", action="store_true", help="scripts/build.py --clean 생략 (현재 dist 로 검사)")
    ap.add_argument("--skip-nextjs", action="store_true", help="nextjs-app 검증(npx tsc · npm run build) 생략")
    ap.add_argument("--require-all", action="store_true",
                    help="7개 게이트 전부가 실제로 실행·통과해야 GO (누락/스킵/미설치 → NO-GO exit 1)")
    ap.add_argument("--json-out", default=None, help="JSON 리포트 저장 경로")
    ap.add_argument("--dry-run", action="store_true", help="명령을 실행하지 않고 존재·계획만 출력")
    ap.add_argument("--restore-dist", action="store_true", help="실행 후 dist/ 를 git HEAD 상태로 복원")
    ap.add_argument("--timeout", type=int, default=900, help="단계별 타임아웃(초, 기본 900)")
    ap.add_argument("--verbose", "-v", action="store_true", help="통과한 단계의 출력 끝도 표시")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    try:  # Windows 콘솔 인코딩 방어
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # pragma: no cover
        pass

    ns = parse_args(argv)
    root = Path(ns.root).resolve()
    opts = {
        "dry_run": bool(ns.dry_run),
        "timeout": int(ns.timeout),
    }
    started = time.monotonic()

    if not (root / "scripts").is_dir():
        print(f"[{TASK_ID}] 저장소 루트로 보이지 않습니다: {root} (scripts/ 없음)", file=sys.stderr)
        return EXIT_NO_GO

    dist_before = _dist_status(root)
    git_info = _git_info(root)
    gates_spec = build_gates(skip_build=ns.skip_build, skip_nextjs=ns.skip_nextjs)

    print(f"[{TASK_ID}] NEXA 최종 통합 릴리스 게이트 — 실행 시작 (root={root})")
    gate_results: list[dict] = []
    for gi, gate in enumerate(gates_spec, start=1):
        gr = _process_gate(gate, root, opts)
        gate_results.append(gr)
        for s in gr["steps"]:
            cmd_txt = " ".join(s.get("cmd") or []) if isinstance(s.get("cmd"), list) else ""
            print(f"  [{gi}/{len(gates_spec)}] {s['id']:<30} {s['status']:<16} {s['duration_s']:5.2f}s  {cmd_txt}")
            extra = s.get("reason") or ""
            if s["status"] != ST_PASS and extra:
                print(f"        └ {extra}")
            show_tail = (s["status"] == ST_FAIL and s.get("output_tail")) or (
                ns.verbose and s.get("output_tail"))
            if show_tail:
                for row in s["output_tail"].splitlines():
                    print("        | " + row)

    decision, exit_code, reasons = _decide(gate_results, require_all=ns.require_all, dry_run=ns.dry_run)

    dist_after = _dist_status(root)
    dist_info: dict = {"checked": dist_after is not None, "dirty": False, "before_count": 0,
                       "after_count": 0, "changed_by_run": False, "restored": False,
                       "restore_attempted": False, "restore_ok": None, "restore_detail": "",
                       "restore_hint": RESTORE_HINT}
    if dist_after is not None:
        before = dist_before or []
        dist_info["before_count"] = len(before)
        dist_info["after_count"] = len(dist_after)
        dist_info["dirty"] = len(dist_after) > 0
        dist_info["changed_by_run"] = dist_after != before
        if ns.restore_dist and dist_info["dirty"] and not ns.dry_run:
            rr = _restore_dist(root)
            dist_info["restore_attempted"] = rr["attempted"]
            dist_info["restore_ok"] = rr["ok"]
            dist_info["restore_detail"] = rr["detail"]
            dist_info["restored"] = bool(rr["ok"])
            final_rows = _dist_status(root) or []
            dist_info["after_count"] = len(final_rows)
            dist_info["dirty"] = len(final_rows) > 0

    statuses = [g["status"] for g in gate_results]
    counter = Counter(statuses)
    summary = {
        "pass": counter.get(ST_PASS, 0),
        "fail": counter.get(ST_FAIL, 0),
        "not_present_skip": counter.get(ST_NOT_PRESENT, 0),
        "skipped": counter.get(ST_SKIPPED, 0),
        "not_installed": counter.get(ST_NOT_INSTALLED, 0),
        "partial": counter.get(ST_PARTIAL, 0),
        "planned": counter.get(ST_PLANNED, 0),
        "total": len(gate_results),
    }
    missing_tools: list[str] = []
    for g in gate_results:
        for item in g.get("missing_tools") or []:
            if item not in missing_tools:
                missing_tools.append(item)

    report = {
        "schema": SCHEMA,
        "task": TASK_ID,
        "generated_at": _now_iso(),
        "root": str(root),
        "git": git_info,
        "mode": {
            "skip_build": bool(ns.skip_build),
            "skip_nextjs": bool(ns.skip_nextjs),
            "require_all": bool(ns.require_all),
            "dry_run": bool(ns.dry_run),
            "restore_dist": bool(ns.restore_dist),
            "timeout_s": int(ns.timeout),
        },
        "decision": decision,
        "exit_code": exit_code,
        "reasons": reasons,
        "summary": summary,
        "missing_tools": missing_tools,
        "gates": gate_results,
        "dist": dist_info,
        "elapsed_s": round(time.monotonic() - started, 2),
    }

    print()
    print(_render_text(report))

    if ns.json_out:
        out_path = Path(ns.json_out)
        if not out_path.is_absolute():
            out_path = Path.cwd() / out_path
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"[{TASK_ID}] JSON 리포트 저장: {out_path}")
        except OSError as exc:
            print(f"[{TASK_ID}] JSON 리포트 저장 실패: {exc}", file=sys.stderr)
            return EXIT_NO_GO if exit_code == EXIT_GO else exit_code

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
