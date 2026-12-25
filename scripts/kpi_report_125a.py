"""125-A — NEXA 1차 검증 KPI 리포트 템플릿 계산·판정 헬퍼 (레퍼런스 구현).

실측 데이터는 아직 없다(사이트에 수집이 붙기 전). 이 모듈은
`data/templates/125a-kpi-report-template.json` 의 정의·합성 예시를 같은 규칙으로
계산하고, 임계치 판정(PASS / FAIL / PENDING)을 내는 순수 함수만 둔다.

1차 검증 KPI (내부 기준 · 사이트 미표시)
  ① 첫 검색 브라우저 200개 이상   → metric key `first_search_browsers`
  ② 14일 KST 재검색률 15% 이상     → metric key `research_rate_14d_pct`

집계 규칙 (PR #224 122-A `analytics_reports_5.sql` ④ 절 · PR #217 120-A
`analytics.sql` ④ 절과 같은 창·제외·경계):
  * 측정 창  [D-13 00:00:00 KST, D+1 00:00:00 KST)  = 14개 KST 달력일 (반열린 구간)
  * 브라우저 대리 키 = `session_id` (30분 anchor 세션 UUID — 현 스키마에 브라우저 ID 없음)
  * first_seen = 그 브라우저의 비테스트 검색 전체 이력 중 가장 이른 KST 날짜
  * 관찰 기간 = [first_seen+1일 00:00 KST, first_seen+15일 00:00 KST)
  * 관찰 완료 ⇔ first_seen <= report_date - 14
  * 제외: is_test=true · results<0(unknown) · 관찰 미완료 브라우저의 0건 이벤트 ·
    PII 마스킹(query_norm 없음) 행

이 파일은 SQL 을 실행하지 않는다. 실제 DB 서버 실행은 미검증이다(제안 단계).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

KST = timezone(timedelta(hours=9))

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = ROOT / "data" / "templates" / "125a-kpi-report-template.json"

TARGET_FIRST_SEARCH_BROWSERS = 200
TARGET_RESEARCH_RATE_14D_PCT = 15.0
TARGETS = {
    "first_search_browsers": TARGET_FIRST_SEARCH_BROWSERS,
    "research_rate_14d_pct": TARGET_RESEARCH_RATE_14D_PCT,
}

WINDOW_DAYS = 14
WINDOW_START_OFFSET_DAYS = -13   # D-13 00:00 KST (포함)
WINDOW_END_OFFSET_DAYS = 1       # D+1 00:00 KST (미포함)

OBSERVATION_OFFSET_DAYS = -14    # 관찰 완료: first_seen <= report_date - 14
RESEARCH_AFTER_DAYS = 1          # 재검색 인정 시작: zero_date + 1일 00:00 KST
RESEARCH_BEFORE_DAYS = 15        # 재검색 인정 끝(미포함): zero_date + 15일 00:00 KST

DECISIONS = ("PASS", "FAIL", "PENDING")


# --------------------------------------------------------------------------- #
# 날짜·시각 도우미
# --------------------------------------------------------------------------- #
def as_date(value) -> date:
    """date / datetime / 'YYYY-MM-DD' → date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def as_kst_datetime(value) -> datetime:
    """aware datetime / ISO 문자열 → KST aware datetime. naive 는 KST 로 본다."""
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


def kst_window(report_date) -> tuple[datetime, datetime]:
    """측정 창 [D-13 00:00:00 KST, D+1 00:00:00 KST) — 반열린 구간."""
    d = as_date(report_date)
    day0 = datetime(d.year, d.month, d.day, tzinfo=KST)
    return day0 + timedelta(days=WINDOW_START_OFFSET_DAYS), day0 + timedelta(days=WINDOW_END_OFFSET_DAYS)


def window_kst_dates(report_date) -> list[date]:
    """창 안 14개 KST 달력일 목록 (D-13 ~ D)."""
    dim = as_date(report_date)
    return [dim - timedelta(days=k) for k in range(13, -1, -1)]


def observation_cutoff(report_date) -> date:
    """관찰 완료 브라우저 경계: first_seen <= report_date - 14."""
    return as_date(report_date) + timedelta(days=OBSERVATION_OFFSET_DAYS)


def _round_half_up(value: Decimal, places: int = 2) -> float:
    """SQL round(numeric, 2) 와 같은 반올림(사사오입)."""
    q = Decimal(1).scaleb(-places)
    return float(value.quantize(q, rounding=ROUND_HALF_UP))


# --------------------------------------------------------------------------- #
# 이벤트 정규화
# --------------------------------------------------------------------------- #
def _event_dt(ev: dict) -> datetime:
    return as_kst_datetime(ev["created_at"])


def _is_valid(ev: dict) -> bool:
    """비테스트이고 PII 마스킹(query_norm 없음)이 아닌 검색 이벤트."""
    return (not bool(ev.get("is_test"))) and ev.get("query_norm") is not None


def first_seen_by_browser(events) -> dict[str, date]:
    """브라우저 키별 first_seen — 비테스트 검색 전체 이력 중 가장 이른 KST 날짜."""
    first: dict[str, date] = {}
    for ev in events:
        if not _is_valid(ev):
            continue
        d = _event_dt(ev).date()
        key = ev["session_id"]
        if key not in first or d < first[key]:
            first[key] = d
    return first


def complete_browsers(events, report_date) -> set[str]:
    """관찰 기간이 보고 경계까지 끝난(관찰 완료) 브라우저 집합."""
    cutoff = observation_cutoff(report_date)
    return {b for b, fs in first_seen_by_browser(events).items() if fs <= cutoff}


# --------------------------------------------------------------------------- #
# KPI ① 첫 검색 브라우저
# --------------------------------------------------------------------------- #
def count_first_search_browsers(events, report_date) -> dict:
    """KPI ① 첫 검색 브라우저 수.

    - `first_search_browsers`: 창 [D-13 00:00 KST, D+1 00:00 KST) 안에 비테스트 검색을
      1건 이상 남긴 고유 브라우저 키(session_id) 수. (지시 보드 "첫 검색 브라우저
      200개 이상"의 운영 해석 — 창 안에서 검색을 시작한 브라우저)
    - `new_first_seen_browsers`: 그중 전체 이력의 first_seen 이 창 안(날짜 D-13~D)인
      신규 브라우저 수 (보조 지표).
    """
    start, end = kst_window(report_date)
    searched: set[str] = set()
    for ev in events:
        if not _is_valid(ev):
            continue
        dt = _event_dt(ev)
        if start <= dt < end:
            searched.add(ev["session_id"])
    days = set(window_kst_dates(report_date))
    first = first_seen_by_browser(events)
    new_in_window = {b for b in searched if first.get(b) in days}
    return {
        "first_search_browsers": len(searched),
        "new_first_seen_browsers": len(new_in_window),
    }


# --------------------------------------------------------------------------- #
# KPI ② 14일 KST 재검색률 (관찰 완료 브라우저 코호트)
# --------------------------------------------------------------------------- #
def compute_research_rate(events, report_date) -> dict:
    """14일 KST 재검색률 — analytics ④ 절과 같은 규칙.

    - 분모(zero_result_events): 창 안 results=0 · is_test=false · PII 아님 ·
      관찰 완료 브라우저(first_seen <= D-14)의 0건 이벤트 수
    - 분자(researched_events): 그중 [zero_date+1일 00:00 KST, zero_date+15일 00:00 KST)
      안에 같은 query_norm 재검색(results>=0 · is_test=false · 자기 자신 제외)이
      1건 이상 있는 이벤트 수 (당일 0일 제외 · +15일 00:00:00 KST 제외)
    - researched_rate_14d_pct: round(분자 ÷ 분모 × 100, 2) · 분모 0 → None
    - 별도 건수: excluded_incomplete_events · incomplete_browsers ·
      unknown_results_events · test_events_excluded · pii_masked_events
    """
    rd = as_date(report_date)
    start, end = kst_window(rd)
    complete = complete_browsers(events, rd)
    first = first_seen_by_browser(events)

    valid_events = [ev for ev in events if _is_valid(ev)]
    window_valid = [ev for ev in valid_events if start <= _event_dt(ev) < end]

    zero_all = [ev for ev in window_valid if ev.get("results") == 0]
    zero_events = [ev for ev in zero_all if ev["session_id"] in complete]
    excluded_zero = [ev for ev in zero_all if ev["session_id"] not in complete]

    researched = 0
    for z in zero_events:
        z_date = _event_dt(z).date()
        lo = datetime(z_date.year, z_date.month, z_date.day, tzinfo=KST) + timedelta(days=RESEARCH_AFTER_DAYS)
        hi = datetime(z_date.year, z_date.month, z_date.day, tzinfo=KST) + timedelta(days=RESEARCH_BEFORE_DAYS)
        hit = False
        for r in valid_events:
            if r.get("id") == z.get("id"):
                continue
            if r.get("query_norm") != z.get("query_norm"):
                continue
            if r.get("results") is None or r.get("results") < 0:
                continue
            if lo <= _event_dt(r) < hi:
                hit = True
                break
        if hit:
            researched += 1

    denom = len(zero_events)
    rate = None if denom == 0 else _round_half_up(Decimal(researched * 100) / Decimal(denom))

    unknown_results = sum(1 for ev in window_valid
                          if (ev.get("results") is not None and ev.get("results") < 0)
                          and ev["session_id"] in complete)
    test_excluded = sum(1 for ev in events
                        if bool(ev.get("is_test")) and start <= _event_dt(ev) < end)
    pii_masked = sum(1 for ev in events
                     if (not bool(ev.get("is_test"))) and ev.get("query_norm") is None
                     and start <= _event_dt(ev) < end)

    return {
        "zero_result_events": denom,
        "researched_events": researched,
        "researched_rate_14d_pct": rate,
        "excluded_incomplete_events": len(excluded_zero),
        "incomplete_browsers": len({ev["session_id"] for ev in excluded_zero}),
        "unknown_results_events": unknown_results,
        "test_events_excluded": test_excluded,
        "pii_masked_events": pii_masked,
        "complete_browsers": len(complete),
        "browsers_total": len(first),
    }


# --------------------------------------------------------------------------- #
# 임계치 판정
# --------------------------------------------------------------------------- #
def evaluate_kpi(metric: str, value) -> str:
    """단일 KPI 판정 — None 은 PENDING, 임계치 이상(>=)이면 PASS, 아니면 FAIL."""
    if metric not in TARGETS:
        raise KeyError(f"unknown KPI metric: {metric!r}")
    if value is None:
        return "PENDING"
    return "PASS" if float(value) >= float(TARGETS[metric]) else "FAIL"


def evaluate(first_search_browsers=None, research_rate_14d_pct=None) -> dict:
    """두 KPI 판정 + 종합 판정.

    - 하나라도 값이 없으면(PENDING) 종합도 PENDING (미측정을 FAIL 로 보지 않는다)
    - 둘 다 PASS → PASS
    - 값이 있는데 하나라도 임계치 미만 → FAIL
    """
    per = {
        "first_search_browsers": {
            "value": first_search_browsers,
            "target": TARGET_FIRST_SEARCH_BROWSERS,
            "operator": ">=",
            "decision": evaluate_kpi("first_search_browsers", first_search_browsers),
        },
        "research_rate_14d_pct": {
            "value": research_rate_14d_pct,
            "target": TARGET_RESEARCH_RATE_14D_PCT,
            "operator": ">=",
            "decision": evaluate_kpi("research_rate_14d_pct", research_rate_14d_pct),
        },
    }
    decisions = [v["decision"] for v in per.values()]
    if "PENDING" in decisions:
        overall = "PENDING"
    elif all(d == "PASS" for d in decisions):
        overall = "PASS"
    else:
        overall = "FAIL"
    return {"kpis": per, "decision": overall}


# --------------------------------------------------------------------------- #
# 템플릿
# --------------------------------------------------------------------------- #
def load_template(path: str | Path | None = None) -> dict:
    p = Path(path) if path else TEMPLATE_PATH
    return json.loads(p.read_text(encoding="utf-8"))


def run_synthetic_sample(template: dict | None = None) -> dict:
    """템플릿의 합성 예시(synthetic_sample.events)를 계산해 expected 와 같은 모양으로 돌려준다."""
    tpl = template or load_template()
    sample = tpl["synthetic_sample"]
    rd = sample["report_date"]
    events = sample["events"]
    browsers = count_first_search_browsers(events, rd)
    rate = compute_research_rate(events, rd)
    out = {
        "first_search_browsers": browsers["first_search_browsers"],
        "new_first_seen_browsers": browsers["new_first_seen_browsers"],
        **rate,
    }
    dec = evaluate(out["first_search_browsers"], out["researched_rate_14d_pct"])
    out["decision"] = dec["decision"]
    return out
