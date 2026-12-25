#!/usr/bin/env python3
"""missions CMS 5분(300초) TTL 캐시 · Stale 폴백 — 구조화 운영 로그(JSONL) 감사 (127-A).

    python3 scripts/cms_cache_log_audit.py                        # 자체 점검(시뮬레이션 타임라인 → 로그 → 감사)
    python3 scripts/cms_cache_log_audit.py --input logs.jsonl      # 운영 로그 파일 감사(요약)
    python3 scripts/cms_cache_log_audit.py --input logs.jsonl --json
    python3 scripts/cms_cache_log_audit.py --input logs.jsonl --strict   # 경고도 실패로
    python3 scripts/cms_cache_log_audit.py --selftest

무엇을 하나
  · `scripts/cms_cache_sim.py` 의 `SheetCmsCache.get()` 결과(CmsResult)를 **고정 스키마 JSONL
    운영 로그 1줄**로 바꾼다(`record_from_result`). 필드는 정확히 7개(+선택 rows_served):
        ts               ISO-8601 UTC 시각 (예: 2026-12-26T04:00:00Z)
        tab              시트 탭 이름 (예: ananta_missions) — 소문자·숫자·밑줄
        event            cache_hit_fresh | upstream_refresh_ok | stale_cache_fallback |
                         cold_start_upstream_failure
        cache_age_s      지금 제공한 캐시의 나이(초). 콜드 스타트 실패면 null
        upstream_status  업스트림 HTTP 유사 상태(200 성공 · 502 잘못된 응답 · 503/5xx · 504 타임아웃).
                         캐시 히트(업스트림 미호출)면 null
        fallback_used    Stale 폴백으로 제공했으면 true (stale_cache_fallback 만 true)
        error_code       null | upstream_timeout | upstream_5xx | upstream_invalid_payload | upstream_error
      **PII 없음** — 자유 텍스트·원문 검색어·오류 메시지(msg) 필드는 없다. 허용 필드 밖의 키와
      문자열 값에 든 이메일·전화·URL 등 PII 는 `validate_log_record()` 가 거부한다.
  · `validate_log_record()` — 필수 필드·타입·허용 키·이벤트별 정합성(예: stale 인데 cache_age_s 가
    300초 미만이면 오류, cache_hit_fresh 인데 upstream_status 가 non-null 이면 오류)·PII 를 검사한다.
  · `audit_log_lines()` — JSONL 을 읽어 이벤트 집계 · 폴백 비율 · 최대 캐시 나이 · 연속 실패 수를
    산출하고 `evaluate_alerts()` 로 경보를 판정한다.
  · 경보 임계치(`THRESHOLDS`)
        cold_start_served_empty        critical  콜드 스타트 실패 1건 이상 (빈 화면 제공)
        upstream_failure_burst         critical  연속 실패(폴백·콜드) 3회 이상 (5분 TTL → 약 15분 장애)
        stale_fallback_ratio_critical  critical  stale_cache_fallback 비율 >= 0.20
        stale_fallback_ratio_warn      warning   stale_cache_fallback 비율 >= 0.05
        stale_cache_age_over_3x_ttl    warning   stale 제공 cache_age_s > 900 (3 × TTL)
        cache_hit_ratio_low            warning   캐시 히트 비율 < 0.50 (표본 >= 10회)
        pii_in_log                     critical  로그 값에 PII 패턴 발견
        invalid_log_records            warning   스키마 위반·JSON 해석 실패 레코드 존재
  · `simulate_ops_log(scenario)` — 결정적 타임라인으로 `SheetCmsCache` 를 돌려 두 시나리오의
    운영 로그를 만든다: "mixed"(네 이벤트 전부 + 경보) · "healthy"(신선 히트만).
  · 종료 코드: 기본은 스키마 위반이나 critical 경보가 있으면 1, `--strict` 는 warning 도 1.

이 파일은 읽기만 하고 데이터를 고치지 않는다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cms_cache_sim as cms  # noqa: E402
import search_pii_guard as guard  # noqa: E402

TTL_SECONDS = cms.TTL_SECONDS  # 300초 = 5분
LOG_SCHEMA_VERSION = "127a-ops-log-v1"

EVENT_CACHE_HIT_FRESH = "cache_hit_fresh"
EVENT_UPSTREAM_REFRESH_OK = "upstream_refresh_ok"
EVENT_STALE_CACHE_FALLBACK = "stale_cache_fallback"
EVENT_COLD_START_UPSTREAM_FAILURE = "cold_start_upstream_failure"
EVENTS: tuple[str, ...] = (
    EVENT_CACHE_HIT_FRESH,
    EVENT_UPSTREAM_REFRESH_OK,
    EVENT_STALE_CACHE_FALLBACK,
    EVENT_COLD_START_UPSTREAM_FAILURE,
)
EVENT_FOR_SOURCE = {
    cms.SOURCE_CACHE: EVENT_CACHE_HIT_FRESH,
    cms.SOURCE_FRESH: EVENT_UPSTREAM_REFRESH_OK,
    cms.SOURCE_STALE: EVENT_STALE_CACHE_FALLBACK,
    cms.SOURCE_EMPTY: EVENT_COLD_START_UPSTREAM_FAILURE,
}
FAILURE_EVENTS = (EVENT_STALE_CACHE_FALLBACK, EVENT_COLD_START_UPSTREAM_FAILURE)

REQUIRED_FIELDS: tuple[str, ...] = (
    "ts", "tab", "event", "cache_age_s", "upstream_status", "fallback_used", "error_code",
)
OPTIONAL_FIELDS: tuple[str, ...] = ("rows_served",)
ALLOWED_FIELDS: tuple[str, ...] = REQUIRED_FIELDS + OPTIONAL_FIELDS

ERROR_CODES: tuple[str, ...] = (
    "upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error",
)
FORBIDDEN_KEY_HINTS: tuple[str, ...] = (
    "email", "phone", "query", "session", "user", "ip", "cookie", "token", "message", "msg",
)
TAB_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")

THRESHOLDS: dict[str, float] = {
    "stale_ratio_warn": 0.05,
    "stale_ratio_critical": 0.20,
    "consecutive_failures_critical": 3,
    "stale_age_warn_s": 900,          # 3 × TTL(300초)
    "cache_hit_ratio_min": 0.50,
    "cache_hit_ratio_min_samples": 10,
}


# --------------------------------------------------------------------------- 시각 · 오류 분류
def normalize_ts(value) -> str:
    """epoch 초 · datetime · ISO-8601 문자열 → `YYYY-MM-DDTHH:MM:SSZ` (UTC)."""
    if isinstance(value, bool):
        raise TypeError("ts 에 boolean 은 쓸 수 없습니다")
    if isinstance(value, (int, float)):
        moment = dt.datetime.fromtimestamp(float(value), tz=dt.timezone.utc)
    elif isinstance(value, dt.datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=dt.timezone.utc)
        moment = moment.astimezone(dt.timezone.utc)
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        moment = dt.datetime.fromisoformat(text)
        if moment.tzinfo is None:
            raise ValueError("ts 에 타임존 표시가 없습니다")
        moment = moment.astimezone(dt.timezone.utc)
    else:
        raise TypeError("ts 는 epoch 초·datetime·ISO-8601 문자열이어야 합니다")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value):
    try:
        canonical = normalize_ts(value)
    except (TypeError, ValueError):
        return None
    return dt.datetime.strptime(canonical, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def error_code_for(error) -> str | None:
    """CmsResult.error 문자열 → 고정 error_code. PII·원문 없이 범주만 남긴다."""
    if error is None or str(error).strip() == "":
        return None
    text = str(error).lower()
    if "timeout" in text or "timed out" in text:
        return "upstream_timeout"
    if ("not a list" in text or "목록이 아닙니다" in text or "jsondecodeerror" in text
            or "valueerror" in text):
        return "upstream_invalid_payload"
    if re.search(r"\b5\d\d\b", text):
        return "upstream_5xx"
    return "upstream_error"


def upstream_status_for(error) -> int:
    """CmsResult.error → 업스트림 상태(정수). 성공(error None)은 200."""
    if error is None or str(error).strip() == "":
        return 200
    code = error_code_for(error)
    if code == "upstream_timeout":
        return 504
    if code == "upstream_invalid_payload":
        return 502
    m = re.search(r"\b(5\d\d)\b", str(error))
    if m:
        return int(m.group(1))
    return 500


def event_for_result(result) -> str:
    source = getattr(result, "source", None)
    if source in EVENT_FOR_SOURCE:
        return EVENT_FOR_SOURCE[source]
    warning = getattr(result, "warning", None)
    if warning == cms.WARN_STALE_FALLBACK:
        return EVENT_STALE_CACHE_FALLBACK
    if warning == cms.WARN_COLD_START_FAILURE:
        return EVENT_COLD_START_UPSTREAM_FAILURE
    raise ValueError(f"알 수 없는 캐시 결과 source={source!r} warning={warning!r}")


# --------------------------------------------------------------------------- 결과 → 로그 레코드
def record_from_result(result, *, ts, tab: str = "missions", rows_served: int | None = None) -> dict:
    """CmsResult 1회 → 운영 로그 레코드 1개(필수 7필드, rows_served 는 있을 때만)."""
    event = event_for_result(result)
    base = {"ts": normalize_ts(ts), "tab": str(tab), "event": event}
    if event == EVENT_CACHE_HIT_FRESH:
        age = round(float(result.cache_age), 3)
        rec = {**base, "cache_age_s": age, "upstream_status": None,
               "fallback_used": False, "error_code": None}
    elif event == EVENT_UPSTREAM_REFRESH_OK:
        rec = {**base, "cache_age_s": 0.0, "upstream_status": 200,
               "fallback_used": False, "error_code": None}
    elif event == EVENT_STALE_CACHE_FALLBACK:
        rec = {**base, "cache_age_s": round(float(result.cache_age), 3),
               "upstream_status": upstream_status_for(result.error),
               "fallback_used": True,
               "error_code": error_code_for(result.error) or "upstream_error"}
    else:  # cold start failure
        rec = {**base, "cache_age_s": None,
               "upstream_status": upstream_status_for(result.error),
               "fallback_used": False,
               "error_code": error_code_for(result.error) or "upstream_error"}
    if rows_served is not None:
        rec["rows_served"] = int(rows_served)
    return rec


def records_to_jsonl(records: list[dict]) -> str:
    return "\n".join(json.dumps(r, ensure_ascii=False) for r in records)


# --------------------------------------------------------------------------- 로그 레코드 검증
def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _pii_in_value(value: str) -> list[str]:
    return guard.pii_kinds(value)


def validate_log_record(record) -> list[str]:
    """운영 로그 레코드 1개 검증 — 필수 필드·허용 키·타입·이벤트 정합성·PII."""
    if not isinstance(record, dict):
        return ["레코드가 JSON 객체가 아닙니다"]
    problems: list[str] = []
    for key in REQUIRED_FIELDS:
        if key not in record:
            problems.append(f"필수 필드 '{key}' 누락")
    for key in record:
        if key not in ALLOWED_FIELDS:
            hint = ""
            low = str(key).lower()
            if any(h in low for h in FORBIDDEN_KEY_HINTS):
                hint = " (PII·원문 필드는 로그에 남기지 않습니다)"
            problems.append(f"허용되지 않은 필드 {key!r}{hint}")

    # 문자열 값 PII 검사 — 문제 메시지에 값 자체는 적지 않는다
    for key, value in record.items():
        if isinstance(value, str):
            kinds = _pii_in_value(value)
            if kinds:
                problems.append(f"'{key}' 값에 PII 패턴({', '.join(kinds)}) 이 있습니다")

    ts = record.get("ts")
    if "ts" in record:
        if not isinstance(ts, str):
            problems.append("ts 는 ISO-8601 문자열이어야 합니다")
        elif parse_ts(ts) is None:
            problems.append("ts 는 타임존이 있는 ISO-8601 시각이어야 합니다 (예: 2026-12-26T04:00:00Z)")

    tab = record.get("tab")
    if "tab" in record and (not isinstance(tab, str) or not TAB_RE.match(tab)):
        problems.append("tab 은 소문자·숫자·밑줄로 된 탭 이름이어야 합니다 (예: ananta_missions)")

    event = record.get("event")
    if "event" in record and event not in EVENTS:
        problems.append(f"event 는 {list(EVENTS)} 중 하나여야 합니다")  # 값은 남기지 않는다

    age = record.get("cache_age_s")
    if "cache_age_s" in record and age is not None:
        if not _is_number(age) or age < 0:
            problems.append("cache_age_s 는 0 이상 숫자이거나 null 이어야 합니다")

    status = record.get("upstream_status")
    if "upstream_status" in record and status is not None:
        if isinstance(status, bool) or not isinstance(status, int) or not (100 <= status <= 599):
            problems.append("upstream_status 는 100~599 정수이거나 null 이어야 합니다")

    fb = record.get("fallback_used")
    if "fallback_used" in record and not isinstance(fb, bool):
        problems.append("fallback_used 는 boolean 이어야 합니다")

    code = record.get("error_code")
    if "error_code" in record and code is not None and code not in ERROR_CODES:
        problems.append(f"error_code 는 {list(ERROR_CODES)} 또는 null 이어야 합니다")  # 값은 남기지 않는다

    if "rows_served" in record and record["rows_served"] is not None:
        rs = record["rows_served"]
        if isinstance(rs, bool) or not isinstance(rs, int) or rs < 0:
            problems.append("rows_served 는 0 이상 정수여야 합니다")

    # 이벤트별 정합성 — 필수 필드가 모두 있고 event 가 유효할 때만
    if all(k in record for k in REQUIRED_FIELDS) and event in EVENTS:
        age_ok = _is_number(age)
        status_ok = isinstance(status, int) and not isinstance(status, bool)
        if event == EVENT_CACHE_HIT_FRESH:
            if not age_ok:
                problems.append("cache_hit_fresh 는 cache_age_s 숫자가 필요합니다")
            elif age >= TTL_SECONDS:
                problems.append(
                    f"cache_hit_fresh 인데 cache_age_s {age} 가 TTL({TTL_SECONDS}초) 이상입니다")
            if status is not None:
                problems.append("cache_hit_fresh 는 업스트림을 호출하지 않으므로 upstream_status 가 null 이어야 합니다")
            if fb is not False:
                problems.append("cache_hit_fresh 는 fallback_used 가 false 여야 합니다")
            if code is not None:
                problems.append("cache_hit_fresh 는 error_code 가 null 이어야 합니다")
        elif event == EVENT_UPSTREAM_REFRESH_OK:
            if not age_ok or age != 0:
                problems.append("upstream_refresh_ok 는 cache_age_s 가 0 이어야 합니다")
            if status != 200:
                problems.append("upstream_refresh_ok 는 upstream_status 가 200 이어야 합니다")
            if fb is not False:
                problems.append("upstream_refresh_ok 는 fallback_used 가 false 여야 합니다")
            if code is not None:
                problems.append("upstream_refresh_ok 는 error_code 가 null 이어야 합니다")
        elif event == EVENT_STALE_CACHE_FALLBACK:
            if not age_ok:
                problems.append("stale_cache_fallback 은 cache_age_s 숫자가 필요합니다")
            elif age < TTL_SECONDS:
                problems.append(
                    f"stale_cache_fallback 인데 cache_age_s {age} 가 TTL({TTL_SECONDS}초) 미만입니다")
            if not (status_ok and 400 <= status <= 599):
                problems.append("stale_cache_fallback 은 실패를 나타내는 upstream_status(4xx·5xx) 가 필요합니다")
            if fb is not True:
                problems.append("stale_cache_fallback 은 fallback_used 가 true 여야 합니다")
            if code not in ERROR_CODES:
                problems.append(f"stale_cache_fallback 은 error_code({list(ERROR_CODES)}) 가 필요합니다")
        elif event == EVENT_COLD_START_UPSTREAM_FAILURE:
            if age is not None:
                problems.append("cold_start_upstream_failure 는 캐시가 없으므로 cache_age_s 가 null 이어야 합니다")
            if not (status_ok and 400 <= status <= 599):
                problems.append("cold_start_upstream_failure 는 실패를 나타내는 upstream_status(4xx·5xx) 가 필요합니다")
            if fb is not False:
                problems.append("cold_start_upstream_failure 는 stale 폴백이 아니므로 fallback_used 가 false 여야 합니다")
            if code not in ERROR_CODES:
                problems.append("cold_start_upstream_failure 는 error_code 가 필요합니다")
    return problems


# --------------------------------------------------------------------------- 감사 · 경보
def evaluate_alerts(summary: dict) -> list[dict]:
    """집계 요약 → 경보 목록. 임계치는 THRESHOLDS · 이 파일 docstring 표와 같다."""
    alerts: list[dict] = []
    counts = summary["counts"]
    valid = summary["valid_records"]
    fallback = counts[EVENT_STALE_CACHE_FALLBACK]
    cold = counts[EVENT_COLD_START_UPSTREAM_FAILURE]
    hits = counts[EVENT_CACHE_HIT_FRESH]
    refreshes = counts[EVENT_UPSTREAM_REFRESH_OK]

    if summary["pii_findings"] > 0:
        alerts.append({"code": "pii_in_log", "severity": "critical",
                       "message": f"로그에서 PII 패턴 {summary['pii_findings']}건 발견"})
    if summary["invalid_records"] > 0:
        alerts.append({"code": "invalid_log_records", "severity": "warning",
                       "message": f"스키마 위반·해석 실패 레코드 {summary['invalid_records']}건"})
    if cold >= 1:
        alerts.append({"code": "cold_start_served_empty", "severity": "critical",
                       "message": f"콜드 스타트 업스트림 실패 {cold}건 — 빈 목록 제공"})
    if summary["max_consecutive_failures"] >= THRESHOLDS["consecutive_failures_critical"]:
        alerts.append({"code": "upstream_failure_burst", "severity": "critical",
                       "message": f"연속 업스트림 실패 {summary['max_consecutive_failures']}회 "
                                  f"(>= {int(THRESHOLDS['consecutive_failures_critical'])})"})
    stale_ratio = summary["stale_ratio"]
    if valid > 0 and stale_ratio is not None:
        if stale_ratio >= THRESHOLDS["stale_ratio_critical"]:
            alerts.append({"code": "stale_fallback_ratio_critical", "severity": "critical",
                           "message": f"stale 폴백 비율 {stale_ratio:.2%} (>= {THRESHOLDS['stale_ratio_critical']:.0%})"})
        elif stale_ratio >= THRESHOLDS["stale_ratio_warn"]:
            alerts.append({"code": "stale_fallback_ratio_warn", "severity": "warning",
                           "message": f"stale 폴백 비율 {stale_ratio:.2%} (>= {THRESHOLDS['stale_ratio_warn']:.0%})"})
    max_stale_age = summary["max_stale_cache_age_s"]
    if max_stale_age is not None and max_stale_age > THRESHOLDS["stale_age_warn_s"]:
        alerts.append({"code": "stale_cache_age_over_3x_ttl", "severity": "warning",
                       "message": f"stale 제공 cache_age_s 최대 {max_stale_age}초 "
                                  f"(> {int(THRESHOLDS['stale_age_warn_s'])}초 = 3 × TTL)"})
    hit_ratio = summary["cache_hit_ratio"]
    hit_samples = hits + refreshes
    if (hit_ratio is not None and hit_samples >= THRESHOLDS["cache_hit_ratio_min_samples"]
            and hit_ratio < THRESHOLDS["cache_hit_ratio_min"]):
        alerts.append({"code": "cache_hit_ratio_low", "severity": "warning",
                       "message": f"캐시 히트 비율 {hit_ratio:.2%} (< {THRESHOLDS['cache_hit_ratio_min']:.0%}, "
                                  f"표본 {hit_samples}회)"})
    return alerts


def audit_log_lines(lines) -> dict:
    """JSONL 문자열/줄 목록/레코드 목록 → 감사 요약."""
    if isinstance(lines, str):
        line_list = lines.splitlines()
    else:
        line_list = list(lines)

    invalid: list[dict] = []
    valid: list[dict] = []
    for lineno, line in enumerate(line_list, start=1):
        if isinstance(line, dict):
            obj = line
        else:
            text = str(line).strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError as exc:
                invalid.append({"line": lineno, "problems": [f"JSON 해석 실패: {exc.msg}"]})
                continue
        problems = validate_log_record(obj)
        if problems:
            invalid.append({"line": lineno, "problems": problems})
        else:
            valid.append(obj)

    counts = {event: 0 for event in EVENTS}
    for rec in valid:
        counts[rec["event"]] += 1

    consecutive = 0
    max_consecutive = 0
    for rec in valid:
        if rec["event"] in FAILURE_EVENTS:
            consecutive += 1
            max_consecutive = max(max_consecutive, consecutive)
        else:
            consecutive = 0

    ages = [r["cache_age_s"] for r in valid if r.get("cache_age_s") is not None]
    stale_ages = [r["cache_age_s"] for r in valid
                  if r["event"] == EVENT_STALE_CACHE_FALLBACK and r.get("cache_age_s") is not None]
    hits = counts[EVENT_CACHE_HIT_FRESH]
    refreshes = counts[EVENT_UPSTREAM_REFRESH_OK]
    fallback = counts[EVENT_STALE_CACHE_FALLBACK]
    cold = counts[EVENT_COLD_START_UPSTREAM_FAILURE]
    valid_n = len(valid)
    pii_findings = sum(1 for err in invalid for p in err["problems"] if "PII" in p)

    summary = {
        "schema_version": LOG_SCHEMA_VERSION,
        "ttl_seconds": TTL_SECONDS,
        "total_records": valid_n + len(invalid),
        "valid_records": valid_n,
        "invalid_records": len(invalid),
        "counts": counts,
        "tabs": sorted({r["tab"] for r in valid}),
        "cache_hits": hits,
        "upstream_refreshes": refreshes,
        "fallback_count": fallback,
        "cold_start_failure_count": cold,
        "stale_ratio": round(fallback / valid_n, 4) if valid_n else None,
        "cache_hit_ratio": (round(hits / (hits + refreshes), 4) if (hits + refreshes) else None),
        "max_cache_age_s": max(ages) if ages else None,
        "max_stale_cache_age_s": max(stale_ages) if stale_ages else None,
        "max_consecutive_failures": max_consecutive,
        "pii_findings": pii_findings,
        "errors": invalid,
    }
    alerts = evaluate_alerts(summary)
    summary["alerts"] = alerts
    summary["alert_counts"] = {
        "critical": sum(1 for a in alerts if a["severity"] == "critical"),
        "warning": sum(1 for a in alerts if a["severity"] == "warning"),
    }
    summary["blocking"] = bool(len(invalid) > 0 or summary["alert_counts"]["critical"] > 0)
    summary["ok"] = not summary["blocking"] and summary["alert_counts"]["warning"] == 0
    return summary


# --------------------------------------------------------------------------- 시뮬레이션 타임라인
def _default_raw_rows() -> list[dict]:
    return [
        {"status": "published", "slug": "a-mission", "title": "임무 A", "aliases": "에이",
         "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계\n2단계",
         "game_version": "1.0", "verified_at": "2026-12-25", "source_url": "https://example.com/a"},
        {"status": "draft", "slug": "b-mission", "title": "임무 B", "aliases": "",
         "next_action": "이동", "location_or_requirement": "장소", "steps": "1단계",
         "game_version": "1.0", "verified_at": "2026-12-25", "source_url": ""},
    ]


def simulate_ops_log(scenario: str = "mixed", *, raw_rows=None, decode=None, filter_rows=None,
                     tab: str = "ananta_missions", start_epoch: float = 1798257600) -> list[dict]:
    """결정적 타임라인으로 SheetCmsCache 를 돌려 운영 로그 레코드 목록을 만든다.

    "mixed"   — 신선 갱신 · 캐시 히트 · 연속 stale 폴백(타임아웃) · 잘못된 응답 폴백 ·
                5xx 폴백 · 콜드 스타트 실패까지 네 이벤트 전부.
    "healthy" — 신선 갱신 2회 + 캐시 히트 10회 (실패 0).
    """
    base = list(raw_rows) if raw_rows is not None else _default_raw_rows()
    state = {"fail": None, "rows": base}

    def fetch(now):
        if state["fail"] is not None:
            raise state["fail"]
        return state["rows"]

    def build_cache(fetch_fn):
        kwargs = {}
        if decode is not None:
            kwargs["decode"] = decode
        if filter_rows is not None:
            kwargs["filter_rows"] = filter_rows
        return cms.SheetCmsCache(fetch_fn, **kwargs)

    def broken(now):
        raise RuntimeError("503 Service Unavailable")

    cache = build_cache(fetch)
    cold_cache = build_cache(broken)
    log: list[dict] = []

    def run(c, t):
        result = c.get(t)
        log.append(record_from_result(result, ts=start_epoch + t, tab=tab))
        return result

    if scenario == "healthy":
        for t in (0, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500, 550):
            run(cache, t)
        return log
    if scenario != "mixed":
        raise ValueError(f"알 수 없는 시나리오: {scenario!r}")

    for t in (0, 100, 200):              # refresh_ok · hit · hit
        run(cache, t)
    run(cache, 300)                      # refresh_ok (만료 정각 갱신)
    for t in (400, 500):                 # hit · hit
        run(cache, t)
    state["fail"] = TimeoutError("upstream timeout")
    for t in (600, 601, 602):            # stale ×3 연속 (age 300·301·302, 504)
        run(cache, t)
    state["fail"] = None
    run(cache, 603)                      # refresh_ok (복구)
    for t in (700, 800):                 # hit · hit
        run(cache, t)
    state["fail"] = ValueError("업스트림 응답이 목록이 아닙니다: NoneType")
    run(cache, 903)                      # stale (age 300, 502 invalid_payload)
    state["fail"] = None
    run(cache, 904)                      # refresh_ok
    for t in (1000, 1100):               # hit · hit
        run(cache, t)
    state["fail"] = RuntimeError("503 Service Unavailable")
    run(cache, 1204)                     # stale (age 300, 503 5xx)
    state["fail"] = None
    run(cache, 1205)                     # refresh_ok
    run(cache, 1305)                     # hit
    run(cold_cache, 2000)                # cold_start_upstream_failure (503)
    run(cold_cache, 2005)                # cold_start_upstream_failure (503)
    return log


# --------------------------------------------------------------------------- 자체 점검 · CLI
def _selftest() -> int:
    mixed = simulate_ops_log("mixed")
    assert all(validate_log_record(r) == [] for r in mixed), [validate_log_record(r) for r in mixed if validate_log_record(r)]
    jsonl = records_to_jsonl(mixed)
    summary = audit_log_lines(jsonl)
    assert summary["invalid_records"] == 0, summary["errors"]
    assert summary["counts"] == {
        EVENT_CACHE_HIT_FRESH: 9,
        EVENT_UPSTREAM_REFRESH_OK: 5,
        EVENT_STALE_CACHE_FALLBACK: 5,
        EVENT_COLD_START_UPSTREAM_FAILURE: 2,
    }, summary["counts"]
    assert summary["max_consecutive_failures"] == 3, summary["max_consecutive_failures"]
    codes = {a["code"] for a in summary["alerts"]}
    assert {"cold_start_served_empty", "upstream_failure_burst",
            "stale_fallback_ratio_critical"} <= codes, codes
    assert summary["blocking"] is True and summary["ok"] is False

    healthy = simulate_ops_log("healthy")
    healthy_summary = audit_log_lines(records_to_jsonl(healthy))
    assert healthy_summary["ok"] is True and not healthy_summary["alerts"], healthy_summary["alerts"]
    assert healthy_summary["counts"][EVENT_CACHE_HIT_FRESH] == 10
    assert healthy_summary["counts"][EVENT_UPSTREAM_REFRESH_OK] == 2

    print("[cms-cache-log-audit] 자체 점검 OK — mixed 21레코드 · "
          "hit 9 / refresh 5 / stale 5 / cold 2 · 연속 실패 3 · critical 3종 · "
          "healthy 12레코드 경보 0 · PII 스키마 검사 통과")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="5분 캐시/Stale 폴백 운영 로그(JSONL) 감사 (127-A)")
    parser.add_argument("--input", help="JSONL 로그 파일 경로 ('-' 는 표준입력)")
    parser.add_argument("--json", action="store_true", help="감사 요약 JSON 출력")
    parser.add_argument("--strict", action="store_true", help="warning 경보도 실패(종료 1)로 본다")
    parser.add_argument("--selftest", action="store_true", help="시뮬레이션 타임라인 자체 점검")
    args = parser.parse_args(argv)

    if args.selftest or not args.input:
        return _selftest()

    if args.input == "-":
        text = sys.stdin.read()
    else:
        try:
            text = Path(args.input).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"[cms-cache-log-audit] 로그를 읽지 못했습니다: {exc}", file=sys.stderr)
            return 1

    summary = audit_log_lines(text)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        c = summary["counts"]
        print(
            f"[cms-cache-log-audit] 레코드 {summary['total_records']} (유효 {summary['valid_records']}"
            f" · 위반 {summary['invalid_records']}) · hit {c[EVENT_CACHE_HIT_FRESH]}"
            f" · refresh {c[EVENT_UPSTREAM_REFRESH_OK]} · stale {c[EVENT_STALE_CACHE_FALLBACK]}"
            f" · cold {c[EVENT_COLD_START_UPSTREAM_FAILURE]} · stale 비율 {summary['stale_ratio']}"
            f" · 히트 비율 {summary['cache_hit_ratio']} · 연속 실패 최대 {summary['max_consecutive_failures']}"
            f" · 경보 critical {summary['alert_counts']['critical']} / warning {summary['alert_counts']['warning']}"
        )
        for alert in summary["alerts"]:
            print(f"  [{alert['severity']}] {alert['code']}: {alert['message']}")
        for err in summary["errors"][:20]:
            print(f"  line {err['line']}: {err['problems']}", file=sys.stderr)

    fail = summary["blocking"] or (args.strict and summary["alert_counts"]["warning"] > 0)
    return 1 if fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
