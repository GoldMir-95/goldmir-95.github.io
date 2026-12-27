"""169-A: 장애 복구 자동 검증기(scripts/test_disaster_recovery.py) · 마스터 병합 런북 회귀 테스트.

    python3 -m pytest tests/169a/ -q

검증 범위
  1. CLI 계약 — `--json` 4/4 PASS · exit 0 · 텍스트 리포트 · `--only`/`--list`/잘못된 ID(exit 2)
  2. 4대 장애 시나리오 실측 사실(facts) — Stale 캐시 폴백 · Supabase 500 무중단 계약 ·
     손상 JSON 빌드 가드 exit != 0 · 오버레이 50KB 초과 빌드/검사 실패
  3. 안전성 — 외부 네트워크 0(127.0.0.1 mock 만) · 임시 디렉터리 사용 · 저장소 파일 무변경
  4. 런북 — docs/169a-master-release-runbook.md 필수 항목(병합 순서 · close 목록 · og:image:alt ·
     verify_live_deployment --url · "사용자 승인 후" 고지) 존재
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "test_disaster_recovery.py"
RUNBOOK = ROOT / "docs" / "169a-master-release-runbook.md"

EXPECTED_IDS = (
    "sheets_503_timeout",
    "supabase_500_search_fallback",
    "corrupt_json_build_guard",
    "overlay_50kb_overflow",
)
C_GROUP = tuple(range(287, 306))  # 유효 최신 PR 19건 (#287~#305)


def _load_script_module():
    spec = importlib.util.spec_from_file_location("nexa_169a_disaster_recovery_mod", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def script_module():
    return _load_script_module()


@pytest.fixture(scope="module")
def cli_json():
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--json"], cwd=str(ROOT),
        capture_output=True, text=True, timeout=180,
    )


@pytest.fixture(scope="module")
def report(script_module):
    return script_module.run_scenarios()


@pytest.fixture(scope="module")
def by_id(report):
    return {s["id"]: s for s in report["scenarios"]}


# --------------------------------------------------------------------------- #
# 1) CLI 계약
# --------------------------------------------------------------------------- #
class TestCliContract:
    def test_cli_exit_zero_and_stdout_is_pure_json(self, cli_json):
        assert cli_json.returncode == 0, cli_json.stderr[-1000:]
        parsed = json.loads(cli_json.stdout)  # [build] 로그 등이 섞이면 JSONDecodeError
        assert parsed["ok"] is True

    def test_json_reports_4_of_4_pass(self, cli_json):
        data = json.loads(cli_json.stdout)
        assert data["suite"] == "169-A"
        assert data["total"] == 4 and data["passed"] == 4 and data["failed"] == 0
        ids = tuple(s["id"] for s in data["scenarios"])
        assert ids == EXPECTED_IDS
        assert [s["order"] for s in data["scenarios"]] == [1, 2, 3, 4]
        for s in data["scenarios"]:
            assert s["status"] == "PASS", s.get("error")
            assert s["checks_total"] >= 5
            assert s["checks_failed"] == 0
            assert all(ch["ok"] for ch in s["checks"])
            assert isinstance(s["facts"], dict) and s["facts"]
            assert s["duration_ms"] >= 0

    def test_text_report_lists_all_scenarios(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)], cwd=str(ROOT),
            capture_output=True, text=True, timeout=180,
        )
        assert proc.returncode == 0, proc.stderr[-1000:]
        assert "4/4 PASS" in proc.stdout
        for sid in EXPECTED_IDS:
            assert sid in proc.stdout
        assert "PASS" in proc.stdout and "FAIL" not in proc.stdout

    def test_list_only_and_unknown_id(self):
        listed = subprocess.run([sys.executable, str(SCRIPT), "--list"], cwd=str(ROOT),
                                capture_output=True, text=True, timeout=60)
        assert listed.returncode == 0
        for sid in EXPECTED_IDS:
            assert sid in listed.stdout

        only = subprocess.run(
            [sys.executable, str(SCRIPT), "--only", "sheets_503_timeout", "--json"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=120,
        )
        assert only.returncode == 0
        data = json.loads(only.stdout)
        assert data["total"] == 1 and data["passed"] == 1
        assert data["scenarios"][0]["id"] == "sheets_503_timeout"

        bad = subprocess.run([sys.executable, str(SCRIPT), "--only", "nope"], cwd=str(ROOT),
                             capture_output=True, text=True, timeout=60)
        assert bad.returncode == 2


# --------------------------------------------------------------------------- #
# 2) 4대 시나리오 실측 사실
# --------------------------------------------------------------------------- #
class TestScenarioFacts:
    def test_sheets_503_and_timeout_stale_cache_fallback(self, by_id):
        facts = by_id["sheets_503_timeout"]["facts"]
        assert facts["ttl_seconds"] == 300
        assert facts["fresh_source"] == "fresh" and facts["fresh_rows"] == 1
        assert facts["cache_hit_source"] == "cache" and facts["cache_hit_upstream_called"] is False
        assert facts["stale_503_source"] == "stale"
        assert facts["stale_503_warning"] == "stale_cache_fallback"
        assert facts["stale_503_rows"] == ["cafe-quest"]
        assert "503" in facts["stale_503_error"]
        assert facts["stale_503_fetched_at"] == 0 and facts["stale_503_cache_age"] == 300
        assert facts["stale_timeout_source"] == "stale"
        assert "TimeoutError" in facts["stale_timeout_error"]
        assert facts["upstream_calls_after_failures"] == 3
        assert facts["recovery_source"] == "fresh"
        assert facts["recovery_title"] == "카페 미션 — 복구 후 갱신"
        assert facts["cold_start_source"] == "empty"
        assert facts["cold_start_warning"] == "cold_start_upstream_failure"
        assert facts["cold_start_rows"] == 0

    def test_supabase_500_search_ui_fallback_contract(self, by_id):
        facts = by_id["supabase_500_search_fallback"]["facts"]
        assert facts["api_status_when_supabase_500"] == 202
        body = facts["api_body_when_supabase_500"]
        assert body["ok"] is True and body["stored"] is False and body["storage"] == "error"
        assert body["error_code"] == "supabase_http_500"
        assert facts["api_elapsed_ms_when_500"] < 1000.0
        assert facts["static_search_status_when_500"] == 200
        assert any("원신" in t for t in facts["static_search_titles_when_500"])
        assert facts["static_search_elapsed_ms_when_500"] < 1000.0
        assert facts["api_status_when_supabase_timeout"] == 202
        assert facts["api_body_when_supabase_timeout"]["error_code"] == "supabase_timeout"
        assert facts["api_elapsed_ms_when_timeout"] < 1500.0
        assert facts["supabase_mock_calls"] >= 2

    def test_corrupt_json_build_guard_exit_nonzero(self, by_id):
        facts = by_id["corrupt_json_build_guard"]["facts"]
        assert facts["valid_copied"] is True
        assert facts["corrupt_exit_code"] == 1
        assert "JSON 검증 실패" in facts["corrupt_message"]
        assert facts["corrupt_not_copied_to_dist"] is True
        assert facts["scalar_exit_code"] == 1
        assert "최상위가 객체/배열이 아닙니다" in facts["scalar_message"]
        assert facts["load_json_exit_code"] == 1
        assert "JSON 문법 오류" in facts["load_json_message"]
        assert facts["subprocess_exit_code"] != 0

    def test_overlay_50kb_overflow_triggers_build_and_check_failure(self, by_id):
        facts = by_id["overlay_50kb_overflow"]["facts"]
        assert facts["max_bytes_limit"] == 51200
        assert facts["baseline_max_raw_bytes"] < 51200
        assert facts["baseline_max_gzip_bytes"] < 51200
        assert facts["baseline_build_exit"] == 0
        assert facts["baseline_written"] == ["lol.json", "silver-palace.json", "tft.json"]
        assert facts["baseline_check_exit"] == 0
        assert "한도 51,200" in facts["overflow_error"]
        assert facts["overflow_cli_exit_code"] == 1
        assert "한도 51,200" in facts["overflow_cli_stderr"]
        assert facts["overflow_written_files"] == []
        assert facts["tampered_check_exit_code"] == 1

    def test_run_scenarios_report_is_all_pass(self, report):
        assert report["ok"] is True
        assert report["failed"] == 0 and report["passed"] == 4 and report["total"] == 4


# --------------------------------------------------------------------------- #
# 3) 안전성 — 네트워크 격리 · 임시 디렉터리 · 저장소 무변경
# --------------------------------------------------------------------------- #
class TestSafety:
    def test_only_loopback_network_urls(self):
        source = SCRIPT.read_text(encoding="utf-8")
        urls = re.findall(r"https?://[^\s\"'`)]+", source)
        assert urls, "로컬 mock URL 이 있어야 한다"
        # loopback mock 만 실제 요청 대상. example.invalid 는 시트 행 데이터 fixture(RFC 2606 예약 도메인 · 실제 요청 없음).
        assert all(u.startswith("http://127.0.0.1") or u.startswith("https://example.invalid") for u in urls), urls
        assert any(u.startswith("http://127.0.0.1") for u in urls)
        assert not re.search(r"^\s*import\s+requests\b", source, re.M)

    def test_uses_temporary_directories(self):
        source = SCRIPT.read_text(encoding="utf-8")
        assert "tempfile.TemporaryDirectory" in source
        assert source.count("TemporaryDirectory(") >= 2  # 시나리오 ③ · ④ 각각 임시 루트

    def test_does_not_mutate_repository_files(self, script_module):
        watched = [
            ROOT / "data" / "generated" / "patch-digest.json",
            ROOT / "data" / "tft" / "meta.json",
            ROOT / "overlay-app" / "api" / "generated" / "tft.json",
            ROOT / "overlay-app" / "api" / "generated" / "lol.json",
            ROOT / "overlay-app" / "api" / "generated" / "silver-palace.json",
        ]
        before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in watched if p.is_file()}
        assert before, "감시 대상 파일이 존재해야 한다"
        script_module.run_scenarios()
        after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in watched if p.is_file()}
        assert before == after


# --------------------------------------------------------------------------- #
# 4) 마스터 런북
# --------------------------------------------------------------------------- #
class TestRunbook:
    def test_runbook_exists(self):
        assert RUNBOOK.is_file()
        text = RUNBOOK.read_text(encoding="utf-8")
        assert len(text.splitlines()) >= 200

    def test_runbook_has_master_merge_order_for_valid_prs(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        assert "gh pr list" in text
        assert "73건" in text and "75건" in text
        for n in C_GROUP:
            assert f"#{n}" in text, f"PR #{n} 누락"
        assert "#306" in text and "90e69afc0ee83a47060ce41a237f033f816908b1" in text
        assert "충돌 0" in text
        assert "gh pr ready" in text and "gh pr merge" in text
        assert "d6fb7c82" in text

    def test_runbook_lists_legacy_pr_close_targets(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        assert "gh pr close" in text
        for marker in ("A군", "B군", "D군", "32", "22", "#283", "#129", "#252", "#286", "#281"):
            assert marker in text, f"close 대상 표시 누락: {marker}"
        assert "for n in $(seq 252 281) 284 286" in text

    def test_runbook_prerequisite_og_image_alt_and_live_verify_command(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        assert "og:image:alt" in text
        assert "PR #295" in text
        assert "ANANTA(무한대) 허브 | NEXA" in text
        assert "NEXA ANANTA 허브" in text
        assert "scripts/verify_live_deployment.py" in text
        assert "python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io" in text
        assert "--json" in text and "--budget" in text

    def test_runbook_marks_in_progress_rounds_and_approval_only(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        for marker in ("166-A", "166-B", "166-C", "167", "168", "169-A", "진행 중", "PR #304", "PR #305", "PR #306"):
            assert marker in text, f"진행 중 표시 누락: {marker}"
        assert "사용자 명시 승인" in text
        assert "실행하지 않았다" in text
        assert "사용자 승인 후" in text

    def test_runbook_records_measured_gates_and_regeneration(self):
        text = RUNBOOK.read_text(encoding="utf-8")
        assert "build_patch_digest.py --write" in text
        assert "scripts/test_disaster_recovery.py" in text
        assert "오류 0 · 경고 0" in text
        assert "build_overlay_bundle.py --check" in text
        assert "audit_i18n_parity.py --check" in text
        assert "tests/166a" in text
