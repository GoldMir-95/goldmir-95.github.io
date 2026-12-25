#!/usr/bin/env python3
"""125-A 회귀 테스트 — 1차 검증 KPI 리포트 템플릿 · 임계치 판정 · 관찰 미완료 제외 · SQL 정합성.

    python3 -m pytest tests/125a/ -v

검증 범위
  1) data/templates/125a-kpi-report-template.json 스키마 — status(template_pending_live_data) ·
     site_visible false · KPI 목표(200 · 15.0) · 창/관찰 완료/제외 규칙 필드
  2) 실측 칸(live_report) 전부 null · PENDING / 합성 예시(synthetic_sample) 분리
  3) 임계치 판정 경계 — browsers 199/200/201 · retention 14.99/15.0/15.01 · None → PENDING
  4) 합성 표본 계산(scripts/kpi_report_125a.py) == 템플릿 expected
  5) 관찰 미완료(first_seen > D-14) · is_test · results<0 · PII 마스킹 · 창 경계 · 재검색 경계
  6) SQL 정합성 — PR #224 analytics_reports_5.sql ④ · PR #217 analytics.sql ④ (문서·템플릿 토큰,
     파일이 병합돼 있으면 실제 SQL 본문과 대조)
  7) docs/125a-release-gate-merge-sequence-and-kpi.md 필수 기록
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import kpi_report_125a as K  # noqa: E402

TEMPLATE_PATH = ROOT / "data" / "templates" / "125a-kpi-report-template.json"
HELPER_PATH = ROOT / "scripts" / "kpi_report_125a.py"
DOC_PATH = ROOT / "docs" / "125a-release-gate-merge-sequence-and-kpi.md"
PII_GUARD_PATH = ROOT / "scripts" / "search_pii_guard.py"
SQL_REPORTS = ROOT / "supabase" / "analytics_reports_5.sql"
SQL_ANALYTICS = ROOT / "supabase" / "analytics.sql"

TEMPLATE_TEXT = TEMPLATE_PATH.read_text(encoding="utf-8")
TEMPLATE = json.loads(TEMPLATE_TEXT)
DOC = DOC_PATH.read_text(encoding="utf-8")
HELPER_TEXT = HELPER_PATH.read_text(encoding="utf-8")

BASE_COMMIT = "95b1014f30880dfbe59691e417007196c70eb476"
D = "2026-12-26"

LIVE_NUMERIC_FIELDS = (
    "report_date", "window_start_kst", "window_end_kst",
    "first_search_browsers", "new_first_seen_browsers",
    "zero_result_events", "researched_events", "researched_rate_14d_pct",
    "excluded_incomplete_events", "incomplete_browsers",
    "unknown_results_events", "test_events_excluded", "pii_masked_events",
)

KST = timezone(timedelta(hours=9))


def ev(eid, session, ts, query, results, is_test=False):
    return {"id": eid, "session_id": session, "created_at": ts,
            "query_norm": query, "results": results, "is_test": is_test}


# --------------------------------------------------------------------------- #
# 1. 템플릿 스키마
# --------------------------------------------------------------------------- #
def test_template_is_valid_json_object():
    assert isinstance(TEMPLATE, dict)
    assert TEMPLATE["schema"] == "nexa-kpi-report-template"
    assert TEMPLATE["schema_version"] == "1.0.0"
    assert TEMPLATE["kpi_round"] == "125-A"
    assert TEMPLATE["created_at"] == "2026-12-26"


def test_template_status_pending_live_data_and_internal_only():
    assert TEMPLATE["status"] == "template_pending_live_data"
    assert TEMPLATE["site_visible"] is False
    assert TEMPLATE["data_status"]["live_data_available"] is False
    assert TEMPLATE["base_commit"] == BASE_COMMIT
    assert "사이트" in TEMPLATE["data_status"]["internal_only"]


def test_template_kpis_targets():
    kpis = {k["id"]: k for k in TEMPLATE["kpis"]}
    assert set(kpis) == {"first_search_browsers", "research_rate_14d_pct"}
    assert kpis["first_search_browsers"]["target"] == 200
    assert kpis["first_search_browsers"]["operator"] == ">="
    assert kpis["first_search_browsers"]["unit"] == "browsers"
    assert kpis["research_rate_14d_pct"]["target"] == 15.0
    assert kpis["research_rate_14d_pct"]["operator"] == ">="
    assert kpis["research_rate_14d_pct"]["unit"] == "percent"
    assert "PASS" in kpis["first_search_browsers"]["decision_rule"]
    assert "PENDING" in kpis["first_search_browsers"]["decision_rule"]
    assert "PENDING" in kpis["research_rate_14d_pct"]["decision_rule"]


def test_template_measurement_window_definition():
    w = TEMPLATE["measurement_window"]
    assert w["timezone"] == "Asia/Seoul"
    assert w["rule"] == "[D-13 00:00:00 KST, D+1 00:00:00 KST)"
    assert w["half_open"] is True
    assert w["days"] == 14
    assert w["start"] == {"offset_days": -13, "time": "00:00:00", "inclusive": True}
    assert w["end"] == {"offset_days": 1, "time": "00:00:00", "inclusive": False}
    assert w["utc_rule"] == "[D-14 15:00:00Z, D 15:00:00Z)"
    ex = w["example"]
    start, end = K.kst_window(ex["report_date"])
    assert start.isoformat() == ex["start_kst"] == "2026-12-13T00:00:00+09:00"
    assert end.isoformat() == ex["end_kst"] == "2026-12-27T00:00:00+09:00"
    assert start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == ex["start_utc"]
    assert end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") == ex["end_utc"]


def test_template_observation_cohort_complete_rule():
    c = TEMPLATE["observation_cohort"]
    assert c["browser_key"] == "session_id"
    assert c["complete_rule"] == "first_seen <= report_date - 14"
    assert "first_seen = D-14" in c["complete_boundary"]["include"]
    assert "first_seen = D-13" in c["complete_boundary"]["exclude"]
    assert "first_seen = D" in c["complete_boundary"]["exclude"]
    assert c["researched_boundary"]["exclude"] == ["zero_date 당일(0일)", "zero_date+15일 00:00:00 KST"]
    assert "round(" in c["formula"] and "null" in c["formula"]
    for col in ("zero_result_events", "researched_events", "researched_rate_pct",
                "excluded_incomplete_events", "incomplete_browsers",
                "unknown_results_events", "test_events_excluded"):
        assert col in c["companion_columns"]


def test_template_exclusions_and_pii_masking():
    ex = TEMPLATE["exclusions"]
    assert set(ex) == {"is_test_true", "results_lt_zero", "observation_incomplete", "pii_masked"}
    assert all(v["applied"] is True for v in ex.values())
    assert "first_seen > report_date - 14" in ex["observation_incomplete"]["rule"]
    pii = TEMPLATE["pii_masking"]
    assert pii["reference"] == "scripts/search_pii_guard.py (sanitize_query · MAX_LEN=80)"
    assert PII_GUARD_PATH.is_file()
    assert "null" in pii["rule"]


def test_live_report_all_null_pending():
    live = TEMPLATE["live_report"]
    for f in LIVE_NUMERIC_FIELDS:
        assert live[f] is None, f"live_report.{f} 는 실측 전이라 null 이어야 합니다"
    assert live["decision_first_search_browsers"] == "PENDING"
    assert live["decision_research_rate_14d_pct"] == "PENDING"
    assert live["decision_overall"] == "PENDING"
    assert "실측" in live["note"]


def test_synthetic_sample_separated_and_labelled():
    s = TEMPLATE["synthetic_sample"]
    assert s["is_synthetic"] is True
    assert "합성" in s["label"] and "실측 아님" in s["label"]
    assert "live_report" in s["label"]
    assert s["report_date"] == D
    assert len(s["events"]) == 31
    ids = [e["id"] for e in s["events"]]
    assert len(ids) == len(set(ids))
    assert "live_report" in TEMPLATE and "synthetic_sample" in TEMPLATE
    # 합성 값이 실측 칸으로 새지 않았는지 (live 는 여전히 null)
    assert TEMPLATE["live_report"]["first_search_browsers"] is None
    assert TEMPLATE["live_report"]["researched_rate_14d_pct"] is None


# --------------------------------------------------------------------------- #
# 2. 임계치 판정 경계
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value,expected", [(199, "FAIL"), (200, "PASS"), (201, "PASS"), (0, "FAIL"), (None, "PENDING")])
def test_threshold_first_search_browsers(value, expected):
    assert K.evaluate_kpi("first_search_browsers", value) == expected


@pytest.mark.parametrize("value,expected", [
    (14.99, "FAIL"), (15.0, "PASS"), (15.01, "PASS"), (0.0, "FAIL"), (None, "PENDING"),
])
def test_threshold_research_rate(value, expected):
    assert K.evaluate_kpi("research_rate_14d_pct", value) == expected


def test_threshold_overall_decision_boundaries():
    assert K.evaluate(200, 15.0)["decision"] == "PASS"
    assert K.evaluate(199, 15.0)["decision"] == "FAIL"
    assert K.evaluate(200, 14.99)["decision"] == "FAIL"
    assert K.evaluate(199, 14.99)["decision"] == "FAIL"
    # 값이 없으면 미측정 → PENDING (FAIL 로 보지 않는다)
    assert K.evaluate(None, None)["decision"] == "PENDING"
    assert K.evaluate(200, None)["decision"] == "PENDING"
    assert K.evaluate(None, 15.0)["decision"] == "PENDING"
    res = K.evaluate(200, 15.0)
    assert res["kpis"]["first_search_browsers"]["target"] == 200
    assert res["kpis"]["research_rate_14d_pct"]["target"] == 15.0
    assert res["kpis"]["first_search_browsers"]["operator"] == ">="


def test_evaluate_unknown_metric_raises():
    with pytest.raises(KeyError):
        K.evaluate_kpi("no_such_metric", 1)


def test_live_report_evaluates_to_pending():
    live = TEMPLATE["live_report"]
    res = K.evaluate(live["first_search_browsers"], live["researched_rate_14d_pct"])
    assert res["decision"] == "PENDING"
    assert res["kpis"]["first_search_browsers"]["decision"] == "PENDING"
    assert res["kpis"]["research_rate_14d_pct"]["decision"] == "PENDING"


# --------------------------------------------------------------------------- #
# 3. 합성 표본 계산 == expected
# --------------------------------------------------------------------------- #
def test_synthetic_sample_recompute_matches_expected():
    exp = TEMPLATE["synthetic_sample"]["expected"]
    got = K.run_synthetic_sample(TEMPLATE)
    for key in ("first_search_browsers", "new_first_seen_browsers", "zero_result_events",
                "researched_events", "researched_rate_14d_pct", "excluded_incomplete_events",
                "incomplete_browsers", "unknown_results_events", "test_events_excluded",
                "pii_masked_events", "complete_browsers", "browsers_total"):
        assert got[key] == exp[key], f"{key}: got={got[key]!r} expected={exp[key]!r}"
    assert got["decision"] == exp["decisions"]["overall"]


def test_synthetic_sample_expected_numbers():
    exp = TEMPLATE["synthetic_sample"]["expected"]
    assert exp["first_search_browsers"] == 9
    assert exp["new_first_seen_browsers"] == 2
    assert exp["zero_result_events"] == 7
    assert exp["researched_events"] == 3
    assert exp["researched_rate_14d_pct"] == 42.86       # 3/7*100 = 42.857… → 42.86
    assert exp["excluded_incomplete_events"] == 2
    assert exp["incomplete_browsers"] == 2
    assert exp["unknown_results_events"] == 1
    assert exp["test_events_excluded"] == 3
    assert exp["pii_masked_events"] == 1
    assert exp["complete_browsers"] == 7
    assert exp["browsers_total"] == 9
    assert exp["window_start_kst"] == "2026-12-13T00:00:00+09:00"
    assert exp["window_end_kst"] == "2026-12-27T00:00:00+09:00"


def test_synthetic_sample_decisions_match_evaluate():
    exp = TEMPLATE["synthetic_sample"]["expected"]
    assert exp["decisions"] == {
        "first_search_browsers": "FAIL",      # 9 < 200
        "research_rate_14d_pct": "PASS",      # 42.86 >= 15.0
        "overall": "FAIL",
    }
    dec = K.evaluate(exp["first_search_browsers"], exp["researched_rate_14d_pct"])
    assert dec["decision"] == exp["decisions"]["overall"]


# --------------------------------------------------------------------------- #
# 4. 관찰 미완료 · 경계 · 제외 규칙 (합성 표본에서 케이스별 확인)
# --------------------------------------------------------------------------- #
def test_incomplete_observation_excluded_from_denominator():
    events = TEMPLATE["synthetic_sample"]["events"]
    res = K.compute_research_rate(events, D)
    # first_seen=D-13(b-c3) · D(b-c4) 브라우저의 0건 이벤트 2건은 분모에서 빠진다
    assert res["excluded_incomplete_events"] == 2
    assert res["incomplete_browsers"] == 2
    complete = K.complete_browsers(events, D)
    assert "b-c3" not in complete and "b-c4" not in complete
    assert "b-c2" in complete        # first_seen = D-14 → 포함
    assert K.observation_cutoff(D) == date(2026, 12, 12)


@pytest.mark.parametrize("first_seen_day,expected_complete", [
    ("2026-12-12", True),    # D-14 포함
    ("2026-12-13", False),   # D-13 제외
    ("2026-12-26", False),   # D 제외
    ("2026-12-11", True),
])
def test_complete_boundary_rule(first_seen_day, expected_complete):
    events = [ev("1", "b", f"{first_seen_day}T09:00:00+09:00", "q", 1)]
    assert ("b" in K.complete_browsers(events, D)) is expected_complete


def test_is_test_excluded_everywhere():
    events = TEMPLATE["synthetic_sample"]["events"]
    res = K.compute_research_rate(events, D)
    assert res["test_events_excluded"] == 3
    # is_test 이벤트만 있는 b-test 는 브라우저 수에도 잡히지 않는다
    assert K.count_first_search_browsers(events, D)["first_search_browsers"] == 9
    assert "b-test" not in K.first_seen_by_browser(events)
    # is_test 재검색은 분자를 만들지 못한다 (b-c9 e24 0건 → e27 is_test 재검색)
    # → researched 3건 중 b-c9 것은 없다


def test_is_test_does_not_move_first_seen():
    events = [
        ev("1", "b", "2026-12-05T09:00:00+09:00", "q", 1),               # 실제 first_seen
        ev("2", "b", "2026-11-01T09:00:00+09:00", "q", 1, is_test=True),  # 테스트 이력은 무시
    ]
    assert K.first_seen_by_browser(events)["b"] == date(2026, 12, 5)


def test_results_lt_zero_excluded_and_counted():
    events = TEMPLATE["synthetic_sample"]["events"]
    res = K.compute_research_rate(events, D)
    assert res["unknown_results_events"] == 1     # b-c8 e22 results=-1
    # results<0 은 재검색(researched)으로 인정되지 않는다: b-c8 e21 0건 → e22(-1) 만 있으므로 미재검색


def test_zero_result_without_reresearch_not_counted():
    events = [
        ev("1", "b", "2026-11-01T09:00:00+09:00", "q", 1),
        ev("2", "b", "2026-12-20T09:00:00+09:00", "q", 0),
    ]
    res = K.compute_research_rate(events, D)
    assert res["zero_result_events"] == 1 and res["researched_events"] == 0
    assert res["researched_rate_14d_pct"] == 0.0


def test_pii_masked_rows_excluded():
    events = TEMPLATE["synthetic_sample"]["events"]
    res = K.compute_research_rate(events, D)
    assert res["pii_masked_events"] == 1          # e28 query_norm=None · results=0 이지만 분모 아님
    masked = [e for e in events if e["query_norm"] is None]
    assert masked and masked[0]["results"] == 0
    only_masked = masked + [ev("x", "c", "2026-12-01T09:00:00+09:00", "ok", 1)]
    r2 = K.compute_research_rate(only_masked, D)
    assert r2["zero_result_events"] == 0 and r2["researched_rate_14d_pct"] is None
    assert K.evaluate_kpi("research_rate_14d_pct", r2["researched_rate_14d_pct"]) == "PENDING"


def test_window_start_inclusive_end_exclusive():
    base = [ev("f", "old", "2026-12-01T09:00:00+09:00", "q", 1)]
    at_start = base + [ev("a", "old", "2026-12-13T00:00:00+09:00", "q", 0)]
    before = base + [ev("b", "old", "2026-12-12T23:59:59+09:00", "q", 0)]
    at_end = base + [ev("c", "old", "2026-12-27T00:00:00+09:00", "q", 0)]
    assert K.compute_research_rate(at_start, D)["zero_result_events"] == 1
    assert K.compute_research_rate(before, D)["zero_result_events"] == 0
    assert K.compute_research_rate(at_end, D)["zero_result_events"] == 0


@pytest.mark.parametrize("offset,expected", [
    (timedelta(0), 0),                                            # 당일(0일) 00:00 → 제외
    (timedelta(hours=23, minutes=59, seconds=59), 0),             # 당일 23:59:59 → 제외
    (timedelta(days=1), 1),                                       # +1일 00:00:00 → 포함
    (timedelta(days=14, hours=23, minutes=59, seconds=59), 1),    # +14일 23:59:59 → 포함
    (timedelta(days=15), 0),                                      # +15일 00:00:00 → 제외
])
def test_reresearch_boundary_offsets(offset, expected):
    zero_date_start = datetime(2026, 12, 15, 0, 0, tzinfo=KST)   # zero_date = 2026-12-15
    r_dt = zero_date_start + offset
    events = [
        ev("old", "b", "2026-11-01T09:00:00+09:00", "q", 1),
        ev("z", "b", "2026-12-15T09:00:00+09:00", "q", 0),
        ev("r", "b", r_dt.isoformat(), "q", 2),
    ]
    assert K.compute_research_rate(events, D)["researched_events"] == expected


def test_reresearch_requires_same_query_and_results_ge_zero_and_not_self():
    base = [
        ev("old", "b", "2026-11-01T09:00:00+09:00", "q", 1),
        ev("z", "b", "2026-12-20T09:00:00+09:00", "q", 0),
    ]
    # 다른 검색어 재검색 → 불인정
    other = base + [ev("r", "b", "2026-12-21T09:00:00+09:00", "other", 2)]
    assert K.compute_research_rate(other, D)["researched_events"] == 0
    # results<0 → 불인정
    neg = base + [ev("r", "b", "2026-12-21T09:00:00+09:00", "q", -1)]
    assert K.compute_research_rate(neg, D)["researched_events"] == 0
    # is_test 재검색 → 불인정
    tst = base + [ev("r", "b", "2026-12-21T09:00:00+09:00", "q", 2, is_test=True)]
    assert K.compute_research_rate(tst, D)["researched_events"] == 0
    # 같은 이벤트 자신은 재검색이 아니다
    assert K.compute_research_rate([base[0], base[1]], D)["researched_events"] == 0


def test_rate_rounding_half_up_and_zero_denominator_null():
    # 2/3*100 = 66.666… → 66.67 (검색어는 각각 달라 자기 검색어 재검색만 인정)
    events = [
        ev("old1", "b1", "2026-11-01T09:00:00+09:00", "qa", 1),
        ev("old2", "b2", "2026-11-01T09:00:00+09:00", "qb", 1),
        ev("old3", "b3", "2026-11-01T09:00:00+09:00", "qc", 1),
        ev("z1", "b1", "2026-12-20T09:00:00+09:00", "qa", 0),
        ev("z2", "b2", "2026-12-20T09:00:00+09:00", "qb", 0),
        ev("z3", "b3", "2026-12-20T09:00:00+09:00", "qc", 0),
        ev("r1", "b1", "2026-12-21T09:00:00+09:00", "qa", 1),
        ev("r2", "b2", "2026-12-21T09:00:00+09:00", "qb", 1),
    ]
    res = K.compute_research_rate(events, D)
    assert res["zero_result_events"] == 3 and res["researched_events"] == 2
    assert res["researched_rate_14d_pct"] == 66.67
    # 분모 0 → null → PENDING
    empty = K.compute_research_rate([ev("old", "b", "2026-11-01T09:00:00+09:00", "q", 1)], D)
    assert empty["zero_result_events"] == 0 and empty["researched_rate_14d_pct"] is None
    assert K.evaluate_kpi("research_rate_14d_pct", empty["researched_rate_14d_pct"]) == "PENDING"


def test_first_search_browsers_counts_window_searchers_and_new_browsers():
    events = TEMPLATE["synthetic_sample"]["events"]
    got = K.count_first_search_browsers(events, D)
    assert got == {"first_search_browsers": 9, "new_first_seen_browsers": 2}
    # 창 밖 검색만 있는 브라우저는 세지 않는다
    out = [ev("x", "only-out", "2026-12-12T23:59:59+09:00", "q", 1)]
    assert K.count_first_search_browsers(out, D)["first_search_browsers"] == 0
    # is_test · PII 마스킹 행은 브라우저 수에 넣지 않는다
    assert K.count_first_search_browsers([ev("t", "t", "2026-12-20T09:00:00+09:00", "q", 1, is_test=True)], D)["first_search_browsers"] == 0
    assert K.count_first_search_browsers([ev("p", "p", "2026-12-20T09:00:00+09:00", None, 1)], D)["first_search_browsers"] == 0


def test_window_kst_dates_helper():
    days = K.window_kst_dates(D)
    assert len(days) == 14
    assert days[0] == date(2026, 12, 13) and days[-1] == date(2026, 12, 26)


# --------------------------------------------------------------------------- #
# 5. SQL 정합성 (PR #224 · PR #217 ④ 절)
# --------------------------------------------------------------------------- #
def test_template_sql_alignment_references_pr224_and_pr217():
    sa = TEMPLATE["sql_alignment"]
    refs = {(r["pr"], r["file"]) for r in sa["references"]}
    assert (224, "analytics_reports_5.sql") in refs
    assert (217, "analytics.sql") in refs
    for r in sa["references"]:
        assert r["state_at_125a"] == "open_pr_not_merged"
        assert "④" in r["section"]
    assert len(sa["tokens"]) >= 10
    assert any("first_seen <= p.report_date - 14" in t for t in sa["tokens"])
    assert any("report_date - 13" in t for t in sa["tokens"])
    assert any("test_events_excluded" in t for t in sa["tokens"])


def test_doc_cites_kpi_sql_and_merge_sequence():
    for token in (
        BASE_COMMIT, "125-A", "[D-13 00:00:00 KST, D+1 00:00:00 KST)",
        "first_seen <= report_date - 14", "template_pending_live_data",
        "200", "15%", "PR #224", "PR #217", "analytics_reports_5.sql",
        "analytics.sql", "④", "tool-pages.css", "CHANGELOG.md", "HANDOFF.md",
        "Draft", "병합·운영 배포",
    ):
        assert token in DOC, f"문서에 필수 기록 누락: {token!r}"
    for pr in range(212, 228):
        assert f"#{pr}" in DOC, f"문서에 PR #{pr} 기록 누락"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _sql_tokens_match(text: str, tokens) -> list[str]:
    nt = _norm(text)
    return [t for t in tokens if _norm(t) not in nt]


def test_sql_files_if_merged_contain_same_tokens():
    """120-A·122-A ④ 절이 병합돼 있으면 템플릿 토큰이 실제 SQL 본문에 모두 있어야 한다.

    아직 미병합(source 기준)이면 템플릿이 open_pr_not_merged 로 표기돼 있는지만 확인한다.
    """
    tokens = TEMPLATE["sql_alignment"]["tokens"]
    checked = 0
    if SQL_REPORTS.is_file():
        text = SQL_REPORTS.read_text(encoding="utf-8")
        assert "researched_rate_pct" in text
        missing = _sql_tokens_match(text, tokens)
        assert not missing, f"analytics_reports_5.sql ④ 토큰 누락: {missing}"
        checked += 1
    if SQL_ANALYTICS.is_file() and "first_seen <= p.report_date - 14" in SQL_ANALYTICS.read_text(encoding="utf-8"):
        text = SQL_ANALYTICS.read_text(encoding="utf-8")
        missing = _sql_tokens_match(text, tokens)
        assert not missing, f"analytics.sql ④ 토큰 누락: {missing}"
        checked += 1
    if checked == 0:
        refs = TEMPLATE["sql_alignment"]["references"]
        assert all(r["state_at_125a"] == "open_pr_not_merged" for r in refs)


def test_sql_section4_bodies_equal_when_both_merged():
    """두 SQL ④ 절 본문이 병합돼 있으면 공백 정규화 기준으로 완전히 같다(실측)."""
    if not (SQL_REPORTS.is_file() and SQL_ANALYTICS.is_file()):
        pytest.skip("PR #224 / #217 SQL 미병합(source 기준)")
    rep = SQL_REPORTS.read_text(encoding="utf-8")
    ana = SQL_ANALYTICS.read_text(encoding="utf-8")
    if "-- ④" not in ana and "first_seen <= p.report_date - 14" not in ana:
        pytest.skip("PR #217 ④ 절 미병합")
    def body(text, marker):
        i = text.index(marker)
        j = text.index("with params as (", i)
        k = text.index("from researched;", j) + len("from researched;")
        return _norm(text[j:k])
    assert body(rep, "-- 4 14일 KST 재검색률") == body(ana, "-- ④ 관찰 완료 브라우저 코호트 기준 14일 KST 재검색률")


# --------------------------------------------------------------------------- #
# 6. 기존 스냅샷 보호 — data/·scripts/ 에 민감 단어를 새로 넣지 않는다 (113-A supa_refs)
# --------------------------------------------------------------------------- #
def test_new_files_do_not_add_supabase_postgres_tokens():
    pat = re.compile(r"\bsupabase\b|\bpostgres(?:ql)?\b", re.I)
    assert not pat.search(TEMPLATE_TEXT), "템플릿 JSON 에 supabase/postgres 단어 금지 (113-A supa_refs 스냅샷)"
    assert not pat.search(HELPER_TEXT), "헬퍼 스크립트에 supabase/postgres 단어 금지 (113-A supa_refs 스냅샷)"


def test_template_documents_reproducibility_fields():
    assert TEMPLATE["data_status"]["live_fields_rule"]
    assert TEMPLATE["kpis"][0]["definition_note"]
    assert TEMPLATE["observation_cohort"]["browser_key_note"]
    assert "scripts/search_pii_guard.py" in TEMPLATE["pii_masking"]["reference"]
