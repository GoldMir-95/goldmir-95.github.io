"""155-A — 최종 통합 릴리스 원클릭 게이트 · 10분 런칭 체크리스트 테스트.

검증 범위
  1. scripts/verify_full_release_gate.py — 게이트 구성(지시서 155-A 7개)·CLI·종료 코드
     (0=GO / 1=NO-GO / 2=선택 스킵·미설치 안내) · --dry-run · --json-out · --require-all ·
     가짜 통과/실패 스텁 스크립트 실행 · --skip-build/--skip-nextjs · dist 안내·복원
  2. docs/155a-10min-launch-checklist.md — 필수 6단계 순서 · SQL 001~005 적용 순서 ·
     실제 env 이름 · M:O 대신 K1:M1(파서 계약) · 비밀값 0건
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify_full_release_gate.py"
DOC = ROOT / "docs" / "155a-10min-launch-checklist.md"

GATE_IDS = [
    "static_build",
    "link_audit",
    "seo_indexing",
    "migration_ready",
    "overlay_bundle",
    "meta_deltas",
    "nextjs",
]

STUB_SCRIPT = """#!/usr/bin/env python3
import os, sys
name = os.path.basename(__file__)
args = " ".join(sys.argv[1:])
print("STUB_OK " + name + " " + args)
log = os.environ.get("GATE_STUB_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(name + "\\t" + args + "\\t" + os.path.basename(os.getcwd()) + "\\n")
fail = os.environ.get("GATE_FAIL_STEP", "")
if fail and fail in name:
    print("STUB_FAIL_MARKER " + name)
    sys.exit(3)
if os.environ.get("GATE_MODIFY_DIST") == "1" and name == "build.py":
    os.makedirs("dist", exist_ok=True)
    with open(os.path.join("dist", "a.txt"), "w", encoding="utf-8") as f:
        f.write("changed-by-stub\\n")
    with open(os.path.join("dist", "new.txt"), "w", encoding="utf-8") as f:
        f.write("new-file\\n")
sys.exit(0)
"""

STUB_BIN = """#!/bin/sh
echo "STUB_BIN $(basename "$0") $@" 
echo "$(basename "$0")\t$@\t$(basename "$(pwd)")\t$(pwd)" >> "$GATE_STUB_LOG"
exit 0
"""


# --------------------------------------------------------------------------- helpers
def run_gate(args: list[str], *, env: dict | None = None, cwd: Path | None = None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=full_env, cwd=str(cwd or ROOT),
    )


def _write_exec(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


CORE_SCRIPTS = [
    "scripts/build.py",
    "scripts/check_build.py",
    "tests/run_js_tests.py",
]
OPTIONAL_SCRIPTS = [
    "scripts/audit_core_hub_links.py",
    "scripts/check_seo_indexing.py",
    "scripts/verify_nextjs_migration_ready.py",
    "scripts/build_overlay_bundle.py",
    "scripts/compute_meta_deltas.py",
]


def make_fake_repo(tmp_path: Path, *, optional: bool = True, verify_images: str = "scripts",
                   nextjs: bool = True, bins: bool = True) -> tuple[Path, Path, Path]:
    """가짜 저장소 루트 + 스텁 로그 + 가짜 bin(PATH) 을 만든다."""
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    log = tmp_path / "stub.log"
    log.write_text("", encoding="utf-8")

    for rel in CORE_SCRIPTS:
        _write_exec(repo / rel, STUB_SCRIPT)
    if verify_images == "scripts":
        _write_exec(repo / "scripts" / "verify_images.py", STUB_SCRIPT)
    elif verify_images == "tests":
        _write_exec(repo / "tests" / "verify_images.py", STUB_SCRIPT)
    if optional:
        for rel in OPTIONAL_SCRIPTS:
            _write_exec(repo / rel, STUB_SCRIPT)
    if nextjs:
        (repo / "nextjs-app").mkdir()
        (repo / "nextjs-app" / "package.json").write_text('{"name":"stub"}', encoding="utf-8")

    bindir = tmp_path / "bin"
    bindir.mkdir()
    if bins:
        for name in ("npx", "npm"):
            _write_exec(bindir / name, STUB_BIN)
    return repo, log, bindir


def base_env(log: Path, bindir: Path, **extra: str) -> dict:
    env = os.environ.copy()
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    env["GATE_STUB_LOG"] = str(log)
    env.update(extra)
    return env


def parse_log(log: Path) -> list[tuple[str, str, str]]:
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            out.append((parts[0], parts[1], parts[2]))
    return out


def load_module():
    spec = importlib.util.spec_from_file_location("verify_full_release_gate_155a", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


# --------------------------------------------------------------------------- 1. 산출물·게이트 계약
def test_files_exist_and_script_compiles():
    assert SCRIPT.is_file(), "scripts/verify_full_release_gate.py 누락"
    assert DOC.is_file(), "docs/155a-10min-launch-checklist.md 누락"
    compile(SCRIPT.read_text(encoding="utf-8"), str(SCRIPT), "exec")
    compile(Path(__file__).read_text(encoding="utf-8"), __file__, "exec")


def test_help_lists_all_cli_options():
    r = run_gate(["--help"])
    assert r.returncode == 0, r.stderr
    for flag in ("--skip-build", "--skip-nextjs", "--require-all", "--json-out",
                 "--dry-run", "--restore-dist", "--root", "--timeout", "--verbose"):
        assert flag in r.stdout, flag


def test_gate_definitions_match_brief():
    mod = load_module()
    gates = mod.build_gates()
    assert [g["id"] for g in gates] == GATE_IDS

    by_id = {g["id"]: g for g in gates}
    # 1. 정적 빌드: build.py --clean → check_build.py → tests/run_js_tests.py → verify_images(존재 시)
    sb = by_id["static_build"]["steps"]
    assert [s["id"] for s in sb] == ["build", "check_build", "js_tests", "verify_images"]
    assert sb[0]["scripts"] == ["scripts/build.py"] and sb[0]["args"] == ["--clean"]
    assert sb[1]["scripts"] == ["scripts/check_build.py"]
    assert sb[2]["scripts"] == ["tests/run_js_tests.py"]
    assert sb[3]["scripts"] == ["scripts/verify_images.py", "tests/verify_images.py"]
    assert sb[3]["optional"] is True
    # 2~6. 각 도구와 인자
    assert by_id["link_audit"]["steps"][0]["scripts"] == ["scripts/audit_core_hub_links.py"]
    assert by_id["link_audit"]["steps"][0]["args"] == ["--strict"]
    assert by_id["seo_indexing"]["steps"][0]["scripts"] == ["scripts/check_seo_indexing.py"]
    assert by_id["migration_ready"]["steps"][0]["scripts"] == ["scripts/verify_nextjs_migration_ready.py"]
    assert by_id["overlay_bundle"]["steps"][0]["scripts"] == ["scripts/build_overlay_bundle.py"]
    assert by_id["overlay_bundle"]["steps"][0]["args"] == ["--check"]
    assert by_id["meta_deltas"]["steps"][0]["scripts"] == ["scripts/compute_meta_deltas.py"]
    assert by_id["meta_deltas"]["steps"][0]["args"] == ["--check"]
    # 7. nextjs-app: npx tsc --noEmit & npm run build
    nj = by_id["nextjs"]
    assert nj["pkg"] == "nextjs-app/package.json"
    assert [s["cmd"] for s in nj["steps"]] == [["npx", "tsc", "--noEmit"], ["npm", "run", "build"]]
    assert all(s["cwd"] == "nextjs-app" for s in nj["steps"])

    # 선택 스킵 플래그가 정의에 반영된다
    g2 = {g["id"]: g for g in mod.build_gates(skip_build=True, skip_nextjs=True)}
    assert g2["static_build"]["steps"][0]["skip_reason"] == "--skip-build"
    assert g2["nextjs"]["steps"][0]["skip_reason"] == "--skip-nextjs"


# --------------------------------------------------------------------------- 2. --dry-run · 실제 저장소
def test_dry_run_on_real_repo_reports_plan_without_running(tmp_path):
    out = tmp_path / "dry.json"
    r = run_gate(["--dry-run", "--json-out", str(out)])
    assert r.returncode == 0, r.stdout + r.stderr
    assert "DRY-RUN" in r.stdout
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == "nexa.full-release-gate.v1"
    assert data["task"] == "155-A"
    assert data["decision"] == "DRY-RUN" and data["exit_code"] == 0
    assert [g["id"] for g in data["gates"]] == GATE_IDS
    statuses = {g["id"]: g["status"] for g in data["gates"]}
    # static_build 의 핵심 스크립트는 실제 저장소에 있다 → PLANNED
    assert statuses["static_build"] == "PLANNED"
    # 나머지는 source 단독 기준 미병합 도구 → 정직하게 NOT_PRESENT_SKIP 또는 (병합 후) PLANNED
    for gid in GATE_IDS[1:]:
        assert statuses[gid] in ("PLANNED", "NOT_PRESENT_SKIP"), (gid, statuses[gid])
    # dry-run 은 아무 명령도 실행하지 않는다 → 모든 단계 duration 0
    for g in data["gates"]:
        for s in g["steps"]:
            assert s["status"] in ("PLANNED", "NOT_PRESENT_SKIP")
            assert s["duration_s"] == 0.0


# --------------------------------------------------------------------------- 3. 스텁 실행
def test_stub_all_pass_returns_go_and_invokes_all_gates(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    out = tmp_path / "gate.json"
    env = base_env(log, bindir)
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "GO"
    assert data["exit_code"] == 0
    assert [g["status"] for g in data["gates"]] == ["PASS"] * 7
    assert data["summary"]["pass"] == 7 and data["summary"]["fail"] == 0
    assert data["missing_tools"] == []

    calls = parse_log(log)
    names = [c[0] for c in calls]
    for expected in ("build.py", "check_build.py", "run_js_tests.py", "verify_images.py",
                     "audit_core_hub_links.py", "check_seo_indexing.py",
                     "verify_nextjs_migration_ready.py", "build_overlay_bundle.py",
                     "compute_meta_deltas.py", "npx", "npm"):
        assert expected in names, expected
    args = {c[0]: c[1] for c in calls}
    assert args["build.py"] == "--clean"
    assert args["audit_core_hub_links.py"] == "--strict"
    assert args["build_overlay_bundle.py"] == "--check"
    assert args["compute_meta_deltas.py"] == "--check"
    assert args["npx"] == "tsc --noEmit"
    assert args["npm"] == "run build"
    # nextjs-app 단계는 nextjs-app 디렉터리에서 실행된다
    cwd = {c[0]: c[2] for c in calls}
    assert cwd["npx"] == "nextjs-app" and cwd["npm"] == "nextjs-app"
    # 순차 실행 순서: 정적 빌드가 링크 감사보다 먼저, 링크 감사가 SEO 보다 먼저
    assert names.index("build.py") < names.index("check_build.py") < names.index("run_js_tests.py")
    assert names.index("verify_images.py") < names.index("audit_core_hub_links.py")
    assert names.index("audit_core_hub_links.py") < names.index("check_seo_indexing.py")
    assert names.index("check_seo_indexing.py") < names.index("verify_nextjs_migration_ready.py")
    assert names.index("verify_nextjs_migration_ready.py") < names.index("build_overlay_bundle.py")
    assert names.index("build_overlay_bundle.py") < names.index("compute_meta_deltas.py")
    assert names.index("compute_meta_deltas.py") < names.index("npx") < names.index("npm")
    # 텍스트 요약 표
    assert "판정: GO (exit 0)" in r.stdout
    assert "게이트 집계: PASS 7" in r.stdout
    assert "종료 코드: 0" in r.stdout


def test_stub_failure_returns_no_go_and_continues_remaining_gates(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    out = tmp_path / "gate.json"
    env = base_env(log, bindir, GATE_FAIL_STEP="check_seo_indexing")
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 1, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "NO-GO" and data["exit_code"] == 1
    gates = {g["id"]: g for g in data["gates"]}
    assert gates["seo_indexing"]["status"] == "FAIL"
    step = gates["seo_indexing"]["steps"][0]
    assert step["status"] == "FAIL" and step["exit_code"] == 3
    assert "STUB_FAIL_MARKER" in step["output_tail"]
    assert "STUB_FAIL_MARKER" in r.stdout
    # 실패 뒤에도 나머지 게이트를 계속 실행해 전체 보고를 만든다
    assert gates["overlay_bundle"]["status"] == "PASS"
    assert gates["meta_deltas"]["status"] == "PASS"
    assert gates["nextjs"]["status"] == "PASS"
    assert "build_overlay_bundle.py" in [c[0] for c in parse_log(log)]
    assert "판정: NO-GO (exit 1)" in r.stdout


def test_missing_optional_tools_exit2_and_require_all_exit1(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path, optional=False, nextjs=False)
    env = base_env(log, bindir)

    # 기본 모드: 실패 0 · 미병합 도구는 NOT_PRESENT_SKIP · 스킵 안내 종료 코드 2
    out = tmp_path / "normal.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "GO_PARTIAL" and data["exit_code"] == 2
    gates = {g["id"]: g for g in data["gates"]}
    assert gates["static_build"]["status"] == "PASS"
    for gid in ("link_audit", "seo_indexing", "migration_ready", "overlay_bundle",
                "meta_deltas", "nextjs"):
        assert gates[gid]["status"] == "NOT_PRESENT_SKIP", gid
    assert data["summary"]["fail"] == 0 and data["summary"]["not_present_skip"] == 6
    for missing in OPTIONAL_SCRIPTS + ["nextjs-app/package.json"]:
        assert missing in data["missing_tools"], missing

    # --require-all: 누락이 있으면 NO-GO · 종료 코드 1
    out2 = tmp_path / "reqall.json"
    r2 = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--require-all", "--json-out", str(out2)],
        capture_output=True, text=True, env=env,
    )
    assert r2.returncode == 1, r2.stdout + r2.stderr
    d2 = json.loads(out2.read_text(encoding="utf-8"))
    assert d2["decision"] == "NO-GO" and d2["exit_code"] == 1
    assert any("--require-all" in reason for reason in d2["reasons"])
    # --require-all + --dry-run 도 누락이면 1
    r3 = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--require-all", "--dry-run"],
        capture_output=True, text=True, env=env,
    )
    assert r3.returncode == 1


def test_require_all_go_when_every_gate_passes(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    env = base_env(log, bindir)
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--require-all"],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "판정: GO (exit 0)" in r.stdout


def test_verify_images_falls_back_to_tests_verify_images(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path, optional=False, nextjs=False, verify_images="tests")
    env = base_env(log, bindir)
    out = tmp_path / "fallback.json"
    subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    data = json.loads(out.read_text(encoding="utf-8"))
    step = data["gates"][0]["steps"][3]
    assert step["id"] == "verify_images" and step["status"] == "PASS"
    assert step["script"] == "tests/verify_images.py"
    assert "verify_images.py" in [c[0] for c in parse_log(log)]


def test_missing_core_script_is_fail_not_skip(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path, optional=False, nextjs=False)
    (repo / "scripts" / "check_build.py").unlink()
    env = base_env(log, bindir)
    out = tmp_path / "core.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "NO-GO"
    step = data["gates"][0]["steps"][1]
    assert step["id"] == "check_build" and step["status"] == "FAIL"
    assert "핵심 스크립트 누락" in step["reason"]


# --------------------------------------------------------------------------- 4. 스킵 옵션 · 미설치
def test_skip_build_skips_only_build_command(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    env = base_env(log, bindir)
    out = tmp_path / "skipbuild.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--skip-build", "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "GO_PARTIAL"
    sb = data["gates"][0]
    assert sb["status"] == "PARTIAL"
    assert sb["steps"][0]["status"] == "SKIPPED" and "--skip-build" in sb["steps"][0]["reason"]
    assert [s["status"] for s in sb["steps"][1:4]] == ["PASS", "PASS", "PASS"]
    names = [c[0] for c in parse_log(log)]
    assert "build.py" not in names
    assert "check_build.py" in names and "run_js_tests.py" in names


def test_skip_nextjs_skips_nextjs_gate(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    env = base_env(log, bindir)
    out = tmp_path / "skipnext.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--skip-nextjs", "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    nj = data["gates"][6]
    assert nj["id"] == "nextjs" and nj["status"] == "SKIPPED"
    names = [c[0] for c in parse_log(log)]
    assert "npx" not in names and "npm" not in names


def test_nextjs_not_installed_reports_exit2(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path, bins=False)
    env = base_env(log, bindir)
    env["PATH"] = str(tmp_path / "empty-path")  # npx·npm 없음
    out = tmp_path / "noinst.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 2, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["decision"] == "GO_PARTIAL"
    nj = data["gates"][6]
    assert nj["status"] == "NOT_INSTALLED"
    assert [s["status"] for s in nj["steps"]] == ["NOT_INSTALLED", "NOT_INSTALLED"]
    assert "미설치" in nj["steps"][0]["reason"]
    # --require-all 에서는 미설치도 NO-GO
    r2 = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--require-all"],
        capture_output=True, text=True, env=env,
    )
    assert r2.returncode == 1


# --------------------------------------------------------------------------- 5. dist 안내 · 복원
def test_dist_guidance_and_restore_dist(tmp_path):
    repo, log, bindir = make_fake_repo(tmp_path)
    (repo / "dist").mkdir()
    (repo / "dist" / "a.txt").write_text("head\n", encoding="utf-8")
    assert git(repo, "init", "-q").returncode == 0
    assert git(repo, "config", "user.email", "t@example.com").returncode == 0
    assert git(repo, "config", "user.name", "tester").returncode == 0
    assert git(repo, "add", "-A").returncode == 0
    assert git(repo, "commit", "-q", "-m", "init").returncode == 0

    env = base_env(log, bindir, GATE_MODIFY_DIST="1")
    out = tmp_path / "dirty.json"
    r = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--json-out", str(out)],
        capture_output=True, text=True, env=env,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["dist"]["checked"] is True
    assert data["dist"]["dirty"] is True and data["dist"]["changed_by_run"] is True
    assert data["dist"]["restore_hint"].startswith("git checkout HEAD -- dist")
    assert "[dist 안내]" in r.stdout and "--restore-dist" in r.stdout
    assert (repo / "dist" / "new.txt").exists()  # 안내만 하고 복원은 하지 않음

    # --restore-dist: 실행 뒤 dist 를 HEAD 상태로 되돌린다
    out2 = tmp_path / "restored.json"
    r2 = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(repo), "--restore-dist", "--json-out", str(out2)],
        capture_output=True, text=True, env=env,
    )
    assert r2.returncode == 0, r2.stdout + r2.stderr
    d2 = json.loads(out2.read_text(encoding="utf-8"))
    assert d2["dist"]["restore_attempted"] is True
    assert d2["dist"]["restore_ok"] is True
    assert d2["dist"]["dirty"] is False
    assert (repo / "dist" / "a.txt").read_text(encoding="utf-8") == "head\n"
    assert not (repo / "dist" / "new.txt").exists()
    assert git(repo, "status", "--porcelain", "--", "dist").stdout.strip() == ""


# --------------------------------------------------------------------------- 6. 체크리스트 문서
def read_doc() -> str:
    return DOC.read_text(encoding="utf-8")


def test_checklist_has_required_six_steps_in_order_plus_rollback():
    doc = read_doc()
    heads = re.findall(r"^## (\d+)\. (.+)$", doc, flags=re.M)
    steps = [(int(n), title) for n, title in heads if n.isdigit() and int(n) > 0]
    order = [n for n, _ in steps]
    assert order[:7] == [1, 2, 3, 4, 5, 6, 7], order
    titles = dict(steps)
    assert "Google Sheets" in titles[1] and ("10열" in titles[1] or "3열" in titles[1])
    assert "Supabase" in titles[2] and "001~005" in titles[2]
    assert "Vercel" in titles[3] and "환경변수" in titles[3]
    assert "Cloudflare" in titles[4] and "DNS" in titles[4]
    assert "Search Console" in titles[5] and "네이버" in titles[5] and "sitemap.xml" in titles[5]
    assert "analytics_daily_ops.sql" in titles[6] and "require-all" in titles[6]
    assert "롤백" in titles[7] and "5분" in titles[7]


def test_checklist_sql_001_to_005_order_and_actual_filenames():
    doc = read_doc()
    seq = [
        "nextjs-app/supabase/migrations/001_init_production.sql",
        "supabase/migrations/143a_ugc_tips.sql",
        "nextjs-app/supabase/migrations/003_lfg_and_profiles.sql",
        "nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql",
        "nextjs-app/supabase/migrations/005_gamer_identity_cards.sql",
    ]
    # 적용 순서 표에서 5개 파일이 이 순서로 나온다
    pos = [doc.index(name) for name in seq]
    assert pos == sorted(pos), pos
    # 표의 순번 1~5 가 파일명 앞에 붙는다
    table_rows = re.findall(r"^\|\s*(\d)\s*\|\s*`([^`]+)`\s*\|\s*(#[0-9]+[^|]*)\|", doc, flags=re.M)
    rows = [(num, path, pr) for num, path, pr in table_rows if path.endswith(".sql")]
    assert [(n, p) for n, p, _ in rows[:5]] == [
        ("1", seq[0]), ("2", seq[1]), ("3", seq[2]), ("4", seq[3]), ("5", seq[4])
    ]
    assert ["#271" in rows[0][2], "#262" in rows[1][2], "#265" in rows[2][2],
            "#273" in rows[3][2], "#275" in rows[4][2]] == [True] * 5
    # 002_* 파일은 존재하지 않는다고 정직하게 적는다
    assert "002" in doc and "번호 파일은 저장소에 없다" in doc
    assert not re.search(r"002_[a-z0-9_]+\.sql", doc)
    # analytics_daily_ops.sql 은 마이그레이션이 아니라 읽기 전용 분석 SQL
    assert "analytics_daily_ops.sql" in doc and "마이그레이션이 아니라 읽기 전용 분석 SQL" in doc
    # 004 는 003 에 의존한다고 적는다
    assert "3번에 의존" in doc


def test_checklist_env_names_match_code_contract():
    doc = read_doc()
    for name in (
        "NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_JWT_SECRET", "SUPABASE_AUTH_JWKS_URL",
        "NEXT_PUBLIC_SITE_URL", "GOOGLE_SERVICE_ACCOUNT_EMAIL", "GOOGLE_PRIVATE_KEY",
        "GOOGLE_APPLICATION_CREDENTIALS", "NEXA_MISSIONS_SHEET_ID", "NEXA_MISSIONS_SHEET_TAB",
        "NEXA_MISSIONS_SHEET_RANGE", "NEXA_ANANTA_SHEET_ID", "NEXA_SHEET_CACHE_TTL_SECONDS",
        "NEXA_SHEET_FETCH_TIMEOUT_MS", "ugc_enabled_games",
    ):
        assert name in doc, name
    # Vercel 에 넣지 않는 일회용 이름
    for name in ("SUPABASE_PROJECT_REF", "SUPABASE_ACCESS_TOKEN", "SUPABASE_DB_PASSWORD",
                 "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ZONE_ID"):
        assert name in doc, name
    assert "Vercel 에 넣지 않는다" in doc
    # 서버 전용 키를 NEXT_PUBLIC_ 로 만들지 않는다
    assert not re.search(r"NEXT_PUBLIC_[A-Z_]*(SERVICE_ROLE|JWT_SECRET|PRIVATE_KEY)", doc)
    # 시트 확장 3열: 실제 파서 계약은 K1:M1 (M1:O1 함정을 명시)
    assert "K1:M1" in doc and "M1:O1" in doc and "빈 헤더" in doc
    assert "missions!A1:M" in doc


def test_checklist_has_urls_verification_values_and_rollback_details():
    doc = read_doc()
    for needle in (
        "https://sheets.new", "https://supabase.com/dashboard", "https://vercel.com/new",
        "https://dash.cloudflare.com", "https://search.google.com/search-console",
        "https://searchadvisor.naver.com",
        "/api/health", "/sitemap.xml", "/robots.txt", "Disallow: /api/",
        "185.199.108.153", "185.199.111.153", "goldmir-95.github.io", "76.76.21.21",
        "cname.vercel-dns.com", "TTL", "60초",
        "verify_full_release_gate.py", "--require-all", "--restore-dist", "--skip-build",
        "analytics_daily_ops.sql", "①", "②", "③", "④", "④-b", "⑤",
        "14행", "8행", "Instant Rollback", "ugc_enabled_games",
        "dig +short", "curl -sI",
    ):
        assert needle in doc, needle


def test_checklist_contains_no_secret_values():
    doc = read_doc()
    # 실제 키·토큰·비밀번호 '값' 이 문서에 없다 — 이름만 있다
    assert not re.search(r"(SUPABASE_SERVICE_ROLE_KEY|SUPABASE_JWT_SECRET|GOOGLE_PRIVATE_KEY|"
                         r"SUPABASE_ACCESS_TOKEN|SUPABASE_DB_PASSWORD|NEXA_MISSIONS_SHEET_ID)\s*=\s*\S+", doc)
    assert not re.search(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}", doc)       # JWT
    assert not re.search(r"https://[a-z0-9]{16,}\.supabase\.co", doc)             # 실제 프로젝트 URL
    assert not re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----", doc)
    assert not re.search(r"\bsb_(secret|publishable)_[A-Za-z0-9]{10,}", doc)
    assert "sk_live_" not in doc and "AIza" not in doc
