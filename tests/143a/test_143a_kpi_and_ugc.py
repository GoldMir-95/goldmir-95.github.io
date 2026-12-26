"""143-A 회귀 테스트 — 14일 KST KPI 게이트 판정기 · 한줄 팁 UGC 스키마 · 방어 모듈.

    python3 -m pytest tests/143a/ -v

검증 층:
  1) scripts/evaluate_kpi_gate.py — PASS/FAIL/PENDING_DATA 판정 · 경계 199/200 · 14.9/15.0 ·
     실측 없음 기본 PENDING_DATA · kpi_report_125a 이벤트 집계 연결 · CLI
  2) supabase/migrations/143a_ugc_tips.sql — 정적 SQL 검사(테이블·CHECK·UNIQUE·트리거·RLS)
     + SQLite 시뮬레이터(중복 추천 방지·helpful_count 증감·제약)
  3) scripts/ugc_moderation_guard.py — 120자 · XSS · PII · 금칙어 · 슬라이딩 윈도우 레이트 리밋
  4) docs/143a-kpi-gate-and-ugc-tips.md — 정합성 문서 필수 항목

실제 Postgres/Supabase 에는 연결하지 않는다(로컬 검증만 · 제안 초안).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import evaluate_kpi_gate as kpi  # noqa: E402
import ugc_moderation_guard as guard  # noqa: E402
from search_pii_guard import pii_kinds as search_pii_kinds  # noqa: E402

SQL_PATH = ROOT / "supabase" / "migrations" / "143a_ugc_tips.sql"
SQL = SQL_PATH.read_text(encoding="utf-8") if SQL_PATH.exists() else ""
SQL_NC = re.sub(r"--[^\n]*", "", SQL)
DOC_PATH = ROOT / "docs" / "143a-kpi-gate-and-ugc-tips.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""
EVALUATOR_PATH = ROOT / "scripts" / "evaluate_kpi_gate.py"
GUARD_PATH = ROOT / "scripts" / "ugc_moderation_guard.py"

KST = dt.timezone(dt.timedelta(hours=9))
REPORT_DATE = dt.date(2026, 12, 26)


# --------------------------------------------------------------------------- #
# 도우미
# --------------------------------------------------------------------------- #
def _ev(idx, game, session, at_kst, results=1, query=None, is_test=False):
    return {
        "game": game,
        "id": idx,
        "created_at": at_kst,
        "session_id": session,
        "query_norm": query if query is not None else f"q{idx}",
        "results": results,
        "is_test": is_test,
    }


def boundary_events(game="tft", browsers=200, zero_total=20, researched=3):
    """report_date=2026-12-26 기준 합성 이벤트.

    - 관찰 완료 브라우저 zero_total 명: first_seen 2026-12-01(<= D-14), 창 안 0건 이벤트 1건.
    - 그중 researched 명: +1일(2026-12-16) 같은 query_norm 재검색(results=3) → 비율.
    - 나머지 browsers-zero_total 명: 창 안 results=1 이벤트 1건.
    """
    events = []
    idx = 1
    for i in range(zero_total):
        sid = f"browser-{i:04d}"
        events.append(_ev(idx, game, sid, "2026-12-01T10:00:00+09:00", results=5, query=f"early{i}"))
        idx += 1
        events.append(_ev(idx, game, sid, "2026-12-15T10:00:00+09:00", results=0, query=f"zero{i}"))
        idx += 1
        if i < researched:
            events.append(_ev(idx, game, sid, "2026-12-16T10:00:00+09:00", results=3, query=f"zero{i}"))
            idx += 1
    for i in range(zero_total, browsers):
        sid = f"browser-{i:04d}"
        events.append(_ev(idx, game, sid, "2026-12-14T10:00:00+09:00", results=1, query=f"ok{i}"))
        idx += 1
    return events


# =========================================================================== #
# 1. KPI 게이트 판정기 — 기본(실측 없음) · 경계값 · 종합 판정
# =========================================================================== #
def test_default_report_is_all_pending_data_without_fake_numbers():
    report = kpi.build_report()
    assert report["live_data_available"] is False
    assert report["site_visible"] is False
    assert report["schema"] == "nexa-kpi-gate-report"
    assert report["summary"]["PASS"] == 0
    assert report["summary"]["FAIL"] == 0
    assert report["summary"]["PENDING_DATA"] == report["summary"]["total"]
    assert report["summary"]["total"] >= 14
    for slug, g in report["games"].items():
        assert g["decision"] == "PENDING_DATA", slug
        assert g["ugc_open_eligible"] is False
        for k in g["kpis"].values():
            assert k["value"] is None
            assert k["decision"] == "PENDING_DATA"


def test_discover_games_is_14_known_games_and_excludes_common_tools():
    games = kpi.discover_games()
    assert len(games) == 14, games
    assert games == sorted(games)
    for slug in ("tft", "lol", "silver-palace", "genshin", "starrail", "wuwa",
                 "maplestory", "pokemon", "arc-raiders", "sts2", "ananta",
                 "palworld-mobile", "dednet", "gta-6"):
        assert slug in games, slug
    for tool in ("codes", "calendar", "my", "feed"):
        assert tool not in games, tool


@pytest.mark.parametrize("value,expected", [
    (0, "FAIL"), (199, "FAIL"), (199.999, "FAIL"),
    (200, "PASS"), (200.0, "PASS"), (201, "PASS"), (100000, "PASS"),
])
def test_first_search_browsers_boundary_199_200(value, expected):
    assert kpi.decide_metric("first_search_browsers", value) == expected


@pytest.mark.parametrize("value,expected", [
    (0, "FAIL"), (14.9, "FAIL"), (14.99, "FAIL"),
    (15.0, "PASS"), (15, "PASS"), (15.01, "PASS"), (100.0, "PASS"),
])
def test_research_rate_boundary_14_9_15_0(value, expected):
    assert kpi.decide_metric("research_rate_14d_pct", value) == expected


@pytest.mark.parametrize("value", [None, "", "200", True, False, float("nan"), float("inf"), -float("inf"), [], {}])
def test_missing_or_invalid_values_are_pending_data(value):
    assert kpi.decide_metric("first_search_browsers", value) == "PENDING_DATA"
    assert kpi.decide_metric("research_rate_14d_pct", value) == "PENDING_DATA"


def test_unknown_metric_raises_key_error():
    with pytest.raises(KeyError):
        kpi.decide_metric("unknown_metric", 1)


def test_game_both_pass_at_boundary():
    g = kpi.evaluate_game("tft", {"first_search_browsers": 200, "research_rate_14d_pct": 15.0})
    assert g["decision"] == "PASS"
    assert g["ugc_open_eligible"] is True
    assert g["blocking_reasons"] == []
    assert g["kpis"]["first_search_browsers"]["decision"] == "PASS"
    assert g["kpis"]["research_rate_14d_pct"]["decision"] == "PASS"


def test_game_fail_when_either_metric_below_target():
    low_b = kpi.evaluate_game("tft", {"first_search_browsers": 199, "research_rate_14d_pct": 20.0})
    low_r = kpi.evaluate_game("tft", {"first_search_browsers": 250, "research_rate_14d_pct": 14.9})
    assert low_b["decision"] == "FAIL" and low_b["ugc_open_eligible"] is False
    assert low_r["decision"] == "FAIL" and low_r["ugc_open_eligible"] is False
    assert low_b["blocking_reasons"] == ["first_search_browsers:FAIL"]
    assert low_r["blocking_reasons"] == ["research_rate_14d_pct:FAIL"]


def test_game_measured_pass_plus_missing_is_pending_data():
    g = kpi.evaluate_game("tft", {"first_search_browsers": 250})
    assert g["kpis"]["first_search_browsers"]["decision"] == "PASS"
    assert g["kpis"]["research_rate_14d_pct"]["decision"] == "PENDING_DATA"
    assert g["decision"] == "PENDING_DATA"
    assert g["ugc_open_eligible"] is False


def test_game_measured_fail_plus_missing_is_fail():
    g = kpi.evaluate_game("tft", {"first_search_browsers": 150})
    assert g["decision"] == "FAIL"
    assert g["ugc_open_eligible"] is False


def test_game_no_measurement_is_pending_data():
    for measurement in (None, {}, {"first_search_browsers": None, "research_rate_14d_pct": None}):
        g = kpi.evaluate_game("lol", measurement)
        assert g["decision"] == "PENDING_DATA"
        assert all(k["value"] is None for k in g["kpis"].values())


def test_alias_researched_rate_key_is_accepted():
    g = kpi.evaluate_game("tft", {"first_search_browsers": 200, "researched_rate_14d_pct": 15.0})
    assert g["kpis"]["research_rate_14d_pct"]["value"] == 15.0
    assert g["decision"] == "PASS"


def test_out_of_range_rate_is_not_reported_as_number():
    g = kpi.evaluate_game("tft", {"first_search_browsers": 200, "research_rate_14d_pct": 140.0})
    assert g["kpis"]["research_rate_14d_pct"]["value"] is None
    assert g["kpis"]["research_rate_14d_pct"]["decision"] == "PENDING_DATA"
    assert g["decision"] == "PENDING_DATA"


def test_per_game_independence_and_summary_counts():
    report = kpi.build_report(
        measurements={
            "tft": {"first_search_browsers": 250, "research_rate_14d_pct": 16.0},
            "lol": {"first_search_browsers": 199, "research_rate_14d_pct": 30.0},
            "silver-palace": {"first_search_browsers": 300},
        },
        report_date=REPORT_DATE,
        games=["tft", "lol", "silver-palace", "genshin"],
        input_kind="summary",
        source="test",
    )
    assert report["games"]["tft"]["decision"] == "PASS"
    assert report["games"]["lol"]["decision"] == "FAIL"
    assert report["games"]["silver-palace"]["decision"] == "PENDING_DATA"
    assert report["games"]["genshin"]["decision"] == "PENDING_DATA"
    assert report["summary"] == {
        "total": 4, "PASS": 1, "FAIL": 1, "PENDING_DATA": 2, "ugc_open_eligible": ["tft"],
    }
    assert report["live_data_available"] is True
    # JSON 직렬화 가능해야 한다(Decimal 누수 없음)
    json.dumps(report, ensure_ascii=False)


def test_report_window_is_14_kst_days_half_open():
    report = kpi.build_report(report_date=REPORT_DATE, games=["tft"])
    w = report["window"]
    assert w["report_date"] == "2026-12-26"
    assert w["start_kst"] == "2026-12-13T00:00:00+09:00"
    assert w["end_kst"] == "2026-12-27T00:00:00+09:00"
    assert w["observation_cutoff"] == "2026-12-12"
    assert w["days"] == 14


def test_report_is_deterministic():
    a = kpi.build_report(report_date=REPORT_DATE, games=["tft", "lol"])
    b = kpi.build_report(report_date=REPORT_DATE, games=["lol", "tft"])
    assert a == b  # games 는 정렬된다
    assert json.dumps(a, ensure_ascii=False) == json.dumps(b, ensure_ascii=False)


def test_markdown_render_default_has_no_fake_values():
    md = kpi.render_markdown(kpi.build_report(games=["tft", "lol"]))
    assert "PENDING_DATA" in md
    assert "실측 데이터: 없음" in md
    assert "| tft | — | PENDING_DATA | — | PENDING_DATA | **PENDING_DATA** | 아니오 |" in md
    assert "**UGC 선택 오픈 후보(PASS)**: 없음" in md


# =========================================================================== #
# 2. KPI 게이트 판정기 — 이벤트 입력 연결(kpi_report_125a) · 입력 검증
# =========================================================================== #
def test_events_input_computes_boundary_pass_200_and_15_0():
    events = boundary_events(game="tft", browsers=200, zero_total=20, researched=3)
    measurements = kpi.measurements_from_events(events, REPORT_DATE)
    assert measurements["tft"]["first_search_browsers"] == 200
    assert measurements["tft"]["research_rate_14d_pct"] == 15.0
    report = kpi.build_report(
        measurements=measurements, report_date=REPORT_DATE, games=["tft"], input_kind="events"
    )
    assert report["games"]["tft"]["decision"] == "PASS"
    assert report["games"]["tft"]["ugc_open_eligible"] is True


def test_events_input_below_boundary_fails():
    # 브라우저 199 · 재검색 2/20 = 10.0%
    events = boundary_events(game="tft", browsers=199, zero_total=20, researched=2)
    measurements = kpi.measurements_from_events(events, REPORT_DATE)
    assert measurements["tft"]["first_search_browsers"] == 199
    assert measurements["tft"]["research_rate_14d_pct"] == 10.0
    report = kpi.build_report(measurements=measurements, report_date=REPORT_DATE, games=["tft"])
    assert report["games"]["tft"]["decision"] == "FAIL"


def test_events_input_zero_denominator_gives_pending_rate():
    # 0건 이벤트가 없으면 재검색률 분모 0 → null → PENDING_DATA (종합도 PENDING_DATA)
    events = [
        _ev(i + 1, "lol", f"browser-{i:04d}", "2026-12-15T10:00:00+09:00", results=2)
        for i in range(200)
    ]
    measurements = kpi.measurements_from_events(events, REPORT_DATE)
    assert measurements["lol"]["first_search_browsers"] == 200
    assert measurements["lol"]["research_rate_14d_pct"] is None
    report = kpi.build_report(measurements=measurements, report_date=REPORT_DATE, games=["lol"])
    assert report["games"]["lol"]["kpis"]["first_search_browsers"]["decision"] == "PASS"
    assert report["games"]["lol"]["kpis"]["research_rate_14d_pct"]["decision"] == "PENDING_DATA"
    assert report["games"]["lol"]["decision"] == "PENDING_DATA"


def test_events_input_separates_games_independently():
    events = boundary_events(game="tft", browsers=200, zero_total=20, researched=3)
    events += boundary_events(game="lol", browsers=199, zero_total=20, researched=2)
    # id 충돌 방지(다른 게임 이벤트) — kpi125 는 id 로 자기 자신 제외만 하므로 겹치면 안 된다.
    for offset, ev in enumerate(events):
        ev["id"] = offset + 1
    measurements = kpi.measurements_from_events(events, REPORT_DATE)
    report = kpi.build_report(measurements=measurements, report_date=REPORT_DATE, games=["tft", "lol"])
    assert report["games"]["tft"]["decision"] == "PASS"
    assert report["games"]["lol"]["decision"] == "FAIL"


def test_events_input_requires_game_and_report_date(tmp_path):
    with pytest.raises(ValueError):
        kpi.measurements_from_events([{"id": 1, "created_at": "2026-12-15T10:00:00+09:00"}], REPORT_DATE)
    bad = tmp_path / "events.json"
    bad.write_text(json.dumps({"events": [{"game": "tft"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        kpi.load_measurements(str(bad))


def test_summary_input_loads_and_aliases(tmp_path):
    p = tmp_path / "summary.json"
    p.write_text(json.dumps({
        "report_date": "2026-12-26",
        "games": {
            "tft": {"first_search_browsers": 200, "research_rate_14d_pct": 15.0},
            "lol": {"first_search_browsers": 199, "research_rate_14d_pct": 15.0},
            "silver-palace": None,
        },
    }), encoding="utf-8")
    measurements, rd, kind, source = kpi.load_measurements(str(p))
    assert kind == "summary" and rd == REPORT_DATE and source == str(p)
    assert measurements["tft"]["first_search_browsers"] == 200
    assert measurements["silver-palace"] == {}

    report = kpi.build_report(measurements, rd, games=["tft", "lol", "silver-palace"])
    assert [report["games"][s]["decision"] for s in ("tft", "lol", "silver-palace")] == [
        "PASS", "FAIL", "PENDING_DATA",
    ]


def test_summary_input_invalid_shape_raises(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"games": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        kpi.load_measurements(str(p))


# =========================================================================== #
# 3. KPI 게이트 판정기 — CLI
# =========================================================================== #
def _run_cli(*args):
    return subprocess.run(
        [sys.executable, str(EVALUATOR_PATH), *args],
        capture_output=True, text=True, cwd=str(ROOT), timeout=60,
    )


def test_cli_default_markdown_pending_data():
    out = _run_cli()
    assert out.returncode == 0, out.stderr
    assert out.stdout.startswith("# NEXA 1차 검증 KPI 게이트 판정 리포트 (143-A)")
    assert "실측 데이터: 없음" in out.stdout
    assert out.stdout.count("**PENDING_DATA**") >= 14
    assert "PASS 0 · FAIL 0 · PENDING_DATA" in out.stdout


def test_cli_default_json_pending_data():
    out = _run_cli("--format", "json")
    assert out.returncode == 0, out.stderr
    report = json.loads(out.stdout)
    assert report["live_data_available"] is False
    assert all(g["decision"] == "PENDING_DATA" for g in report["games"].values())
    assert report["summary"]["PASS"] == 0 and report["summary"]["FAIL"] == 0


def test_cli_with_summary_input_and_games_filter(tmp_path):
    p = tmp_path / "summary.json"
    p.write_text(json.dumps({
        "report_date": "2026-12-26",
        "games": {
            "tft": {"first_search_browsers": 200, "research_rate_14d_pct": 15.0},
            "lol": {"first_search_browsers": 199, "research_rate_14d_pct": 15.0},
            "silver-palace": {"first_search_browsers": 200, "research_rate_14d_pct": 14.9},
        },
    }), encoding="utf-8")
    out = _run_cli("--input", str(p), "--games", "tft,lol,silver-palace", "--format", "json")
    assert out.returncode == 0, out.stderr
    report = json.loads(out.stdout)
    assert report["games"]["tft"]["decision"] == "PASS"
    assert report["games"]["lol"]["decision"] == "FAIL"
    assert report["games"]["silver-palace"]["decision"] == "FAIL"
    assert report["summary"] == {
        "total": 3, "PASS": 1, "FAIL": 2, "PENDING_DATA": 0, "ugc_open_eligible": ["tft"],
    }


def test_cli_with_events_input(tmp_path):
    p = tmp_path / "events.json"
    events = boundary_events(game="tft", browsers=200, zero_total=20, researched=3)
    p.write_text(json.dumps({"report_date": "2026-12-26", "events": events}), encoding="utf-8")
    out = _run_cli("--input", str(p), "--games", "tft", "--format", "json")
    assert out.returncode == 0, out.stderr
    report = json.loads(out.stdout)
    assert report["input"]["kind"] == "events"
    assert report["games"]["tft"]["decision"] == "PASS"


def test_cli_out_writes_file(tmp_path):
    dest = tmp_path / "out" / "kpi.md"
    out = _run_cli("--games", "tft", "--out", str(dest))
    assert out.returncode == 0, out.stderr
    assert out.stdout == ""
    text = dest.read_text(encoding="utf-8")
    assert "| tft | — | PENDING_DATA |" in text


def test_cli_missing_input_file_returns_2(tmp_path):
    out = _run_cli("--input", str(tmp_path / "nope.json"))
    assert out.returncode == 2
    assert "error:" in out.stderr


def test_cli_events_without_report_date_returns_2(tmp_path):
    p = tmp_path / "events.json"
    p.write_text(json.dumps({"events": []}), encoding="utf-8")
    out = _run_cli("--input", str(p))
    assert out.returncode == 2
    assert "report_date" in out.stderr


# =========================================================================== #
# 4. SQL 스키마 — 정적 검사
# =========================================================================== #
def test_sql_file_exists_and_is_marked_proposal_unverified():
    assert SQL_PATH.exists() and SQL
    for token in ("제안 초안", "미적용", "실제 Postgres 실행 미검증", "143-A"):
        assert token in SQL, token


def test_sql_declares_three_tables():
    for table in ("game_tips", "game_tip_votes", "game_tip_features"):
        assert re.search(rf"create table if not exists public\.{table}\b", SQL_NC, re.I), table


def test_sql_status_check_has_four_states():
    assert re.search(
        r"status in \('pending',\s*'published',\s*'hidden',\s*'rejected'\)", SQL_NC
    )


def test_sql_body_length_check_1_to_120():
    assert re.search(r"char_length\(body\) between 1 and 120", SQL_NC)
    assert guard.MAX_TIP_LEN == 120


def test_sql_xss_checks():
    assert "game_tips_body_no_html" in SQL_NC
    assert re.search(r"body !~ '\[<>\]'", SQL_NC)
    assert "game_tips_body_no_script_scheme" in SQL_NC
    assert "javascript|vbscript|data" in SQL_NC
    assert "game_tips_body_no_event_handler" in SQL_NC
    assert "game_tips_body_no_control_chars" in SQL_NC


def test_sql_pii_checks_present():
    for name in (
        "game_tips_body_no_email",
        "game_tips_body_no_url",
        "game_tips_body_no_phone",
        "game_tips_body_no_rrn_card",
    ):
        assert name in SQL_NC, name
    assert "[^[:space:]@]+@[^[:space:]@]+" in SQL_NC  # email
    assert "(https?://|www\\.)" in SQL_NC  # url
    assert "1588" not in SQL_NC  # 숫자 예시 하드코딩 없음(주석 제거본)


def test_sql_helpful_count_and_vote_unique():
    assert re.search(r"helpful_count\s+integer\s+not null\s+default 0", SQL_NC)
    assert "game_tips_helpful_count_nonneg" in SQL_NC and "helpful_count >= 0" in SQL_NC
    assert re.search(r"constraint\s+game_tip_votes_one_per_voter\s+unique\s*\(tip_id,\s*voter_hash\)", SQL_NC)
    assert "game_tip_votes_sync_helpful_count" in SQL_NC
    assert "set helpful_count = helpful_count + 1" in SQL_NC
    assert "after insert or delete on public.game_tip_votes" in SQL_NC.lower()


def test_sql_feature_enabled_defaults_closed_and_requires_kpi_pass():
    assert re.search(r"feature_enabled\s+boolean\s+not null\s+default false", SQL_NC)
    assert re.search(r"not feature_enabled or kpi_decision = 'PASS'", SQL_NC)
    assert "game_tips_enforce_feature_enabled" in SQL_NC
    assert "before insert on public.game_tips" in SQL_NC.lower()


def test_sql_votes_require_published_tip():
    assert "game_tip_votes_require_published" in SQL_NC
    assert "status <> 'published'" in SQL_NC


def test_sql_rls_default_deny_and_service_role_only_writes():
    for table in ("game_tip_features", "game_tips", "game_tip_votes"):
        assert re.search(rf"alter table public\.{table}\s+enable row level security", SQL_NC), table
        assert re.search(rf"revoke all on table public\.{table}\s+from anon, authenticated", SQL_NC), table
        assert re.search(
            rf"grant select, insert, update, delete on table public\.{table}\s+to service_role", SQL_NC
        ), table
        assert re.search(rf"create policy {table}_deny_public", SQL_NC), table
    assert SQL_NC.count("as restrictive") == 3
    assert SQL_NC.count("with check (false)") == 3
    assert SQL_NC.count("using (false)") == 3
    # 공개(anon/authenticated) 허용 정책이 없어야 한다
    assert not re.search(r"create policy[^;]*(to anon|to authenticated)[^;]*using \(true\)", SQL_NC, re.S | re.I)


def test_sql_has_no_seed_or_data_writes():
    assert not re.search(r"^\s*insert\s+into\b", SQL_NC, re.M | re.I)
    assert not re.search(r"^\s*copy\b", SQL_NC, re.M | re.I)
    assert "feature_enabled  boolean     not null default false" in SQL


def test_sql_does_not_store_raw_identifiers():
    # 최소 컬럼 화이트리스트: 원문 IP·브라우저 ID·이메일·전화·User-Agent 컬럼 금지
    for forbidden in ("ip_address", "raw_ip", "email", "phone_number", "user_agent", "browser_id"):
        assert not re.search(rf"^\s*{forbidden}\s+(text|varchar|uuid|inet)", SQL_NC, re.M | re.I), forbidden
    assert "author_hash" in SQL_NC and "voter_hash" in SQL_NC


def test_sql_is_idempotent_and_defines_required_triggers():
    assert SQL_NC.lower().count("if not exists") >= 7
    for trg in (
        "game_tips_normalize_body_trg",
        "game_tips_enforce_feature_enabled_trg",
        "game_tip_votes_require_published_trg",
        "game_tip_votes_sync_helpful_count_trg",
    ):
        assert trg in SQL_NC, trg
        assert re.search(rf"drop trigger if exists {trg}", SQL_NC), trg
    assert SQL_NC.lower().count("create or replace function") >= 5


def test_sql_shared_constants_match_guard():
    # 가드 상수와 SQL CHECK 의 120 · 상태 4종이 같은지 교차 확인
    assert guard.MAX_TIP_LEN == 120
    assert set(guard.ALLOWED_STATUSES) == {"pending", "published", "hidden", "rejected"}
    assert str(guard.MAX_TIP_LEN) in SQL_NC


# =========================================================================== #
# 5. SQL 스키마 — SQLite 시뮬레이터(제약·UNIQUE·helpful_count 증감)
# =========================================================================== #
def _make_db():
    con = sqlite3.connect(":memory:")
    con.executescript(
        """
        PRAGMA foreign_keys = ON;
        CREATE TABLE game_tip_features (
          game_slug TEXT PRIMARY KEY,
          feature_enabled INTEGER NOT NULL DEFAULT 0 CHECK (feature_enabled IN (0, 1)),
          kpi_decision TEXT NOT NULL DEFAULT 'PENDING_DATA'
            CHECK (kpi_decision IN ('PASS', 'FAIL', 'PENDING_DATA')),
          CHECK (feature_enabled = 0 OR kpi_decision = 'PASS')
        );
        CREATE TABLE game_tips (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          game_slug TEXT NOT NULL REFERENCES game_tip_features(game_slug),
          body TEXT NOT NULL
            CHECK (length(body) BETWEEN 1 AND 120)
            CHECK (body NOT LIKE '%<%' AND body NOT LIKE '%>%'),
          status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'published', 'hidden', 'rejected')),
          author_hash TEXT NOT NULL CHECK (length(author_hash) BETWEEN 32 AND 64),
          helpful_count INTEGER NOT NULL DEFAULT 0 CHECK (helpful_count >= 0),
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        CREATE TABLE game_tip_votes (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          tip_id INTEGER NOT NULL REFERENCES game_tips(id) ON DELETE CASCADE,
          voter_hash TEXT NOT NULL,
          UNIQUE (tip_id, voter_hash)
        );
        CREATE TRIGGER vote_ins AFTER INSERT ON game_tip_votes BEGIN
          UPDATE game_tips SET helpful_count = helpful_count + 1 WHERE id = NEW.tip_id;
        END;
        CREATE TRIGGER vote_del AFTER DELETE ON game_tip_votes BEGIN
          UPDATE game_tips SET helpful_count = MAX(helpful_count - 1, 0) WHERE id = OLD.tip_id;
        END;
        INSERT INTO game_tip_features (game_slug, feature_enabled, kpi_decision)
          VALUES ('tft', 1, 'PASS');
        INSERT INTO game_tip_features (game_slug, feature_enabled, kpi_decision)
          VALUES ('lol', 0, 'FAIL');
        """
    )
    return con


def _add_tip(con, body="초보는 1페이즈에 궁 아끼지 마라", game="tft", status="published"):
    cur = con.execute(
        "INSERT INTO game_tips (game_slug, body, status, author_hash) VALUES (?, ?, ?, ?)",
        (game, body, status, "a" * 64),
    )
    return cur.lastrowid


def test_sqlite_tip_body_length_and_html_checks():
    con = _make_db()
    assert _add_tip(con, body="가" * 120)  # 경계 120자 통과
    with pytest.raises(sqlite3.IntegrityError):
        _add_tip(con, body="가" * 121)
    with pytest.raises(sqlite3.IntegrityError):
        _add_tip(con, body="<script>alert(1)</script>")
    with pytest.raises(sqlite3.IntegrityError):
        _add_tip(con, body="")
    with pytest.raises(sqlite3.IntegrityError):
        _add_tip(con, status="open")


def test_sqlite_feature_enabled_cannot_open_without_kpi_pass():
    con = _make_db()
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(
            "UPDATE game_tip_features SET feature_enabled = 1 WHERE game_slug = 'lol'"
        )
    # PASS 게임은 켤 수 있고, 끌 수도 있다
    con.execute("UPDATE game_tip_features SET feature_enabled = 0 WHERE game_slug = 'tft'")
    con.execute("UPDATE game_tip_features SET feature_enabled = 1 WHERE game_slug = 'tft'")


def test_sqlite_unique_vote_prevents_duplicate_and_counts_helpful():
    con = _make_db()
    tip_id = _add_tip(con)
    con.execute("INSERT INTO game_tip_votes (tip_id, voter_hash) VALUES (?, ?)", (tip_id, "b" * 64))
    assert con.execute("SELECT helpful_count FROM game_tips WHERE id = ?", (tip_id,)).fetchone()[0] == 1

    # 같은 투표자 중복 추천 → UNIQUE 위반, 카운트 그대로
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO game_tip_votes (tip_id, voter_hash) VALUES (?, ?)", (tip_id, "b" * 64))
    assert con.execute("SELECT helpful_count FROM game_tips WHERE id = ?", (tip_id,)).fetchone()[0] == 1

    # 다른 투표자 → +1
    con.execute("INSERT INTO game_tip_votes (tip_id, voter_hash) VALUES (?, ?)", (tip_id, "c" * 64))
    assert con.execute("SELECT helpful_count FROM game_tips WHERE id = ?", (tip_id,)).fetchone()[0] == 2

    # 추천 삭제 → -1, 0 미만 없음
    con.execute("DELETE FROM game_tip_votes WHERE tip_id = ? AND voter_hash = ?", (tip_id, "b" * 64))
    assert con.execute("SELECT helpful_count FROM game_tips WHERE id = ?", (tip_id,)).fetchone()[0] == 1
    con.execute("DELETE FROM game_tip_votes WHERE tip_id = ?", (tip_id,))
    assert con.execute("SELECT helpful_count FROM game_tips WHERE id = ?", (tip_id,)).fetchone()[0] == 0


def test_sqlite_tip_delete_cascades_votes():
    con = _make_db()
    tip_id = _add_tip(con)
    con.execute("INSERT INTO game_tip_votes (tip_id, voter_hash) VALUES (?, ?)", (tip_id, "d" * 64))
    con.execute("DELETE FROM game_tips WHERE id = ?", (tip_id,))
    assert con.execute("SELECT COUNT(*) FROM game_tip_votes").fetchone()[0] == 0


# =========================================================================== #
# 6. 방어 모듈 — 길이 · 정규화 · XSS · PII · 금칙어
# =========================================================================== #
def test_guard_constants_match_requirements():
    assert guard.MAX_TIP_LEN == 120
    assert guard.RATE_LIMIT_PER_MINUTE == 3
    assert guard.RATE_LIMIT_PER_DAY == 10
    assert guard.MINUTE_WINDOW_SECONDS == 60
    assert guard.DAY_WINDOW_SECONDS == 86400
    assert set(guard.ALLOWED_STATUSES) == {"pending", "published", "hidden", "rejected"}


def test_normalize_collapses_whitespace_and_trims():
    assert guard.normalize_tip("  초보는  1페이즈에\n 궁 아끼지 마라  ") == "초보는 1페이즈에 궁 아끼지 마라"
    assert guard.normalize_tip("   \t\n ") is None
    assert guard.normalize_tip(None) is None


def test_length_boundary_120_pass_121_fail():
    ok = guard.validate_tip("가" * 120)
    assert ok["ok"] is True and ok["value"] == "가" * 120
    bad = guard.validate_tip("가" * 121)
    assert bad["ok"] is False and bad["reason"] == "too_long"
    assert bad["value"] is None
    assert "len:121/120" in bad["violations"]


@pytest.mark.parametrize("text", [None, "", "   ", "\n\t ", " \u00a0 "])
def test_empty_inputs_rejected(text):
    res = guard.validate_tip(text)
    assert res["ok"] is False and res["reason"] == "empty"


def test_control_chars_rejected():
    res = guard.validate_tip("팁\x00입니다")
    assert res["ok"] is False and res["reason"] == "control_chars"


@pytest.mark.parametrize("text", [
    "<script>alert(1)</script>",
    "<img src=x onerror=alert(1)>",
    "<b>굵게</b>",
    "＜script＞alert(1)＜/script＞",  # 전각 괄호는 NFKC 로 잡는다
    "javascript:alert(1)",
    "JaVaScRiPt: alert(1)",
    "data:text/html;base64,PHNjcmlwdD4=",
    "vbscript:msgbox(1)",
    "click onerror=alert(1)",
    "a < b",
    "a > b",
])
def test_xss_payloads_rejected(text):
    res = guard.validate_tip(text)
    assert res["ok"] is False, text
    assert res["reason"] == "xss", (text, res)
    assert all(v.startswith("xss:") for v in res["violations"])


@pytest.mark.parametrize("text", [
    "초보는 1페이즈에 궁 아끼지 마라",
    "실버 팰리스 2층 보스는 3분 뒤 광폭화",
    "증강 3택은 2-1에서 하나 더 나온다",
    "ㅅㅂㅍㄹㅅ 초성 검색 팁",
    "딜 ≥ 30% 나오면 교체",
    "2026-12-26 패치 기준",
    "1.5배 · 3번 추천",
    "LoL 26.24 증바람 티어표 기준",
])
def test_normal_tips_pass(text):
    res = guard.validate_tip(text)
    assert res["ok"] is True, (text, res)
    assert res["value"] == guard.normalize_tip(text)


@pytest.mark.parametrize("text,kind", [
    ("메일 hong@naver.com 로 보내줘", "email"),
    ("문의는 010-1234-5678", "phone"),
    ("+82 10-1234-5678 로 연락", "phone"),
    ("대표번호 1588-1234", "phone_kr_rep"),
    ("https://example.com/guide 참고", "url"),
    ("www.naver.com 에서 확인", "url"),
    ("900101-1234567 입니다", "rrn"),
    ("카드 4111-1111-1111-1111", "card"),
    ("계좌 1234567890123", "long_id"),
])
def test_pii_payloads_rejected(text, kind):
    res = guard.validate_tip(text)
    assert res["ok"] is False, text
    assert res["reason"] == "pii", (text, res)
    assert any(v.startswith("pii:") for v in res["violations"])
    assert kind in guard.pii_kinds(text)


def test_guard_pii_matches_search_pii_guard_patterns():
    for text in ("hong@naver.com", "010-1234-5678", "https://a.b", "900101-1234567", "4111-1111-1111-1111"):
        assert guard.pii_kinds(text) == search_pii_kinds(text)


def test_date_is_not_mistaken_for_phone():
    assert guard.validate_tip("2026-12-25 패치 기준")["ok"] is True


@pytest.mark.parametrize("text", [
    "시발 진짜 어렵다",
    "fuck this boss",
    "광고 문의 주세요",
    "discord.gg/abc123 초대",
    "텔레그램으로 연락",
    "계정판매 합니다",
    "free nitro 받아가세요",
    "카지노 gambling 사이트",
])
def test_banned_words_rejected(text):
    res = guard.validate_tip(text)
    assert res["ok"] is False, text
    assert res["reason"] == "banned_word", (text, res)
    assert any(v.startswith("banned:") for v in res["violations"])


@pytest.mark.parametrize("text", [
    "시발점 공략은 이렇다",     # 단어 경계 — '시발점' 은 비속어 아님
    "ㅅㅂㅍㄹㅅ 초성 검색",     # 실버 팰리스 초성 — 'ㅅㅂ' 금칙어를 넣지 않았다
    "scunthorpe 전략",
    "classic mode tip",
])
def test_word_boundary_avoids_false_positives(text):
    res = guard.validate_tip(text)
    assert res["ok"] is True, (text, res)


def test_priority_length_before_xss_and_xss_before_banned():
    long_xss = "<b>" + "가" * 130 + "</b>"
    assert guard.validate_tip(long_xss)["reason"] == "too_long"
    assert guard.validate_tip("<script>시발</script>")["reason"] == "xss"


def test_sanitize_tip_returns_value_or_none():
    assert guard.sanitize_tip("  좋은  팁  ") == "좋은 팁"
    assert guard.sanitize_tip("<script>x</script>") is None
    assert guard.sanitize_tip("") is None


def test_escape_html():
    assert guard.escape_html('<a href="x">&\'') == "&lt;a href=&quot;x&quot;&gt;&amp;&#39;"
    assert guard.escape_html(None) == ""


# =========================================================================== #
# 7. 방어 모듈 — 해시 · 슬라이딩 윈도우 레이트 리밋 · 제출 판정
# =========================================================================== #
def test_hash_identity_is_deterministic_hex_and_domain_separated():
    a = guard.hash_identity("1.2.3.4", kind="ip")
    b = guard.hash_identity("1.2.3.4", kind="ip")
    c = guard.hash_identity("1.2.3.4", kind="browser")
    assert a == b and a != c
    assert re.fullmatch(r"[a-f0-9]{64}", a)
    assert "1.2.3.4" not in a
    with pytest.raises(ValueError):
        guard.hash_identity("")
    with pytest.raises(ValueError):
        guard.hash_identity(None)


def test_rate_limit_minute_3_per_minute_sliding_window():
    rl = guard.SlidingWindowRateLimiter()
    key = "k" * 64
    for t in (0.0, 1.0, 2.0):
        assert rl.hit(key, now=t)["allowed"] is True
    blocked = rl.hit(key, now=59.9)
    assert blocked["allowed"] is False
    assert blocked["reason"] == "rate_limit_minute"
    assert 0 < blocked["retry_after_s"] <= 60
    # t=60.0 → t=0 은 창(now-60, now] 밖 → 1건 허용
    assert rl.hit(key, now=60.0)["allowed"] is True
    assert rl.hit(key, now=60.1)["allowed"] is False


def test_rate_limit_day_10_per_day():
    rl = guard.SlidingWindowRateLimiter()
    key = "d" * 64
    # 120초 간격 10건 → 분당 1건씩이라 분 제한은 걸리지 않는다
    for i in range(10):
        assert rl.hit(key, now=i * 120.0)["allowed"] is True, i
    blocked = rl.hit(key, now=10 * 120.0)
    assert blocked["allowed"] is False
    assert blocked["reason"] == "rate_limit_day"
    assert blocked["retry_after_s"] == pytest.approx(86400.0 - 1200.0)
    # 첫 시도(0초)가 하루 창 밖으로 나가면 다시 허용
    assert rl.hit(key, now=86400.0)["allowed"] is True


def test_rate_limit_keys_are_isolated_and_check_does_not_record():
    rl = guard.SlidingWindowRateLimiter(per_minute=2, per_day=5)
    for _ in range(5):
        assert rl.check("a", now=10.0)["allowed"] is True  # check 는 기록하지 않음
    assert rl.remaining("a", now=10.0) == {"minute": 2, "day": 5}
    assert rl.hit("a", now=10.0)["allowed"] and rl.hit("a", now=10.0)["allowed"]
    assert rl.hit("a", now=10.0)["allowed"] is False
    assert rl.hit("b", now=10.0)["allowed"] is True  # 키 격리
    assert rl.remaining("a", now=10.0) == {"minute": 0, "day": 3}
    rl.reset("a")
    assert rl.remaining("a", now=10.0) == {"minute": 2, "day": 5}


def test_rate_limit_requires_key_and_valid_limits():
    rl = guard.SlidingWindowRateLimiter()
    with pytest.raises(ValueError):
        rl.hit("", now=0)
    with pytest.raises(ValueError):
        rl.hit(None, now=0)
    with pytest.raises(ValueError):
        guard.SlidingWindowRateLimiter(per_minute=0)


def test_check_submission_returns_hash_not_raw_identity():
    raw = "203.0.113.7"
    res = guard.check_submission("  좋은  팁  ", raw)
    assert res["ok"] is True and res["value"] == "좋은 팁"
    assert re.fullmatch(r"[a-f0-9]{64}", res["identity_hash"])
    assert raw not in json.dumps(res, ensure_ascii=False)
    assert res["identity_hash"] == guard.hash_identity(raw)


def test_check_submission_accepts_precomputed_hash():
    h = guard.hash_identity("browser-xyz")
    res = guard.check_submission("좋은 팁", h)
    assert res["identity_hash"] == h


def test_check_submission_rate_limits_all_attempts():
    rl = guard.SlidingWindowRateLimiter(per_minute=2, per_day=5)
    # 첫 시도가 잘못된 본문이어도 시도 자체가 창에 기록된다
    r1 = guard.check_submission("가" * 200, "browser-1", rl, now=100.0)
    assert r1["ok"] is False and r1["reason"] == "too_long"
    r2 = guard.check_submission("좋은 팁", "browser-1", rl, now=101.0)
    assert r2["ok"] is True
    r3 = guard.check_submission("좋은 팁", "browser-1", rl, now=102.0)
    assert r3["ok"] is False and r3["reason"] == "rate_limit_minute"
    assert r3["value"] is None and r3["retry_after_s"] > 0
    # 다른 브라우저는 허용
    r4 = guard.check_submission("좋은 팁", "browser-2", rl, now=102.0)
    assert r4["ok"] is True


def test_check_submission_without_limiter_has_no_limit():
    for _ in range(20):
        assert guard.check_submission("좋은 팁", "browser-x")["ok"] is True


def test_check_submission_invalid_identity_raises():
    with pytest.raises(ValueError):
        guard.check_submission("좋은 팁", "")


# =========================================================================== #
# 8. 문서 · 소스 계약
# =========================================================================== #
def test_doc_exists_and_covers_required_topics():
    assert DOC_PATH.exists() and DOC
    for token in (
        "143-A",
        "PENDING_DATA",
        "first_search_browsers",
        "research_rate_14d_pct",
        "199",
        "200",
        "14.9",
        "15.0",
        "evaluate_kpi_gate.py",
        "143a_ugc_tips.sql",
        "ugc_moderation_guard.py",
        "game_tips",
        "game_tip_votes",
        "game_tip_features",
        "feature_enabled",
        "helpful_count",
        "UNIQUE",
        "RLS",
        "service_role",
        "120",
        "XSS",
        "PII",
        "금칙어",
        "레이트 리밋",
        "분당 3",
        "일당 10",
        "미검증",
    ):
        assert token in DOC, token


def test_doc_records_verification_results_and_draft_pr_rule():
    assert "pytest" in DOC
    assert "passed" in DOC
    assert "Draft PR" in DOC
    assert "병합" in DOC and "배포" in DOC


def test_scripts_have_no_network_or_db_calls():
    for path in (EVALUATOR_PATH, GUARD_PATH):
        src = path.read_text(encoding="utf-8")
        for forbidden in ("requests.", "urllib.request", "psycopg", "supabase.create_client", "socket."):
            assert forbidden not in src, (path.name, forbidden)


def test_evaluator_and_guard_do_not_fabricate_live_numbers():
    src = EVALUATOR_PATH.read_text(encoding="utf-8")
    assert "PENDING_DATA" in src
    assert "가짜 실측 수치" in src or "가짜 수치" in src
    # 기본 리포트에는 숫자 실측이 없어야 한다 — build_report() 기본값 검증으로 갈음
    report = kpi.build_report()
    assert report["live_data_available"] is False
    assert all(
        k["value"] is None for g in report["games"].values() for k in g["kpis"].values()
    )
