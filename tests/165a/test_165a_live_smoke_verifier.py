"""165-A: scripts/verify_live_deployment.py 실배포 1-Click 스모크 검증기 단위 테스트.

로컬 mock HTTP 서버(tests/165a/mock_live_server.py)로 계약 엔드포인트를 띄우고
정상 전 항목 PASS 와 실패 모드별 FAIL 판정·예산(10초) 준수를 확인한다. 네트워크는 127.0.0.1 만 쓴다.

    python3 -m pytest tests/165a/test_165a_live_smoke_verifier.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
TESTS_DIR = Path(__file__).resolve().parent
for p in (str(SCRIPTS), str(TESTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import verify_live_deployment as smoke  # noqa: E402
from mock_live_server import MockLiveServer, MockState  # noqa: E402

SCRIPT_PATH = SCRIPTS / "verify_live_deployment.py"


def _by_id(result: dict) -> dict[str, dict]:
    return {c["id"]: c for c in result["checks"]}


@pytest.fixture(scope="module")
def live_server():
    with MockLiveServer(MockState()) as srv:
        yield srv


# --------------------------------------------------------------------------- #
# 1) 정상 계약 — 전 항목 PASS (로컬 mock)
# --------------------------------------------------------------------------- #
class TestHappyPath:
    def test_all_checks_pass(self, live_server):
        result = smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0)
        assert result["ok"] is True, smoke.format_report(result)
        assert result["summary"]["fail"] == 0
        ids = [c["id"] for c in result["checks"]]
        assert ids == [
            "health", "sitemap", "robots",
            "hub_json:duo-synergy", "hub_json:matchup-counters", "hub_json:account-optimizer",
            "hub_json:patch-digest", "hub_json:meta.json",
            "events_search_pii",
            "overlay:tft", "overlay:lol", "overlay:silver-palace", "overlay:unknown_404",
        ]
        assert result["summary"]["total"] == 13

    def test_completes_within_10s_budget(self, live_server):
        t0 = time.monotonic()
        result = smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0)
        elapsed = time.monotonic() - t0
        assert result["ok"] is True
        assert elapsed < 10.0
        assert result["elapsed_s"] < 10.0

    def test_health_and_static_details(self, live_server):
        checks = _by_id(smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0))
        assert checks["health"]["http"] == 200 and "ok=True" in checks["health"]["detail"]
        assert checks["sitemap"]["http"] == 200 and "urlset 있음" in checks["sitemap"]["detail"]
        assert checks["robots"]["http"] == 200 and "API/사이트맵 규칙 있음" in checks["robots"]["detail"]

    def test_hub_json_resolved_paths_and_shapes(self, live_server):
        checks = _by_id(smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0))
        assert checks["hub_json:duo-synergy"]["extra"]["path"] == "/data/lol/duo-synergy.json"
        assert checks["hub_json:matchup-counters"]["extra"]["path"] == "/data/lol/matchup-counters.json"
        assert checks["hub_json:account-optimizer"]["extra"]["path"] == "/data/game-data/silver-palace/account-optimizer.json"
        assert checks["hub_json:patch-digest"]["extra"]["path"] == "/data/generated/patch-digest.json"
        assert checks["hub_json:meta.json"]["extra"]["path"] == "/data/tft/meta.json"
        assert "챔피언 173" in checks["hub_json:matchup-counters"]["detail"]
        assert "캐릭터 20" in checks["hub_json:account-optimizer"]["detail"]

    def test_pii_cases_count_and_all_blocked(self, live_server):
        assert len(smoke.PII_CASES) >= 35
        assert len(set(smoke.PII_CASES)) == len(smoke.PII_CASES)
        checks = _by_id(smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0))
        pii = checks["events_search_pii"]
        assert pii["status"] == "PASS"
        assert pii["extra"]["blocked"] == pii["extra"]["cases"] == len(smoke.PII_CASES)
        assert pii["extra"]["control_ok"] is True
        assert pii["extra"]["failures"] == []

    def test_overlay_under_50kb_and_etag_304(self, live_server):
        checks = _by_id(smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0))
        for game in ("tft", "lol", "silver-palace"):
            c = checks[f"overlay:{game}"]
            assert c["status"] == "PASS"
            assert c["extra"]["bytes"] < 50 * 1024
            assert c["extra"]["conditional_status"] == 304
            assert c["extra"]["etag"]
        assert checks["overlay:unknown_404"]["status"] == "PASS"
        assert checks["overlay:unknown_404"]["http"] == 404

    def test_cli_json_output(self, live_server):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--url", live_server.base_url + "/", "--json", "--timeout", "2"],
            capture_output=True, text=True, timeout=30, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        data = json.loads(proc.stdout)
        assert data["ok"] is True
        assert data["url"] == live_server.base_url  # 끝 슬래시 정규화
        assert data["summary"]["fail"] == 0

    def test_cli_text_output(self, live_server):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--url", live_server.base_url],
            capture_output=True, text=True, timeout=30, cwd=str(ROOT))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert "13/13 PASS" in proc.stdout
        assert "[PASS] ① /api/health 200" in proc.stdout


# --------------------------------------------------------------------------- #
# 2) 실패 모드 — 각 묶음이 정확히 FAIL 로 잡혀야 한다
# --------------------------------------------------------------------------- #
class TestFailureModes:
    def test_health_500_fails_only_health(self):
        state = MockState()
        state.health = {"status": 500, "body": {"ok": False, "error": "health_unavailable"}}
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        checks = _by_id(result)
        assert result["ok"] is False
        assert checks["health"]["status"] == "FAIL"
        assert checks["health"]["http"] == 500
        assert all(c["status"] == "PASS" for k, c in checks.items() if k != "health")

    def test_health_ok_false_fails(self):
        state = MockState()
        state.health = {"status": 200, "body": {"ok": False}}
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        assert _by_id(result)["health"]["status"] == "FAIL"

    def test_missing_hub_json_fails_that_key_only(self):
        state = MockState()
        del state.hub_docs["/data/lol/matchup-counters.json"]
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        checks = _by_id(result)
        assert checks["hub_json:matchup-counters"]["status"] == "FAIL"
        assert "HTTP 404" in checks["hub_json:matchup-counters"]["detail"]
        assert checks["hub_json:duo-synergy"]["status"] == "PASS"

    def test_wrong_shape_json_fails(self):
        state = MockState()
        state.hub_docs["/data/lol/duo-synergy.json"] = {"schema_version": "1.0", "duos": []}
        state.hub_docs["/data/game-data/silver-palace/account-optimizer.json"] = {"characters": [{"id": "a"}], "vitality": {}}
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        checks = _by_id(result)
        assert checks["hub_json:duo-synergy"]["status"] == "FAIL"
        assert "형태 불일치" in checks["hub_json:duo-synergy"]["detail"]
        assert checks["hub_json:account-optimizer"]["status"] == "FAIL"

    def test_missing_sitemap_and_robots_fail(self):
        state = MockState()
        state.sitemap_status = 404
        state.robots_status = 500
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        checks = _by_id(result)
        assert checks["sitemap"]["status"] == "FAIL"
        assert checks["robots"]["status"] == "FAIL"

    def test_pii_not_blocked_fails(self):
        state = MockState()
        state.pii_block_enabled = False
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        pii = _by_id(result)["events_search_pii"]
        assert pii["status"] == "FAIL"
        assert pii["extra"]["blocked"] == 0
        assert pii["extra"]["failures"]

    def test_pii_echo_fails(self):
        state = MockState()
        state.pii_echo = True
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        pii = _by_id(result)["events_search_pii"]
        assert pii["status"] == "FAIL"
        assert pii["extra"]["blocked"] == 0

    def test_overlay_over_50kb_fails(self):
        state = MockState()
        state.overlay_override_bytes["lol"] = 50 * 1024  # 51,200 B — 계약상 실패(>= 50KB)
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        checks = _by_id(result)
        assert checks["overlay:lol"]["status"] == "FAIL"
        assert "≥ 51,200B" in checks["overlay:lol"]["detail"]
        assert checks["overlay:tft"]["status"] == "PASS"

    def test_overlay_missing_etag_fails(self):
        state = MockState()
        state.overlay_omit_etag.add("tft")
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        c = _by_id(result)["overlay:tft"]
        assert c["status"] == "FAIL"
        assert "ETag 없음" in c["detail"]

    def test_overlay_conditional_not_304_fails(self):
        state = MockState()
        state.overlay_ignore_conditional = True
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        c = _by_id(result)["overlay:lol"]
        assert c["status"] == "FAIL"
        assert "304 아님" in c["detail"]
        assert c["extra"]["conditional_status"] == 200

    def test_overlay_unknown_game_must_404(self):
        state = MockState()
        state.unknown_game_status = 200
        with MockLiveServer(state) as srv:
            result = smoke.run_checks(srv.base_url, timeout=2.0, budget=10.0)
        assert _by_id(result)["overlay:unknown_404"]["status"] == "FAIL"

    def test_unreachable_url_fails_cleanly(self):
        # 아무도 듣지 않는 127.0.0.1 포트
        import socket
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        result = smoke.run_checks(f"http://127.0.0.1:{port}", timeout=0.5, budget=3.0)
        assert result["ok"] is False
        assert all(c["status"] == "FAIL" for c in result["checks"])

    def test_cli_exit_1_on_failure(self):
        state = MockState()
        state.health = {"status": 503, "body": {"ok": False}}
        with MockLiveServer(state) as srv:
            proc = subprocess.run(
                [sys.executable, str(SCRIPT_PATH), "--url", srv.base_url, "--timeout", "2"],
                capture_output=True, text=True, timeout=30, cwd=str(ROOT))
        assert proc.returncode == 1
        assert "[FAIL] ① /api/health 200" in proc.stdout


# --------------------------------------------------------------------------- #
# 3) 예산(10초)·URL 정규화·형태 검사 단위
# --------------------------------------------------------------------------- #
class TestBudgetAndHelpers:
    def test_budget_deadline_exhausted_marks_fail_fast(self):
        state = MockState()
        state.search_delay_s = 0.25
        with MockLiveServer(state) as srv:
            t0 = time.monotonic()
            result = smoke.run_checks(srv.base_url, timeout=0.4, budget=0.6)
            wall = time.monotonic() - t0
        assert result["ok"] is False
        assert wall < 3.0  # 0.6초 예산인데 10초를 끌지 않는다
        assert any("예산 초과" in c["detail"] for c in result["checks"])
        assert result["elapsed_s"] <= 2.5

    def test_normalize_base_url(self):
        assert smoke.normalize_base_url("https://Example.com/") == "https://Example.com"
        assert smoke.normalize_base_url("https://example.com/sub/") == "https://example.com/sub"
        with pytest.raises(ValueError):
            smoke.normalize_base_url("ftp://example.com")
        with pytest.raises(ValueError):
            smoke.normalize_base_url("example.com")

    def test_cli_rejects_bad_url(self):
        proc = subprocess.run([sys.executable, str(SCRIPT_PATH), "--url", "not-a-url"],
                              capture_output=True, text=True, timeout=30, cwd=str(ROOT))
        assert proc.returncode == 2
        assert "--url" in proc.stderr

    def test_validate_hub_doc_shapes(self):
        assert smoke.validate_hub_doc("duo-synergy", {"duos": [1], "champion_reverse_index": {"a": {}}})[0] is True
        assert smoke.validate_hub_doc("duo-synergy", {"duos": [], "champion_reverse_index": {}})[0] is False
        assert smoke.validate_hub_doc("matchup-counters", {"champions": [{}] * 173, "counts": {}})[0] is True
        assert smoke.validate_hub_doc("matchup-counters", {"champions": [{}] * 3, "counts": {}})[0] is False
        assert smoke.validate_hub_doc("account-optimizer", {"characters": [{}] * 20, "vitality": {}})[0] is True
        assert smoke.validate_hub_doc("account-optimizer", {"characters": [{}] * 19, "vitality": {}})[0] is False
        assert smoke.validate_hub_doc("patch-digest", {"generated_at": "x"})[0] is True
        assert smoke.validate_hub_doc("patch-digest", {})[0] is False
        assert smoke.validate_hub_doc("meta.json", {"decks": [{"id": "d"}]})[0] is True
        assert smoke.validate_hub_doc("meta.json", {"sections": ["a"]})[0] is True
        assert smoke.validate_hub_doc("meta.json", {"meta": {"sections": ["a"]}})[0] is True
        assert smoke.validate_hub_doc("meta.json", {"unrelated": 1})[0] is False

    def test_pii_cases_cover_required_categories(self):
        joined = "\n".join(smoke.PII_CASES)
        assert "@" in joined                       # 이메일
        assert "010-1234-5678" in joined           # 전화
        assert "https://" in joined                # URL
        assert "900101-1234567" in joined          # 주민등록번호
        assert "4111-1111-1111-1111" in joined     # 카드번호

    def test_format_report_contains_summary(self, live_server):
        result = smoke.run_checks(live_server.base_url, timeout=2.0, budget=10.0)
        text = smoke.format_report(result)
        assert "13/13 PASS" in text
        assert "예산 10.0s" in text
