"""179-A — 프로덕션 런칭 직전 원샷 프리플라이트 테스트.

검증 범위
  1. scripts/prelaunch_preflight_final.py
     - 6개 핵심 게이트(PASS / WARN / FAIL / not_present) 판정 · 종료 코드 규칙(0/1/2)
     - 합성 스크립트 fixture 실행: subprocess · timeout · JSON 파싱 · --require-all
     - 스크립트 탐색(후보 경로 · docs 경로 · scripts/ 하위 fallback) · No Stub 정직 표기
     - 운영 가드(USE_DEV_SAMPLE_DATA · ANALYTICS_IS_TEST = false) · --env-file
     - 비밀값 마스킹(환경변수 값 · PEM · 토큰 형태 · key=value) — JSON/마크다운/텍스트 어디에도 원문 0
     - --json · --markdown · --out · 텍스트 출력
  2. docs/179a-prelaunch-preflight.md — 6게이트 매핑표(PR 포함) · 종료 코드 규칙 · 운영자 절차
  3. 실제 저장소 대상 --json / --markdown 스모크 실행 (구조 정합성)
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prelaunch_preflight_final.py"
DOC = ROOT / "docs" / "179a-prelaunch-preflight.md"

SCHEMA = "nexa.prelaunch-preflight-final.v1"
GATE_IDS = [
    "supabase_migration",
    "vercel_env",
    "stale_hubs",
    "seo_schema_rich",
    "gacha_math",
    "overlay_bundle",
]
GUARD_OK_ENV = {"USE_DEV_SAMPLE_DATA": "false", "ANALYTICS_IS_TEST": "false"}

# 합성 게이트 스크립트 — 모두 "실제로 실행되는" 더미다. 가짜 PASS 산출물을 내장하지 않는다.
STUB_SUPABASE = """
import json
print(json.dumps({
    "ok": True, "parser": "builtin",
    "files": [{"prefix": p} for p in ("001", "003", "004", "005")],
    "errors": [], "warnings": [],
}))
"""

STUB_VERCEL = """
import json, sys
EXPECT = "@@EXPECT_ENV@@"
if "--actual" in sys.argv and EXPECT != "@@EXPECT_ENV@@":
    got = sys.argv[sys.argv.index("--actual") + 1]
    if got != EXPECT:
        raise SystemExit(3)
print(json.dumps({
    "ok": True, "counts": {"required_total": 5, "required_set": 5, "warnings": 0, "errors": 0},
    "errors": [], "warnings": [], "required_missing": [],
}))
"""

STUB_STALE = """
import json, sys
assert "--dry-run" in sys.argv, "dry-run 인자 없이 호출됨"
print(json.dumps({
    "ok": True, "mode": "dry-run", "as_of_date": "2026-12-27",
    "hubs": [
        {"slug": "lol", "state": "fresh", "age_days": 1, "remaining_days": 13, "checked_at": "2026-12-26"},
        {"slug": "tft", "state": "fresh", "age_days": 1, "remaining_days": 13, "checked_at": "2026-12-26"},
        {"slug": "silver-palace", "state": "fresh", "age_days": 3, "remaining_days": 11, "checked_at": "2026-12-24"},
    ],
    "findings": [],
}))
"""

STUB_SEO = """
import json
print(json.dumps({
    "summary": {"status": "pass", "errors": 0, "warnings": 0, "infos": 0},
    "pages": {"total_html": 162, "audited": 161, "indexable": 155, "noindex": 6},
    "findings": [],
}))
"""

STUB_GACHA = """
import json
print(json.dumps({
    "overall": "PASS",
    "summary": {"total": 30, "pass": 30, "fail": 0, "unverified": 0, "calculators": 6},
}))
"""

STUB_OVERLAY = """
import json, sys
assert "--check" in sys.argv and "--json" in sys.argv, "check/json 인자 없이 호출됨"
print(json.dumps({
    "check": "ok", "max_bytes": 51200,
    "games": [
        {"slug": "tft", "raw_bytes": 30000, "gzip_bytes": 9000, "under_limit": True},
        {"slug": "lol", "raw_bytes": 31000, "gzip_bytes": 9500, "under_limit": True},
    ],
    "problems": [],
}))
"""

STUB_RLS = """
import json
print(json.dumps({
    "ok": True, "tables": {"search_events": {}, "page_events": {}},
    "checks": [{"code": "no_security_definer", "ok": True}],
    "findings": [], "high_findings": [], "warnings": [],
}))
"""

FULL_PASS_SCRIPTS = {
    "scripts/verify_supabase_migration_order.py": STUB_SUPABASE,
    "docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py": STUB_VERCEL,
    "scripts/auto_refresh_stale_hubs.py": STUB_STALE,
    "scripts/audit_seo_schema_rich.py": STUB_SEO,
    "scripts/verify_gacha_calculators_math.py": STUB_GACHA,
    "scripts/build_overlay_bundle.py": STUB_OVERLAY,
    "scripts/rls_policy_audit.py": STUB_RLS,
}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def load_module():
    name = "prelaunch_preflight_final_179a"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = mod  # dataclass 가 모듈을 찾을 수 있도록 등록
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(name, None)
        raise
    return mod


def _write(root: Path, rel: str, body: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(body).lstrip("\n"), encoding="utf-8")
    return path


def make_repo(tmp_path: Path, scripts: dict[str, str] | None = None) -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True, exist_ok=True)
    for rel, body in (scripts if scripts is not None else FULL_PASS_SCRIPTS).items():
        _write(root, rel, body)
    return root


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ)
    for name in list(env):
        if name in ("USE_DEV_SAMPLE_DATA", "ANALYTICS_IS_TEST") or name.startswith("NEXA_TEST_SECRET"):
            env.pop(name, None)
    if extra:
        env.update(extra)
    return env


def run_cli(root: Path | None, *args: str, env_extra: dict[str, str] | None = None,
            timeout: float = 120.0) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPT)]
    if root is not None:
        cmd += ["--root", str(root)]
    cmd += list(args)
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        env=clean_env(env_extra), timeout=timeout,
    )


def parse_report(proc: subprocess.CompletedProcess) -> dict:
    assert proc.stdout.strip().startswith("{"), f"JSON 이 아닌 stdout: {proc.stdout[:300]!r} / stderr={proc.stderr[:300]!r}"
    return json.loads(proc.stdout)


def gate_by_id(report: dict, gate_id: str) -> dict:
    for gate in report["gates"]:
        if gate["id"] == gate_id:
            return gate
    raise AssertionError(f"게이트 없음: {gate_id}")


# --------------------------------------------------------------------------- #
# 1. 6게이트 PASS
# --------------------------------------------------------------------------- #
def test_all_six_gates_pass_json(tmp_path: Path):
    root = make_repo(tmp_path)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)

    assert proc.returncode == 0
    assert report["exit_code"] == 0
    assert report["schema"] == SCHEMA
    assert report["task"] == "179-A"
    assert report["decision"] == "GO"
    assert report["counts"] == {"total": 6, "pass": 6, "warn": 0, "fail": 0, "not_present": 0}
    assert [g["id"] for g in report["gates"]] == GATE_IDS
    assert [g["key"] for g in report["gates"]] == [1, 2, 3, 4, 5, 6]

    for gate in report["gates"]:
        assert gate["status"] == "pass", f"{gate['id']} → {gate['status']} ({gate['reason']})"
        assert gate["script"], f"{gate['id']} 스크립트 경로 없음"
        assert gate["exit_code"] == 0
        assert gate["timed_out"] is False
        assert gate["reason"]

    # 후보 경로 탐색 — docs 경로의 스크립트를 실제로 찾아 실행한다
    assert gate_by_id(report, "vercel_env")["script"] == "docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py"
    assert gate_by_id(report, "supabase_migration")["script"] == "scripts/verify_supabase_migration_order.py"
    # ① 안에서 RLS 보조 감사까지 PASS
    rls = gate_by_id(report, "supabase_migration")["details"]["rls_audit"]
    assert rls["script"] == "scripts/rls_policy_audit.py"
    assert rls["status"] == "pass"
    assert rls["tables"] == 2
    # 게이트별 호출 인자
    assert gate_by_id(report, "stale_hubs")["cmd"][1:] == ["--dry-run", "--json"]
    assert gate_by_id(report, "overlay_bundle")["cmd"][1:] == ["--check", "--json"]
    assert gate_by_id(report, "gacha_math")["cmd"][1:] == ["--json"]
    assert gate_by_id(report, "seo_schema_rich")["cmd"][1:] == ["--json"]
    # ② 가드 상태 기록
    guard = gate_by_id(report, "vercel_env")["details"]["guard"]
    assert guard["status"] == "pass"
    assert guard["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "disabled"
    assert guard["vars"]["ANALYTICS_IS_TEST"]["state"] == "disabled"


# --------------------------------------------------------------------------- #
# 2. WARN 만 있으면 exit 0
# --------------------------------------------------------------------------- #
def test_warn_only_exits_zero(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts["scripts/verify_supabase_migration_order.py"] = """
import json
print(json.dumps({"ok": True, "parser": "builtin", "files": [{"prefix": "001"}],
                  "errors": [], "warnings": ["파일명 관례 경고"]}))
"""
    scripts["docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py"] = """
import json
print(json.dumps({"ok": True, "counts": {"required_total": 5, "required_set": 5, "warnings": 1, "errors": 0},
                  "errors": [], "warnings": ["GOOGLE_PRIVATE_KEY 형식 확인 필요"], "required_missing": []}))
"""
    scripts["scripts/auto_refresh_stale_hubs.py"] = """
import json
print(json.dumps({
    "ok": True, "mode": "dry-run",
    "hubs": [
        {"slug": "lol", "state": "fresh", "age_days": 1, "remaining_days": 13},
        {"slug": "silver-palace", "state": "due_soon", "age_days": 12, "remaining_days": 2},
    ],
    "findings": [{"rule": "SH6", "level": "warn", "message": "경계 임박"}],
}))
"""
    scripts["scripts/audit_seo_schema_rich.py"] = """
import json
print(json.dumps({
    "summary": {"status": "warn", "errors": 0, "warnings": 1, "infos": 2},
    "pages": {"total_html": 162, "audited": 161, "indexable": 155, "noindex": 6},
    "findings": [{"rule": "S5", "level": "warn", "message": "VideoGame genre 누락"},
                 {"rule": "S7", "level": "info", "message": "HowTo 0"}],
}))
"""
    scripts["scripts/verify_gacha_calculators_math.py"] = """
import json
print(json.dumps({"overall": "PASS_WITH_UNVERIFIED",
                  "summary": {"total": 30, "pass": 28, "fail": 0, "unverified": 2, "calculators": 6}}))
"""
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)

    assert proc.returncode == 0
    assert report["decision"] == "GO"
    assert report["counts"] == {"total": 6, "pass": 1, "warn": 5, "fail": 0, "not_present": 0}
    assert gate_by_id(report, "supabase_migration")["status"] == "warn"
    assert gate_by_id(report, "vercel_env")["status"] == "warn"
    assert gate_by_id(report, "stale_hubs")["status"] == "warn"
    assert "silver-palace" in gate_by_id(report, "stale_hubs")["reason"]
    assert gate_by_id(report, "seo_schema_rich")["status"] == "warn"
    assert "S5" in gate_by_id(report, "seo_schema_rich")["reason"]
    assert gate_by_id(report, "gacha_math")["status"] == "warn"
    assert "UNVERIFIED 2" in gate_by_id(report, "gacha_math")["reason"]
    assert gate_by_id(report, "overlay_bundle")["status"] == "pass"


# --------------------------------------------------------------------------- #
# 3. FAIL → exit 1
# --------------------------------------------------------------------------- #
def test_fail_marks_no_go_exit_one(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts["scripts/build_overlay_bundle.py"] = """
import json, sys
print(json.dumps({
    "check": "mismatch", "max_bytes": 51200,
    "games": [{"slug": "tft", "raw_bytes": 36007, "gzip_bytes": 9342, "under_limit": True}],
    "problems": ["불일치: overlay-app/api/generated/tft.json (33,889 bytes != 기대 36,007 bytes)"],
}))
sys.exit(1)
"""
    scripts["scripts/audit_seo_schema_rich.py"] = """
import json, sys
print(json.dumps({
    "summary": {"status": "error", "errors": 2, "warnings": 0, "infos": 0},
    "pages": {"total_html": 162, "audited": 161, "indexable": 155, "noindex": 6},
    "findings": [{"rule": "S1", "level": "error", "message": "JSON-LD 구문 오류"}],
}))
sys.exit(1)
"""
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)

    assert proc.returncode == 1
    assert report["exit_code"] == 1
    assert report["decision"] == "NO-GO"
    assert report["counts"]["fail"] == 2
    overlay = gate_by_id(report, "overlay_bundle")
    assert overlay["status"] == "fail"
    assert overlay["exit_code"] == 1
    assert "번들 불일치" in overlay["reason"]
    seo = gate_by_id(report, "seo_schema_rich")
    assert seo["status"] == "fail"
    assert "오류 2건" in seo["reason"]
    assert "S1" in seo["reason"]
    # FAIL 이 있어도 나머지 게이트는 계속 실행되어 결과가 남는다
    assert gate_by_id(report, "gacha_math")["status"] == "pass"


def test_json_ok_false_with_rc_zero_is_fail(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts["scripts/verify_supabase_migration_order.py"] = """
import json
print(json.dumps({"ok": False, "parser": "builtin", "files": [],
                  "errors": ["마이그레이션 003 누락"], "warnings": []}))
"""
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)
    gate = gate_by_id(report, "supabase_migration")
    assert proc.returncode == 1
    assert gate["status"] == "fail"
    assert "003 누락" in gate["reason"]


# --------------------------------------------------------------------------- #
# 4. not_present 정직 표기 · --require-all
# --------------------------------------------------------------------------- #
def test_not_present_is_honest(tmp_path: Path):
    # overlay 스크립트만 존재하는 저장소(source 단독과 같은 상황)
    scripts = {"scripts/build_overlay_bundle.py": STUB_OVERLAY}
    root = make_repo(tmp_path, scripts)
    _write(root, "nextjs-app/supabase/migrations/001_init_production.sql", "select 1;\n")
    _write(root, "nextjs-app/supabase/migrations/003_lfg_and_profiles.sql", "select 1;\n")

    proc = run_cli(root, "--json")
    report = parse_report(proc)

    assert proc.returncode == 0, "기본 모드는 not_present 만으로 exit 1 을 내지 않는다"
    assert report["decision"] == "GO_PARTIAL"
    assert report["counts"] == {"total": 6, "pass": 1, "warn": 0, "fail": 0, "not_present": 5}
    for gate_id in ("supabase_migration", "vercel_env", "stale_hubs", "seo_schema_rich", "gacha_math"):
        gate = gate_by_id(report, gate_id)
        assert gate["status"] == "not_present", gate_id
        assert gate["script"] is None
        assert gate["exit_code"] is None
        assert "not_present" in gate["reason"]
        assert gate["details"]["searched"]
        assert gate["status"] != "pass", "스크립트가 없는데 PASS 로 기록되면 안 된다(No Stub)"
    # ① 은 디스크의 마이그레이션 파일 목록을 정직하게 남긴다
    sup = gate_by_id(report, "supabase_migration")
    assert sup["details"]["migrations_on_disk"] == ["001_init_production.sql", "003_lfg_and_profiles.sql"]
    assert sup["details"]["rls_audit"]["status"] == "not_present"
    # ② 는 스크립트가 없어도 가드 상태를 기록한다(값이 아니라 상태만)
    guard = gate_by_id(report, "vercel_env")["details"]["guard"]
    assert guard["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "unset"
    assert gate_by_id(report, "overlay_bundle")["status"] == "pass"


def test_require_all_turns_not_present_into_exit_one(tmp_path: Path):
    root = make_repo(tmp_path, {"scripts/build_overlay_bundle.py": STUB_OVERLAY})
    proc = run_cli(root, "--require-all", "--json")
    report = parse_report(proc)
    assert proc.returncode == 1
    assert report["exit_code"] == 1
    assert report["decision"] == "NO-GO"
    assert report["options"]["require_all"] is True
    assert report["counts"]["not_present"] == 5


def test_require_all_still_zero_when_all_present(tmp_path: Path):
    root = make_repo(tmp_path)
    proc = run_cli(root, "--require-all", "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)
    assert proc.returncode == 0
    assert report["decision"] == "GO"
    assert report["counts"]["not_present"] == 0


# --------------------------------------------------------------------------- #
# 5. timeout
# --------------------------------------------------------------------------- #
def test_timeout_marks_gate_fail(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts["scripts/build_overlay_bundle.py"] = "import time\ntime.sleep(5)\nprint('{}')\n"
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--timeout", "0.6", "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)

    gate = gate_by_id(report, "overlay_bundle")
    assert proc.returncode == 1
    assert gate["status"] == "fail"
    assert gate["timed_out"] is True
    assert gate["exit_code"] is None
    assert "타임아웃" in gate["reason"]
    assert gate["duration_s"] < 4.0
    # 타임아웃 게이트도 다른 게이트는 계속 판정된다
    assert gate_by_id(report, "gacha_math")["status"] == "pass"


# --------------------------------------------------------------------------- #
# 6. 탐색(fallback)
# --------------------------------------------------------------------------- #
def test_script_discovery_docs_path_and_nested_fallback(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    # ① 은 scripts/ 하위 임의 경로에 있어도 이름으로 발견되어야 한다
    scripts["scripts/nested/deep/verify_supabase_migration_order.py"] = scripts.pop(
        "scripts/verify_supabase_migration_order.py")
    # ② 는 docs 경로 후보에서 발견
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)
    assert proc.returncode == 0
    assert gate_by_id(report, "supabase_migration")["script"] == "scripts/nested/deep/verify_supabase_migration_order.py"
    assert gate_by_id(report, "vercel_env")["script"] == "docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py"


# --------------------------------------------------------------------------- #
# 7. 운영 가드 · --env-file
# --------------------------------------------------------------------------- #
VALID_ENV_FILE = "\n".join([
    "# dummy env file",
    "USE_DEV_SAMPLE_DATA=false",
    "ANALYTICS_IS_TEST=false",
    "GOOGLE_SERVICE_ACCOUNT_EMAIL=stub@example.iam.gserviceaccount.com",
    'GOOGLE_PRIVATE_KEY="-----BEGIN PRIVATE KEY-----\\nSTUBKEYMATERIAL0123456789\\n-----END PRIVATE KEY-----\\n"',
    "NEXA_MISSIONS_SHEET_ID=stub-sheet-id",
    "NEXT_PUBLIC_SUPABASE_URL=https://stubproject.supabase.co",
    "NEXT_PUBLIC_SUPABASE_ANON_KEY=stub-anon-value-0123456789",
    "SUPABASE_SERVICE_ROLE_KEY=stub-service-value-9876543210",
])


def _write_env(tmp_path: Path, text: str, name: str = "env.production") -> Path:
    path = tmp_path / name
    path.write_text(text + "\n", encoding="utf-8")
    return path


def test_env_file_is_forwarded_to_check_vercel_env(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    # --actual <env file> 이 정확히 전달됐을 때만 PASS 하도록 강제
    env_file = _write_env(tmp_path, VALID_ENV_FILE)
    scripts["docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py"] = STUB_VERCEL.replace(
        "@@EXPECT_ENV@@", str(env_file))
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--env-file", str(env_file), "--json")
    report = parse_report(proc)
    gate = gate_by_id(report, "vercel_env")
    assert gate["status"] == "pass", gate["reason"]
    assert gate["cmd"][1:] == ["--json", "--actual", str(env_file)]
    assert gate["details"]["env_source"] == str(env_file)
    assert gate["details"]["guard"]["status"] == "pass"
    assert gate["details"]["guard"]["vars"]["ANALYTICS_IS_TEST"]["state"] == "disabled"


def test_guard_enabled_true_blocks_gate(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    env_file = _write_env(tmp_path, VALID_ENV_FILE.replace("USE_DEV_SAMPLE_DATA=false", "USE_DEV_SAMPLE_DATA=true"))
    scripts["docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py"] = STUB_VERCEL.replace(
        "@@EXPECT_ENV@@", str(env_file))
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--env-file", str(env_file), "--json")
    report = parse_report(proc)
    gate = gate_by_id(report, "vercel_env")
    assert proc.returncode == 1
    assert gate["status"] == "fail"
    assert "운영 가드 위반" in gate["reason"]
    assert "USE_DEV_SAMPLE_DATA enabled" in gate["reason"]
    assert gate["details"]["guard"]["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "enabled"
    assert gate["details"]["guard"]["vars"]["USE_DEV_SAMPLE_DATA"]["ok"] is False
    assert gate["details"]["guard"]["vars"]["ANALYTICS_IS_TEST"]["state"] == "disabled"


def test_guard_unset_and_invalid(tmp_path: Path):
    mod = load_module()

    unset = mod.evaluate_guard({}, "process-env")
    assert unset["status"] == "warn"
    assert unset["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "unset"
    assert unset["vars"]["ANALYTICS_IS_TEST"]["state"] == "unset"

    invalid = mod.evaluate_guard({"USE_DEV_SAMPLE_DATA": "mystery-value-xyz", "ANALYTICS_IS_TEST": "0"}, "file")
    assert invalid["status"] == "fail"
    assert invalid["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "invalid"
    assert invalid["vars"]["ANALYTICS_IS_TEST"]["state"] == "disabled"
    blob = json.dumps(invalid, ensure_ascii=False)
    assert "mystery-value-xyz" not in blob, "가드 값 원문이 결과에 남으면 안 된다"

    ok = mod.evaluate_guard({"USE_DEV_SAMPLE_DATA": "false", "ANALYTICS_IS_TEST": "FALSE"}, "file")
    assert ok["status"] == "pass"
    assert ok["ok"] is True


def test_guard_unset_makes_vercel_gate_warn_when_script_passes(tmp_path: Path):
    root = make_repo(tmp_path)
    proc = run_cli(root, "--json")  # 가드 env 없음 → unset
    report = parse_report(proc)
    gate = gate_by_id(report, "vercel_env")
    assert proc.returncode == 0
    assert gate["status"] == "warn"
    assert "운영 가드 확인 필요" in gate["reason"]
    assert gate["details"]["guard"]["vars"]["USE_DEV_SAMPLE_DATA"]["state"] == "unset"


def test_missing_env_file_is_usage_error(tmp_path: Path):
    root = make_repo(tmp_path)
    proc = run_cli(root, "--env-file", str(tmp_path / "nope.env"), "--json")
    assert proc.returncode == 2
    assert "env 파일이 없습니다" in proc.stderr
    assert proc.stdout.strip() == ""


# --------------------------------------------------------------------------- #
# 8. 비밀값 마스킹
# --------------------------------------------------------------------------- #
def test_secret_values_never_leak_in_outputs(tmp_path: Path):
    secret_value = "zq7" + "supersecretvalue9321"
    scripts = dict(FULL_PASS_SCRIPTS)
    # 게이트 스크립트가 실수로 시크릿을 stdout/stderr 에 찍는 상황을 강제
    scripts["scripts/build_overlay_bundle.py"] = (
        "import os, sys\n"
        "print('BOOM token=' + os.environ['NEXA_TEST_SECRET_TOKEN'])\n"
        f"print('-----BEGIN PRIVATE KEY-----\\n{secret_value}\\n-----END PRIVATE KEY-----', file=sys.stderr)\n"
        "sys.exit(0)\n"
    )
    root = make_repo(tmp_path, scripts)
    env_extra = {**GUARD_OK_ENV, "NEXA_TEST_SECRET_TOKEN": secret_value}

    proc_json = run_cli(root, "--json", env_extra=env_extra)
    report = parse_report(proc_json)
    assert secret_value not in proc_json.stdout, "JSON 출력에 시크릿 원문이 남으면 안 된다"
    assert "***" in proc_json.stdout
    overlay = gate_by_id(report, "overlay_bundle")
    assert overlay["output_tail"]
    assert "***" in overlay["output_tail"]

    proc_md = run_cli(root, "--markdown", env_extra=env_extra)
    assert proc_md.returncode == proc_json.returncode
    assert secret_value not in proc_md.stdout, "마크다운에 시크릿 원문이 남으면 안 된다"

    proc_text = run_cli(root, env_extra=env_extra)
    assert secret_value not in proc_text.stdout, "텍스트 출력에 시크릿 원문이 남으면 안 된다"


def test_secret_masking_patterns_and_env_values(tmp_path: Path):
    mod = load_module()
    secret_env = "env" + "-secret-value-4477"
    secrets = mod.collect_secret_values({"NEXA_TEST_SECRET_TOKEN": secret_env, "PATH": "/usr/bin", "SHORT_TOKEN": "abcd"})
    assert secret_env in secrets
    assert "/usr/bin" not in secrets
    assert "abcd" not in secrets  # 8자 미만은 오탐 방지를 위해 제외

    sk_shape = "sk" + "-" + "a1b2c3d4e5f6g7h8i9j0"
    jwt_shape = "eyJ" + "hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c"
    pem_text = "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBgkqhkiG\n-----END PRIVATE KEY-----"
    sample = f"a {secret_env} b {sk_shape} c {jwt_shape} d token=plainvalue99 e password: hunter2 f {pem_text}"

    masked = mod.mask_text(sample, secrets)
    for raw in (secret_env, sk_shape, jwt_shape, "plainvalue99", "hunter2", "MIIEvQIBADANBgkqhkiG"):
        assert raw not in masked, f"마스킹 누락: {raw}"
    assert masked.count("***") >= 5
    # 마스킹해도 일반 텍스트는 유지된다
    assert mod.mask_text("USE_DEV_SAMPLE_DATA=false · ANALYTICS_IS_TEST=false", secrets) == \
        "USE_DEV_SAMPLE_DATA=false · ANALYTICS_IS_TEST=false"


def test_env_file_secret_values_are_masked(tmp_path: Path):
    env_file = _write_env(tmp_path, VALID_ENV_FILE)
    mod = load_module()
    values = mod.parse_env_file(env_file)
    leaked = mod.collect_secret_values(values)
    assert values["SUPABASE_SERVICE_ROLE_KEY"] in leaked
    assert values["GOOGLE_PRIVATE_KEY"] in leaked
    assert values["NEXT_PUBLIC_SUPABASE_URL"] not in leaked  # 공개 URL 은 시크릿 이름이 아님

    # env 파일 값이 그대로 섞인 출력을 가정해도 마스킹 결과에는 원문이 없다
    fake_output = (
        f"service key: {values['SUPABASE_SERVICE_ROLE_KEY']} · "
        f"pem: {values['GOOGLE_PRIVATE_KEY']}"
    )
    masked = mod.mask_text(fake_output, leaked)
    assert values["SUPABASE_SERVICE_ROLE_KEY"] not in masked
    assert "STUBKEYMATERIAL0123456789" not in masked
    assert "***" in masked

    # --env-file 로 실행해도 리포트 어디에도 env 파일 시크릿 원문이 없어야 한다
    root = make_repo(tmp_path, {"scripts/build_overlay_bundle.py": STUB_OVERLAY})
    proc = run_cli(root, "--env-file", str(env_file), "--json")
    assert proc.returncode in (0, 1)
    assert values["SUPABASE_SERVICE_ROLE_KEY"] not in proc.stdout
    assert "STUBKEYMATERIAL0123456789" not in proc.stdout


# --------------------------------------------------------------------------- #
# 9. RLS 보조 감사
# --------------------------------------------------------------------------- #
def test_rls_subaudit_failure_or_warning_changes_gate_status(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts["scripts/rls_policy_audit.py"] = """
import json, sys
print(json.dumps({"ok": False, "tables": {"t": {}}, "checks": [{"code": "rls", "ok": False}],
                  "high_findings": ["t: RLS 미사용"], "warnings": []}))
sys.exit(1)
"""
    root = make_repo(tmp_path / "fail", scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)
    sup = gate_by_id(report, "supabase_migration")
    assert proc.returncode == 1
    assert sup["status"] == "fail"
    assert sup["details"]["rls_audit"]["status"] == "fail"
    assert "RLS" in sup["reason"]

    scripts_warn = dict(FULL_PASS_SCRIPTS)
    scripts_warn["scripts/rls_policy_audit.py"] = """
import json
print(json.dumps({"ok": True, "tables": {"t": {}}, "checks": [{"code": "rls", "ok": True}],
                  "high_findings": [], "warnings": ["service_role INSERT grant"]}))
"""
    root_warn = make_repo(tmp_path / "warn", scripts_warn)
    proc_warn = run_cli(root_warn, "--json", env_extra=GUARD_OK_ENV)
    report_warn = parse_report(proc_warn)
    sup_warn = gate_by_id(report_warn, "supabase_migration")
    assert proc_warn.returncode == 0
    assert sup_warn["status"] == "warn"
    assert sup_warn["details"]["rls_audit"]["status"] == "warn"


def test_rls_script_missing_does_not_flip_gate(tmp_path: Path):
    scripts = dict(FULL_PASS_SCRIPTS)
    scripts.pop("scripts/rls_policy_audit.py")
    root = make_repo(tmp_path, scripts)
    proc = run_cli(root, "--json", env_extra=GUARD_OK_ENV)
    report = parse_report(proc)
    sup = gate_by_id(report, "supabase_migration")
    assert proc.returncode == 0
    assert sup["status"] == "pass"
    assert sup["details"]["rls_audit"]["status"] == "not_present"


# --------------------------------------------------------------------------- #
# 10. 출력 형식 · --out · 사용 오류
# --------------------------------------------------------------------------- #
def test_json_and_markdown_and_out_file(tmp_path: Path):
    root = make_repo(tmp_path)
    env_extra = GUARD_OK_ENV

    # --json --out
    out_json = tmp_path / "reports" / "preflight.json"
    proc = run_cli(root, "--json", "--out", str(out_json), env_extra=env_extra)
    assert proc.returncode == 0
    assert out_json.is_file()
    assert json.loads(out_json.read_text(encoding="utf-8")) == json.loads(proc.stdout)
    assert json.loads(out_json.read_text(encoding="utf-8"))["decision"] == "GO"

    # --markdown --out
    out_md = tmp_path / "reports" / "preflight.md"
    proc_md = run_cli(root, "--markdown", "--out", str(out_md), env_extra=env_extra)
    assert proc_md.returncode == 0
    md = proc_md.stdout
    assert md.startswith("# NEXA 프로덕션 런칭 직전 프리플라이트 (179-A)")
    assert "## 체크리스트" in md and "## 요약표" in md and "## 종료 코드 규칙" in md
    assert "- [x] ①" in md
    for title in ("Supabase 마이그레이션 순서", "Vercel 환경변수", "3대 주력 허브", "리치 SEO/JSON-LD", "6대 가챠", "오버레이 경량 번들"):
        assert title in md
    assert "PASS" in md and "**GO**" in md
    assert out_md.read_text(encoding="utf-8").strip() == md.strip()

    # --json --markdown --out → stdout=JSON · 파일=마크다운
    out_both = tmp_path / "reports" / "both.md"
    proc_both = run_cli(root, "--json", "--markdown", "--out", str(out_both), env_extra=env_extra)
    assert proc_both.returncode == 0
    assert json.loads(proc_both.stdout)["schema"] == SCHEMA
    assert out_both.read_text(encoding="utf-8").startswith("# NEXA")

    # --json --markdown without --out → 사용 오류
    proc_err = run_cli(root, "--json", "--markdown", env_extra=env_extra)
    assert proc_err.returncode == 2
    assert "--out" in proc_err.stderr

    # 기본 출력(텍스트)
    proc_text = run_cli(root, env_extra=env_extra)
    assert proc_text.returncode == 0
    assert "[179-A 프로덕션 런칭 직전 프리플라이트] GO (exit 0)" in proc_text.stdout
    assert "1. Supabase 마이그레이션 순서" in proc_text.stdout
    assert "6. 오버레이 경량 번들" in proc_text.stdout

    # 형식 플래그 없이 확장자로 추론
    out_infer = tmp_path / "reports" / "infer.json"
    proc_infer = run_cli(root, "--out", str(out_infer), env_extra=env_extra)
    assert proc_infer.returncode == 0
    assert json.loads(out_infer.read_text(encoding="utf-8"))["schema"] == SCHEMA


def test_markdown_checkbox_reflects_fail_and_not_present(tmp_path: Path):
    root = make_repo(tmp_path, {"scripts/build_overlay_bundle.py": STUB_OVERLAY})
    proc = run_cli(root, "--markdown")
    md = proc.stdout
    assert proc.returncode == 0
    assert "- [x] ⑥" in md
    assert "- [ ] ①" in md
    assert "`NOT_PRESENT`" in md
    assert "**GO_PARTIAL**" in md
    assert "NOT_PRESENT 5" in md


def test_usage_errors_return_exit_two(tmp_path: Path):
    root = make_repo(tmp_path)
    assert run_cli(root, "--timeout", "0", "--json").returncode == 2
    assert run_cli(root, "--timeout", "abc", "--json").returncode == 2
    assert run_cli(root, "--no-such-flag").returncode == 2
    assert run_cli(tmp_path / "no-such-root", "--json").returncode == 2


def test_parse_json_output_handles_log_prefix_and_suffix():
    mod = load_module()
    assert mod.parse_json_output('{"ok": true}') == {"ok": True}
    assert mod.parse_json_output('log line\n{"ok": true, "n": 1}\n') == {"ok": True, "n": 1}
    assert mod.parse_json_output('prefix {"a": [1, 2]} suffix') == {"a": [1, 2]}
    assert mod.parse_json_output("no json here") is None
    assert mod.parse_json_output("") is None


# --------------------------------------------------------------------------- #
# 11. 문서 계약
# --------------------------------------------------------------------------- #
def test_docs_contract():
    assert DOC.is_file(), "docs/179a-prelaunch-preflight.md 가 있어야 한다"
    text = DOC.read_text(encoding="utf-8")

    # 6개 게이트 스크립트 · 매핑(PR)
    for script in (
        "verify_supabase_migration_order.py",
        "check_vercel_env.py",
        "auto_refresh_stale_hubs.py",
        "audit_seo_schema_rich.py",
        "verify_gacha_calculators_math.py",
        "build_overlay_bundle.py",
    ):
        assert script in text, f"문서에 게이트 스크립트 누락: {script}"
    for pr in ("#292", "#316", "#318", "#320", "#321"):
        assert pr in text, f"문서에 PR 매핑 누락: {pr}"

    # CLI 옵션 · 종료 코드 규칙 · 운영 가드
    for flag in ("--json", "--markdown", "--out", "--require-all", "--timeout", "--env-file"):
        assert flag in text, f"문서에 옵션 누락: {flag}"
    assert "not_present" in text
    assert "exit 1" in text and "exit 0" in text
    assert "USE_DEV_SAMPLE_DATA" in text and "ANALYTICS_IS_TEST" in text
    assert "require-all" in text
    assert "prelaunch_preflight_final.py" in text

    # 운영자 절차(배포 직전 순서)가 실제로 적혀 있어야 한다
    assert "build.py --clean" in text
    assert "vercel env pull" in text
    # 비밀값 원문 금지 규칙
    assert "비밀" in text


# --------------------------------------------------------------------------- #
# 12. 실제 저장소 스모크
# --------------------------------------------------------------------------- #
def test_real_repo_json_smoke():
    proc = run_cli(None, "--json", timeout=180.0)
    report = parse_report(proc)

    assert proc.returncode in (0, 1)
    assert proc.returncode == report["exit_code"]
    assert report["schema"] == SCHEMA
    assert report["task"] == "179-A"
    assert [g["id"] for g in report["gates"]] == GATE_IDS
    assert report["counts"]["total"] == 6
    assert (report["counts"]["pass"] + report["counts"]["warn"]
            + report["counts"]["fail"] + report["counts"]["not_present"]) == 6
    for gate in report["gates"]:
        assert gate["status"] in ("pass", "warn", "fail", "not_present")
        if gate["script"] is None:
            assert gate["status"] == "not_present", f"스크립트가 없는데 {gate['status']} 로 표기됨: {gate['id']}"
            assert gate["exit_code"] is None
        else:
            assert gate["status"] != "not_present"
            assert (ROOT / gate["script"]).is_file()
        assert gate["reason"]

    # 오버레이 번들 게이트는 source 에 스크립트가 실제로 있으므로 not_present 가 아니다
    overlay = gate_by_id(report, "overlay_bundle")
    assert overlay["script"] == "scripts/build_overlay_bundle.py"
    assert overlay["exit_code"] in (0, 1)

    # 현재 저장소 env 에 민감값이 있어도 원문이 stdout 에 나오면 안 된다
    mod = load_module()
    for secret in mod.collect_secret_values(dict(os.environ)):
        assert secret not in proc.stdout, "실제 저장소 스모크 출력에 환경 시크릿 원문이 노출됨"


def test_real_repo_markdown_smoke():
    proc = run_cli(None, "--markdown", timeout=180.0)
    assert proc.returncode in (0, 1)
    assert proc.stdout.startswith("# NEXA 프로덕션 런칭 직전 프리플라이트 (179-A)")
    assert "## 체크리스트" in proc.stdout
    assert "## 종료 코드 규칙" in proc.stdout
    for title in ("Supabase 마이그레이션 순서", "Vercel 환경변수", "3대 주력 허브", "리치 SEO/JSON-LD", "6대 가챠", "오버레이 경량 번들"):
        assert title in proc.stdout
