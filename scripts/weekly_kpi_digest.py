#!/usr/bin/env python3
"""161-A — 실서비스 1차 KPI(첫 검색 브라우저 200 · 14일 KST 재검색률 15%) 주간 리포트 생성기.

운영 분석 SQL(`analytics_day1.sql`) 과 같은 원천 이벤트(`search_events` · `page_views`)를
CSV 또는 JSON 으로 내려받아, 기준 시각(`--as-of`, KST)의 **주간 KPI 리포트(마크다운)** 를 만든다.

리포트 4부
----------
1. **게임별 첫 검색 브라우저 수 (KPI ①, >= 200)**
   · 측정 창 `[D-13 00:00:00 KST, D+1 00:00:00 KST)` = 14 KST 달력일(반열린 구간)
   · 창 안 비테스트(`is_test=false`) · PII 마스킹 아님(`query_norm` 있음) 검색을 1건 이상 남긴
     고유 브라우저 대리 키(`session_id`) 수
   · 199 → `NOT_MET` · 200 → `MET` · 창 안에 잴 이벤트가 없으면 `PENDING_DATA`
2. **14일 KST 재검색률 (KPI ②, >= 15.0%)** — `scripts/kpi_report_125a.py` 순수 함수를 그대로 재사용
   · 당일(0일) 재검색 **제외** · 재검색 인정 `[0건일+1일 00:00 KST, 0건일+15일 00:00 KST)`
     — **+1일 00:00:00 포함 · +14일 23:59:59 포함 · +15일 00:00:00 제외**
   · 관찰 완료 브라우저 = `first_seen <= D-14` · 관찰 미완료 브라우저의 0건 이벤트는 분모에서
     **분리**(`excluded_incomplete_events` · `incomplete_browsers` 로 따로 표시)
   · `is_test=true` 제외 · `results<0`(unknown) 제외 · 같은 `query_norm` 재검색(`results>=0`,
     자기 자신 제외) 1건 이상이면 재검색
   · 분모 0(관찰 완료 0건 이벤트 없음) → 수치 없음 → `PENDING_DATA` (수치를 지어내지 않는다)
   · 14.9% → `NOT_MET` · 15.0% → `MET`
3. **유입경로 비중** — `page_views` 창 안 · `is_test=false` · 판정 순서는 `analytics_day1.sql` ② 절과 동일:
   `utm` → `direct` → `internal` → `google` → `naver` → `dcinside` → `arca_live` → `other`.
   비중(%) = 채널 PV ÷ 전체 PV × 100 (round 2 · 분모 0 → null)
4. **2단계(UGC/LFG) 오픈 가능 여부 판정**
   · 두 KPI 모두 `MET` → `READY` (후보 — 실제 오픈은 운영 플래그 수동 전환, 기본 닫힘)
   · 하나라도 `NOT_MET` → `HOLD`
   · `NOT_MET` 없이 하나라도 `PENDING_DATA`(모수 부족) → `PENDING_DATA`
   · 경계값은 반드시 보수적 — `199/200` 또는 `14.9%/15.0%` 는 `NOT_MET` · 종합 `HOLD`.

입력 (`--input`, `--format auto|json|csv`)
------------------------------------------
* JSON — `{"search_events": [...], "page_views": [...]}` (별칭: `events`, `views`) 또는
  두 종류가 섞인 행 배열(각 행에 `event_type`/`type`/`kind` = `search` | `page_view`).
* CSV — `event_type`/`type`/`kind` 열로 두 종류를 구분하거나, 열 구성으로 자동 판별
  (`query_norm`·`results` → 검색 이벤트 / `referrer_host`·`utm_source`·`path` → 페이지뷰).
* `--page-views PATH` 로 페이지뷰를 따로 줄 수도 있다(선택).
* 검색 이벤트 필드: `id` · `created_at`(KST ISO / `YYYY-MM-DD HH:MM:SS`, naive 는 KST) ·
  `session_id` · `query_norm` · `results` · `is_test` · `game`(게임 slug — 없으면 `unattributed`)
* 페이지뷰 필드: `created_at` · `browser_id` · `referrer_host`(또는 `referrer` URL) ·
  `utm_source` · `utm_medium` · `is_test`
* 게임 귀속은 입력의 `game`/`game_slug`/`hub` 필드로만 한다(추측 귀속 없음).
  게임 필드가 없는 검색 이벤트는 `unattributed`(게임 미지정)로 묶어 표시한다.

사용 예
-------
    python3 scripts/weekly_kpi_digest.py --input events.json --as-of 2026-12-27T16:00:00+09:00
    python3 scripts/weekly_kpi_digest.py --input events.csv --out reports/161a-weekly-kpi.md
    python3 scripts/weekly_kpi_digest.py --input events.json --format json --out reports/digest.json

종료 코드: 0 성공 · 2 입력·인자 오류.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import pathlib
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import kpi_report_125a as kpi125  # noqa: E402

__all__ = [
    "TASK",
    "MET",
    "NOT_MET",
    "PENDING_DATA",
    "READY",
    "HOLD",
    "CHANNELS",
    "classify_channel",
    "verdict_for_browsers",
    "verdict_for_rate",
    "overall_stage2_verdict",
    "build_digest",
    "render_markdown",
    "load_inputs",
    "main",
]

KST = dt.timezone(dt.timedelta(hours=9))
SCHEMA = "nexa-weekly-kpi-digest"
SCHEMA_VERSION = "1.0.0"
TASK = "161-A"

TARGET_FIRST_SEARCH_BROWSERS = kpi125.TARGET_FIRST_SEARCH_BROWSERS  # 200
TARGET_RESEARCH_RATE_14D_PCT = kpi125.TARGET_RESEARCH_RATE_14D_PCT  # 15.0

# 판정 어휘
MET = "MET"
NOT_MET = "NOT_MET"
PENDING_DATA = "PENDING_DATA"
READY = "READY"
HOLD = "HOLD"

# 유입경로 — 6채널(고정 순서) + internal · other
CHANNELS: tuple[str, ...] = ("google", "naver", "dcinside", "arca_live", "direct", "utm")
EXTRA_CHANNELS: tuple[str, ...] = ("internal", "other")
ALL_CHANNELS: tuple[str, ...] = CHANNELS + EXTRA_CHANNELS

OWN_HOSTS: tuple[str, ...] = ("goldmir-95.github.io",)
DIRECT_TOKENS = frozenset({"-", "(none)", "none", "null", "direct", "unknown"})
UNATTRIBUTED = "unattributed"
GAME_LABELS = {UNATTRIBUTED: "(게임 미지정)"}


# --------------------------------------------------------------------------- #
# 도우미
# --------------------------------------------------------------------------- #
def _norm_key(key: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(key).strip().lower().lstrip("\ufeff"))


def _row_norm(row: dict) -> dict:
    return {_norm_key(k): v for k, v in row.items() if k is not None}


def _field(row: dict, names: Iterable[str]) -> Any:
    for name in names:
        if name in row:
            value = row[name]
            if value is None:
                continue
            if isinstance(value, str) and value.strip() == "":
                continue
            return value
    return None


def parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("true", "1", "t", "yes", "y", "예")


def parse_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return int(round(value))
    text = str(value).strip().replace(",", "")
    if not text:
        return None
    try:
        num = float(text)
    except ValueError:
        return None
    if num != num or num in (float("inf"), float("-inf")):
        return None
    return int(round(num))


def parse_as_of(value: Any) -> dt.datetime:
    """기준 시각 → KST aware datetime. date 는 그날 00:00 KST. 비면 지금 KST."""
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return dt.datetime.now(KST).replace(microsecond=0)
    if isinstance(value, dt.datetime):
        d = value if value.tzinfo else value.replace(tzinfo=KST)
        return d.astimezone(KST).replace(microsecond=0)
    if isinstance(value, dt.date):
        return dt.datetime(value.year, value.month, value.day, tzinfo=KST)
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(raw)
    except ValueError:
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", raw)
        if not m:
            raise ValueError(f"--as-of 형식 오류: {value!r} (예: '2026-12-27T16:00:00+09:00')")
        parsed = dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed.astimezone(KST).replace(microsecond=0)


def _round_half_up(value: Decimal, places: int = 2) -> float:
    q = Decimal(1).scaleb(-places)
    return float(value.quantize(q, rounding=ROUND_HALF_UP))


def _iso(d: dt.datetime) -> str:
    return d.astimezone(KST).replace(microsecond=0).isoformat()


# --------------------------------------------------------------------------- #
# 이벤트 정규화
# --------------------------------------------------------------------------- #
_SEARCH_KEYS = ("query_norm", "query", "query_safe", "results", "result_count")
_PAGEVIEW_KEYS = ("referrer_host", "referrer", "ref_host", "referer", "utm_source", "utm_medium")


def normalize_search_event(raw: dict, idx: int, seen_ids: set[str]) -> dict | None:
    """입력 행 1개 → `kpi_report_125a` 가 그대로 먹을 수 있는 이벤트 dict. 실패 시 None."""
    row = _row_norm(raw)
    created = _field(row, ("created_at", "created_at_kst", "timestamp", "ts", "at", "time"))
    if created is None:
        return None
    try:
        created_kst = kpi125.as_kst_datetime(created)
    except (ValueError, TypeError):
        return None
    session = _field(row, ("session_id", "session", "browser_id", "browser", "browser_key"))
    if session is None:
        return None
    query = _field(row, ("query_norm", "query_safe", "query", "term"))
    results_raw = _field(row, ("results", "result_count", "result", "hits"))
    results = parse_int(results_raw) if results_raw is not None else None
    eid_raw = _field(row, ("id", "event_id"))
    eid = str(eid_raw).strip() if eid_raw is not None else f"row-{idx}"
    if not eid or eid in seen_ids:
        eid = f"{eid or 'row'}#{idx}"
    seen_ids.add(eid)
    game_raw = _field(row, ("game", "game_slug", "hub", "game_hub"))
    game = str(game_raw).strip().lower() if game_raw is not None else UNATTRIBUTED
    if not game:
        game = UNATTRIBUTED
    return {
        "id": eid,
        "created_at": created_kst.isoformat(),
        "session_id": str(session),
        "query_norm": None if query is None else str(query),
        "results": results,
        "is_test": parse_bool(_field(row, ("is_test", "test"))),
        "game": game,
    }


def normalize_referrer_host(value: Any) -> str | None:
    """referrer 호스트 정규화 — 스킴·경로·포트·www. 제거, 소문자(analytics_day1.sql 과 같은 규칙)."""
    if value is None:
        return None
    host = str(value).strip().lower()
    if not host:
        return None
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", host)
    host = host.split("/", 1)[0].split(":", 1)[0]
    host = re.sub(r"^www\.", "", host)
    return host or None


def normalize_page_view(raw: dict) -> dict | None:
    row = _row_norm(raw)
    created = _field(row, ("created_at", "created_at_kst", "timestamp", "ts", "at", "time"))
    if created is None:
        return None
    try:
        created_kst = kpi125.as_kst_datetime(created)
    except (ValueError, TypeError):
        return None
    browser = _field(row, ("browser_id", "session_id", "browser", "session", "visitor_id"))
    host_raw = _field(row, ("referrer_host", "referrer", "ref_host", "referer"))
    utm_source = _field(row, ("utm_source",))
    utm_medium = _field(row, ("utm_medium",))
    return {
        "created_at": created_kst.isoformat(),
        "browser_id": None if browser is None else str(browser),
        "referrer_host": normalize_referrer_host(host_raw),
        "utm_source": None if utm_source is None else str(utm_source).strip().lower(),
        "utm_medium": None if utm_medium is None else str(utm_medium).strip().lower(),
        "is_test": parse_bool(_field(row, ("is_test", "test"))),
    }


# --------------------------------------------------------------------------- #
# 유입경로 판정 (analytics_day1.sql ② 절과 같은 결정적 순서)
# --------------------------------------------------------------------------- #
def classify_channel(page_view: dict) -> str:
    """utm → direct → internal → google → naver → dcinside → arca_live → other."""
    utm_source = page_view.get("utm_source")
    utm_medium = page_view.get("utm_medium")
    if (utm_source not in (None, "", "null", "none")) or (utm_medium not in (None, "", "null", "none")):
        return "utm"
    host = normalize_referrer_host(page_view.get("referrer_host"))
    if host is None or host in DIRECT_TOKENS:
        return "direct"
    if host == "internal":
        return "internal"
    for own in OWN_HOSTS:
        if host == own or host.endswith("." + own):
            return "internal"
    if host == "google" or host.startswith("google.") or ".google." in host:
        return "google"
    if host == "naver" or host.startswith("naver.") or ".naver." in host:
        return "naver"
    if host == "dcinside" or host.startswith("dcinside.") or ".dcinside." in host:
        return "dcinside"
    if host == "arca.live" or host.endswith("arca.live"):
        return "arca_live"
    return "other"


def aggregate_channels(page_views: list[dict], report_date: dt.date) -> dict:
    start, end = kpi125.kst_window(report_date)
    in_window = [
        pv for pv in page_views
        if (not pv.get("is_test")) and start <= kpi125.as_kst_datetime(pv["created_at"]) < end
    ]
    total_pv = len(in_window)
    agg: dict[str, dict] = {c: {"page_views": 0, "browsers": set()} for c in ALL_CHANNELS}
    for pv in in_window:
        channel = classify_channel(pv)
        bucket = agg.setdefault(channel, {"page_views": 0, "browsers": set()})
        bucket["page_views"] += 1
        if pv.get("browser_id"):
            bucket["browsers"].add(pv["browser_id"])
    rows = []
    for channel in ALL_CHANNELS:
        bucket = agg[channel]
        share = None
        if total_pv > 0:
            share = _round_half_up(Decimal(bucket["page_views"] * 100) / Decimal(total_pv), 2)
        rows.append({
            "channel": channel,
            "page_views": bucket["page_views"],
            "unique_browsers": len(bucket["browsers"]),
            "share_pct": share,
        })
    for channel, bucket in agg.items():
        if channel in ALL_CHANNELS:
            continue
        share = _round_half_up(Decimal(bucket["page_views"] * 100) / Decimal(total_pv), 2) if total_pv else None
        rows.append({
            "channel": channel,
            "page_views": bucket["page_views"],
            "unique_browsers": len(bucket["browsers"]),
            "share_pct": share,
        })
    return {"total_pv": total_pv, "rows": rows}


# --------------------------------------------------------------------------- #
# KPI 판정 — 경계는 반드시 보수적
# --------------------------------------------------------------------------- #
def verdict_for_browsers(count: int | None, measured: bool = True) -> str:
    """KPI ① 판정 — 199 FAIL · 200 PASS(>=). 잴 이벤트가 없으면 PENDING_DATA."""
    if not measured or count is None:
        return PENDING_DATA
    return MET if int(count) >= TARGET_FIRST_SEARCH_BROWSERS else NOT_MET


def verdict_for_rate(rate: float | None, denom: int | None) -> str:
    """KPI ② 판정 — 14.9 FAIL · 15.0 PASS(>=). 분모 0·수치 없음 → PENDING_DATA."""
    if denom is None or int(denom) <= 0 or rate is None:
        return PENDING_DATA
    return MET if float(rate) >= TARGET_RESEARCH_RATE_14D_PCT else NOT_MET


def overall_stage2_verdict(first_verdict: str, rate_verdict: str) -> str:
    """2단계(UGC/LFG) 종합 — NOT_MET 있으면 HOLD · 없고 PENDING_DATA 있으면 PENDING_DATA · 둘 다 MET → READY."""
    if NOT_MET in (first_verdict, rate_verdict):
        return HOLD
    if PENDING_DATA in (first_verdict, rate_verdict):
        return PENDING_DATA
    return READY


# --------------------------------------------------------------------------- #
# 게임별 KPI 계산
# --------------------------------------------------------------------------- #
def _game_report(slug: str, events: list[dict], report_date: dt.date) -> dict:
    start, end = kpi125.kst_window(report_date)
    valid_in_window = [
        ev for ev in events
        if (not ev.get("is_test")) and ev.get("query_norm") is not None
        and start <= kpi125.as_kst_datetime(ev["created_at"]) < end
    ]
    measured_first = len(valid_in_window) > 0
    browsers = kpi125.count_first_search_browsers(events, report_date)
    rate = kpi125.compute_research_rate(events, report_date)

    first_value = browsers["first_search_browsers"] if measured_first else None
    first_verdict = verdict_for_browsers(first_value, measured=measured_first)
    rate_value = rate["researched_rate_14d_pct"]
    rate_verdict = verdict_for_rate(rate_value, rate["zero_result_events"])
    overall = overall_stage2_verdict(first_verdict, rate_verdict)

    blocking: list[str] = []
    if first_verdict == NOT_MET:
        blocking.append(f"first_search_browsers {first_value} < {TARGET_FIRST_SEARCH_BROWSERS}")
    elif first_verdict == PENDING_DATA:
        blocking.append("first_search_browsers PENDING_DATA (창 안 비테스트 검색 이벤트 없음)")
    if rate_verdict == NOT_MET:
        blocking.append(f"research_rate_14d_pct {rate_value}% < {TARGET_RESEARCH_RATE_14D_PCT}%")
    elif rate_verdict == PENDING_DATA:
        blocking.append("research_rate_14d_pct PENDING_DATA (관찰 완료 0건 이벤트 0 — 분모 없음)")

    return {
        "slug": slug,
        "label": GAME_LABELS.get(slug, slug),
        "events_total": len(events),
        "events_in_window_valid": len(valid_in_window),
        "first_search_browsers": {
            "value": first_value,
            "target": TARGET_FIRST_SEARCH_BROWSERS,
            "operator": ">=",
            "verdict": first_verdict,
            "new_first_seen_browsers": browsers["new_first_seen_browsers"] if measured_first else None,
        },
        "research_rate_14d_pct": {
            "value": rate_value,
            "target": TARGET_RESEARCH_RATE_14D_PCT,
            "operator": ">=",
            "verdict": rate_verdict,
            "zero_result_events": rate["zero_result_events"],
            "researched_events": rate["researched_events"],
            "excluded_incomplete_events": rate["excluded_incomplete_events"],
            "incomplete_browsers": rate["incomplete_browsers"],
            "complete_browsers": rate["complete_browsers"],
            "browsers_total": rate["browsers_total"],
            "unknown_results_events": rate["unknown_results_events"],
            "test_events_excluded": rate["test_events_excluded"],
            "pii_masked_events": rate["pii_masked_events"],
        },
        "stage2": {"verdict": overall, "ugc_lfg_ready": overall == READY, "blocking_reasons": blocking},
    }


# --------------------------------------------------------------------------- #
# 입력 로더
# --------------------------------------------------------------------------- #
_SEARCH_TYPE_VALUES = frozenset({"search", "search_event", "search_events", "searches", "search_events_row"})
_PAGE_TYPE_VALUES = frozenset({"page_view", "pageview", "page_views", "view", "views", "pv"})
_TYPE_FIELDS = ("event_type", "type", "kind", "table_name", "table", "source", "section")


def _row_kind(row: dict) -> str | None:
    """행 종류 판별 — 'search' | 'page_view' | None."""
    row = _row_norm(row)
    for key in _TYPE_FIELDS:
        value = row.get(key)
        if value is None or str(value).strip() == "":
            continue
        token = str(value).strip().lower()
        if token in _SEARCH_TYPE_VALUES or "search" in token:
            return "search"
        if token in _PAGE_TYPE_VALUES or "page" in token or "view" in token:
            return "page_view"
    has_search = any(row.get(k) not in (None, "") for k in _SEARCH_KEYS)
    has_view = any(row.get(k) not in (None, "") for k in _PAGEVIEW_KEYS)
    if has_search and not has_view:
        return "search"
    if has_view and not has_search:
        return "page_view"
    if has_search and has_view:
        # 둘 다 있으면 query_norm 이 있으면 검색, referrer/utm 이 있으면 페이지뷰
        if row.get("query_norm") not in (None, "") or row.get("results") not in (None, ""):
            return "search"
        return "page_view"
    if row.get("browser_id") not in (None, "") or row.get("path") not in (None, ""):
        return "page_view"
    return None


def _split_rows(items: list[Any]) -> tuple[list[dict], list[dict], dict]:
    search_rows: list[dict] = []
    view_rows: list[dict] = []
    skipped = 0
    for item in items:
        if not isinstance(item, dict):
            skipped += 1
            continue
        kind = _row_kind(item)
        if kind == "search":
            search_rows.append(item)
        elif kind == "page_view":
            view_rows.append(item)
        else:
            skipped += 1
    return search_rows, view_rows, {"unclassified": skipped}


def load_file_rows(path: pathlib.Path | str, fmt: str = "auto") -> tuple[list[dict], list[dict], str, dict]:
    """파일 1개 → (검색 이벤트 행, 페이지뷰 행, 감지 형식, 메타)."""
    p = pathlib.Path(path)
    if not p.is_file():
        raise ValueError(f"입력 파일이 없습니다: {p}")
    if fmt == "auto":
        fmt = "csv" if p.suffix.lower() == ".csv" else "json"
    if fmt == "csv":
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames:
                raise ValueError("CSV 헤더가 비어 있습니다")
            items = [dict(r) for r in reader]
        search_rows, view_rows, meta = _split_rows(items)
        return search_rows, view_rows, "csv", meta
    if fmt == "json":
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON 파싱 오류: {exc}") from exc
        if isinstance(data, list):
            search_rows, view_rows, meta = _split_rows(data)
            return search_rows, view_rows, "json-list", meta
        if isinstance(data, dict):
            search_list = None
            for key in ("search_events", "searches", "events"):
                if isinstance(data.get(key), list):
                    search_list = data[key]
                    break
            view_list = None
            for key in ("page_views", "pageviews", "views", "referrers"):
                if isinstance(data.get(key), list):
                    view_list = data[key]
                    break
            if search_list is not None or view_list is not None:
                return list(search_list or []), list(view_list or []), "json-object", {"unclassified": 0}
            # 한 종류만 담긴 JSON 도 허용
            search_rows, view_rows, meta = _split_rows([data])
            if not search_rows and not view_rows:
                for key in ("rows", "items", "data"):
                    if isinstance(data.get(key), list):
                        search_rows, view_rows, meta = _split_rows(data[key])
                        return search_rows, view_rows, "json-object", meta
            return search_rows, view_rows, "json-object", meta
        raise ValueError("JSON 입력은 배열 또는 객체여야 합니다")
    raise ValueError(f"알 수 없는 입력 형식: {fmt!r}")


def load_inputs(
    input_path: pathlib.Path | str,
    page_views_path: pathlib.Path | str | None = None,
    fmt: str = "auto",
) -> dict:
    """검색 이벤트·페이지뷰 입력 → 정규화 목록 + 메타."""
    search_raw, view_raw, detected, meta = load_file_rows(input_path, fmt)
    view_file = None
    if page_views_path:
        v_search, v_views, v_fmt, _ = load_file_rows(page_views_path, "auto")
        view_file = str(page_views_path)
        if v_views:
            view_raw = list(view_raw) + v_views
        if v_search and not search_raw:
            search_raw = v_search

    seen_ids: set[str] = set()
    search_events: list[dict] = []
    invalid_search = 0
    for idx, raw in enumerate(search_raw):
        ev = normalize_search_event(raw, idx, seen_ids)
        if ev is None:
            invalid_search += 1
        else:
            search_events.append(ev)

    page_views: list[dict] = []
    invalid_views = 0
    for raw in view_raw:
        pv = normalize_page_view(raw)
        if pv is None:
            invalid_views += 1
        else:
            page_views.append(pv)

    return {
        "search_events": search_events,
        "page_views": page_views,
        "meta": {
            "input": str(input_path),
            "format": detected,
            "search_rows": len(search_raw),
            "page_view_rows": len(view_raw),
            "invalid_search_rows": invalid_search,
            "invalid_page_view_rows": invalid_views,
            "unclassified_rows": meta.get("unclassified", 0),
            "page_views_file": view_file,
        },
    }


# --------------------------------------------------------------------------- #
# 다이제스트 조립
# --------------------------------------------------------------------------- #
def build_digest(
    search_rows: list[dict],
    page_view_rows: list[dict] | None = None,
    *,
    as_of: Any = None,
    games: Iterable[str] | None = None,
    meta: dict | None = None,
) -> dict:
    """정규화 전/후 검색 이벤트 행 + 페이지뷰 행 → 주간 KPI 다이제스트 dict."""
    seen_ids: set[str] = set()
    events: list[dict] = []
    invalid_search = 0
    for idx, raw in enumerate(search_rows or []):
        ev = normalize_search_event(raw, idx, seen_ids)
        if ev is None:
            invalid_search += 1
        else:
            events.append(ev)

    views: list[dict] = []
    invalid_views = 0
    for raw in page_view_rows or []:
        pv = normalize_page_view(raw)
        if pv is None:
            invalid_views += 1
        else:
            views.append(pv)

    as_of_dt = parse_as_of(as_of)
    report_date = as_of_dt.date()
    window_start, window_end = kpi125.kst_window(report_date)
    iso = report_date.isocalendar()

    grouped: dict[str, list[dict]] = {}
    for ev in events:
        grouped.setdefault(ev["game"], []).append(ev)

    game_slugs = set(grouped.keys())
    for g in games or []:
        if g and str(g).strip():
            game_slugs.add(str(g).strip().lower())
    ordered_slugs = sorted(game_slugs)

    game_reports: dict[str, dict] = {}
    for slug in ordered_slugs:
        game_reports[slug] = _game_report(slug, grouped.get(slug, []), report_date)

    channels = aggregate_channels(views, report_date)

    counts: dict[str, int] = {MET: 0, NOT_MET: 0, PENDING_DATA: 0}
    ready: list[str] = []
    for slug, rep in game_reports.items():
        counts[rep["stage2"]["verdict"]] = counts.get(rep["stage2"]["verdict"], 0) + 1
        if rep["stage2"]["ugc_lfg_ready"]:
            ready.append(slug)

    test_excluded = sum(1 for ev in events if ev.get("is_test"))
    notes: list[str] = []
    if not events:
        notes.append("검색 이벤트 없음 — 모든 게임/KPI 가 PENDING_DATA 이고 수치 칸은 비어 있다(가짜 수치 없음).")
    if UNATTRIBUTED in game_reports:
        notes.append("게임 필드(game/game_slug) 없는 검색 이벤트는 unattributed(게임 미지정)로 묶었다 — 게임별 귀속은 입력 필드로만 한다.")
    notes.append("1차 검증 KPI 는 내부 기준이며 사이트 화면에 표시하지 않는다(site_visible=false).")
    notes.append("READY 는 두 KPI 모두 MET 인 오픈 후보일 뿐 — 실제 UGC/LFG 오픈은 운영 플래그를 사람이 수동 전환한다(기본 닫힘).")

    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "site_visible": False,
        "as_of": _iso(as_of_dt),
        "report_date": report_date.isoformat(),
        "week": f"{iso.year}-W{iso.week:02d}",
        "inputs": {
            "search_rows": len(search_rows or []),
            "page_view_rows": len(page_view_rows or []),
            "valid_search_events": len(events),
            "valid_page_views": len(views),
            "invalid_search_rows": invalid_search,
            "invalid_page_view_rows": invalid_views,
            "test_search_events_excluded": test_excluded,
            **(meta or {}),
        },
        "window": {
            "timezone": "Asia/Seoul",
            "rule": "[D-13 00:00:00 KST, D+1 00:00:00 KST)",
            "half_open": True,
            "days": kpi125.WINDOW_DAYS,
            "start_kst": _iso(window_start),
            "end_kst": _iso(window_end),
            "observation_cutoff": kpi125.observation_cutoff(report_date).isoformat(),
            "research_boundary": "재검색 인정 [0건일+1일 00:00 KST, 0건일+15일 00:00 KST) — 당일(0일) 제외 · +14일 23:59:59 포함 · +15일 00:00 제외",
        },
        "thresholds": {
            "first_search_browsers": {"target": TARGET_FIRST_SEARCH_BROWSERS, "operator": ">=", "unit": "browsers"},
            "research_rate_14d_pct": {"target": TARGET_RESEARCH_RATE_14D_PCT, "operator": ">=", "unit": "percent"},
            "verdicts": {"kpi": [MET, NOT_MET, PENDING_DATA], "stage2": [READY, HOLD, PENDING_DATA]},
        },
        "games": game_reports,
        "stage2": {
            "counts": counts,
            "ready": ready,
            "verdicts": {slug: rep["stage2"]["verdict"] for slug, rep in game_reports.items()},
            "rule": "하나라도 NOT_MET → HOLD · NOT_MET 없이 PENDING_DATA 있음 → PENDING_DATA · 두 KPI 모두 MET → READY",
        },
        "channels": channels,
        "notes": notes,
    }


# --------------------------------------------------------------------------- #
# 마크다운 렌더링
# --------------------------------------------------------------------------- #
def _fmt_num(value: Any, unit: str = "") -> str:
    if value is None:
        return "—"
    if unit == "percent":
        return f"{float(value):.2f}%"
    return str(value)


def _fmt_share(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value):.2f}%"


def render_markdown(d: dict) -> str:
    w = d["window"]
    lines: list[str] = []
    lines.append(f"# NEXA 주간 KPI 리포트 — {d['week']} (기준일 {d['report_date']}, KST)")
    lines.append("")
    lines.append(f"- 기준 시각(as-of): `{d['as_of']}`")
    lines.append(f"- 측정 창: `{w['rule']}` → `[{w['start_kst']}, {w['end_kst']})` ({w['days']} KST 일)")
    lines.append(f"- 관찰 완료 경계: `first_seen <= {w['observation_cutoff']}` (D-14)")
    lines.append(f"- 재검색 경계: {w['research_boundary']}")
    lines.append(
        f"- 임계치: KPI ① 첫 검색 브라우저 >= {TARGET_FIRST_SEARCH_BROWSERS} · "
        f"KPI ② 14일 KST 재검색률 >= {TARGET_RESEARCH_RATE_14D_PCT}%"
    )
    inp = d["inputs"]
    lines.append(
        f"- 입력: 검색 이벤트 {inp.get('valid_search_events', 0)}건 · 페이지뷰 {inp.get('valid_page_views', 0)}건 · "
        f"is_test 검색 이벤트 제외 {inp.get('test_search_events_excluded', 0)}건"
    )
    lines.append("- 판정 표기: `MET` / `NOT_MET` / `PENDING_DATA`(모수 부족) · 2단계(UGC/LFG): `READY` / `HOLD` / `PENDING_DATA`")
    lines.append("")

    # 1. 게임별 첫 검색 브라우저 수
    lines.append(f"## 1. 게임별 첫 검색 브라우저 수 (KPI ①, >= {TARGET_FIRST_SEARCH_BROWSERS})")
    lines.append("")
    if not d["games"]:
        lines.append("_게임 이벤트 없음 — 전부 PENDING_DATA_")
    else:
        lines.append("| 게임 | 첫 검색 브라우저 | 신규(first_seen 창 내) | 판정 |")
        lines.append("|---|---:|---:|---|")
        for slug, rep in d["games"].items():
            f = rep["first_search_browsers"]
            lines.append(
                f"| {rep['label']} | {_fmt_num(f['value'])} | {_fmt_num(f['new_first_seen_browsers'])} | "
                f"**{f['verdict']}** |"
            )
    lines.append("")

    # 2. 14일 KST 재검색률
    lines.append(f"## 2. 14일 KST 재검색률 (KPI ②, >= {TARGET_RESEARCH_RATE_14D_PCT}%)")
    lines.append("")
    lines.append(
        "- 경계: 0건 검색일 당일(0일) 재검색 제외 · `[0건일+1일 00:00 KST, 0건일+15일 00:00 KST)` 만 인정 "
        "(+1일 00:00:00 포함 · +14일 23:59:59 포함 · +15일 00:00:00 제외) · `is_test=true` 제외 · "
        "`results<0`(unknown) 제외 · 관찰 미완료(`first_seen > D-14`) 브라우저 0건 이벤트는 분모에서 분리"
    )
    lines.append("")
    if not d["games"]:
        lines.append("_게임 이벤트 없음 — 전부 PENDING_DATA_")
    else:
        lines.append("| 게임 | 분모(관찰 완료 0건 이벤트) | 분자(재검색) | 14일 KST 재검색률 | 판정 |")
        lines.append("|---|---:|---:|---:|---|")
        for slug, rep in d["games"].items():
            r = rep["research_rate_14d_pct"]
            lines.append(
                f"| {rep['label']} | {r['zero_result_events']} | {r['researched_events']} | "
                f"{_fmt_num(r['value'], 'percent')} | **{r['verdict']}** |"
            )
        lines.append("")
        lines.append("### 2.1 모수 분리 · 제외 건수")
        lines.append("")
        lines.append(
            "| 게임 | 관찰 미완료 0건 이벤트 | 미완료 브라우저 | 관찰 완료 브라우저 | "
            "unknown(results<0) | is_test 제외 | PII 마스킹 제외 |"
        )
        lines.append("|---|---:|---:|---:|---:|---:|---:|")
        for slug, rep in d["games"].items():
            r = rep["research_rate_14d_pct"]
            lines.append(
                f"| {rep['label']} | {r['excluded_incomplete_events']} | {r['incomplete_browsers']} | "
                f"{r['complete_browsers']} | {r['unknown_results_events']} | {r['test_events_excluded']} | "
                f"{r['pii_masked_events']} |"
            )
    lines.append("")

    # 3. 유입경로 비중
    ch = d["channels"]
    lines.append("## 3. 유입경로 비중 (page_views · 창 내 · is_test=false)")
    lines.append("")
    lines.append(f"- 전체 PV: **{ch['total_pv']}**")
    lines.append("")
    if ch["total_pv"] == 0:
        lines.append("_페이지뷰 이벤트 없음 — 비중을 계산할 수 없다(0으로 지어내지 않음)._")
    else:
        lines.append("| 채널 | PV | 고유 브라우저 | 비중 |")
        lines.append("|---|---:|---:|---:|")
        for row in ch["rows"]:
            lines.append(
                f"| {row['channel']} | {row['page_views']} | {row['unique_browsers']} | {_fmt_share(row['share_pct'])} |"
            )
    lines.append("")

    # 4. 2단계 오픈 가능 여부
    s2 = d["stage2"]
    lines.append("## 4. 2단계(UGC/LFG) 오픈 가능 여부 판정")
    lines.append("")
    lines.append(f"- 규칙: {s2['rule']}")
    lines.append(
        f"- 합계: 총 {len(d['games'])}게임 · READY {s2['counts'].get(READY, 0)} · HOLD {s2['counts'].get(HOLD, 0)} · "
        f"PENDING_DATA {s2['counts'].get(PENDING_DATA, 0)}"
    )
    lines.append(f"- 오픈 후보(READY): {', '.join(s2['ready']) if s2['ready'] else '없음'}")
    lines.append("")
    if d["games"]:
        lines.append("| 게임 | 2단계 판정 | 사유 |")
        lines.append("|---|---|---|")
        for slug, rep in d["games"].items():
            reasons = "; ".join(rep["stage2"]["blocking_reasons"]) or "KPI ①② 모두 MET"
            lines.append(f"| {rep['label']} | **{rep['stage2']['verdict']}** | {reasons} |")
        lines.append("")
    lines.append("> " + " / ".join(d["notes"]))
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="161-A — 실서비스 1차 KPI(200 브라우저 / 14일 KST 15%) 주간 리포트 생성기"
    )
    parser.add_argument("--input", required=True, help="검색 이벤트(+페이지뷰) CSV/JSON 파일")
    parser.add_argument("--page-views", default=None, help="페이지뷰 CSV/JSON 파일 (입력에 함께 없을 때, 선택)")
    parser.add_argument("--input-format", default="auto", choices=("auto", "json", "csv"), help="입력 형식 (기본 auto)")
    parser.add_argument("--as-of", default=None, help="기준 시각 (ISO 8601 / 'YYYY-MM-DD HH:MM', KST · 기본 지금)")
    parser.add_argument("--games", default=None, help="쉼표로 구분한 게임 slug 목록 (선택 — 입력에 없는 게임도 PENDING_DATA 로 포함)")
    parser.add_argument("--format", default="markdown", choices=("markdown", "json"), help="출력 형식 (기본 markdown)")
    parser.add_argument("--out", default=None, help="출력 파일 경로 (없으면 표준출력)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        loaded = load_inputs(args.input, args.page_views, args.input_format)
        games = [g.strip() for g in args.games.split(",") if g.strip()] if args.games else None
        digest = build_digest(
            loaded["search_events"],
            loaded["page_views"],
            as_of=args.as_of,
            games=games,
            meta=loaded["meta"],
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        text = json.dumps(digest, ensure_ascii=False, indent=2) + "\n"
    else:
        text = render_markdown(digest)

    if args.out:
        out_path = pathlib.Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
