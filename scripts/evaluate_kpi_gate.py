#!/usr/bin/env python3
"""143-A — 14일 KST 코호트 KPI 게이트 판정 리포트 집계기 (결정론적 · 제안 구현).

1차 검증 KPI (내부 기준 · 사이트 미표시)
  ① 첫 검색 브라우저 >= 200개      → metric key ``first_search_browsers``
  ② 14일 KST 재검색률 >= 15.0%     → metric key ``research_rate_14d_pct``

게임별 판정
-----------
  PASS          측정값이 있고 임계치 이상(>=)
  FAIL          측정값이 있고 임계치 미만(<)
  PENDING_DATA  측정값이 없음(null/누락/비수치) — **실측 데이터가 없으면 전부 이 값이다.**
                가짜 실측 수치를 만들지 않는다.

종합 판정
---------
  * 측정된 KPI 중 하나라도 FAIL → **FAIL** (게이트는 통과할 수 없다)
  * FAIL 없이 PENDING_DATA 가 하나라도 있음 → **PENDING_DATA**
  * 두 KPI 모두 PASS → **PASS**
  게이트를 통과(PASS)한 게임만 UGC(한줄 팁) 선택 오픈 후보다 —
  실제 오픈은 ``public.game_tip_features.feature_enabled`` 를 운영자가 켠다(기본 false).

집계 규칙은 116-A·125-A 와 같은 창·제외·경계를 쓴다(`scripts/kpi_report_125a.py` 재사용):
  * 측정 창  [D-13 00:00:00 KST, D+1 00:00:00 KST) = 14개 KST 달력일 (반열린 구간)
  * 브라우저 대리 키 = ``session_id``
  * 14일 KST 재검색률 = 관찰 완료 브라우저(first_seen <= D-14)의 창 안 0건 이벤트 중
    [zero_date+1일 00:00 KST, zero_date+15일 00:00 KST) 에 같은 query_norm 재검색이
    있는 비율(%). 분모 0 → null → PENDING_DATA

입력 (``--input``, 선택)
------------------------
  A. 요약 JSON::

        {"report_date": "2026-12-26",
         "games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}

  B. 이벤트 JSON (``kpi_report_125a`` 규칙으로 게임별 집계)::

        {"report_date": "2026-12-26",
         "events": [{"game": "tft", "id": 1, "created_at": "2026-12-15T10:00:00+09:00",
                     "session_id": "…uuid…", "query_norm": "증강3택", "results": 0,
                     "is_test": false}]}

  입력이 없으면(기본 실행) ``data/apps.json``·``data/registry.json`` 의 게임 14종 전부를
  ``PENDING_DATA`` 로 낸다(실측 수치 날조 금지).

사용
----
    python3 scripts/evaluate_kpi_gate.py                      # 기본: 전 게임 PENDING_DATA (마크다운)
    python3 scripts/evaluate_kpi_gate.py --format json
    python3 scripts/evaluate_kpi_gate.py --input kpi-summary.json
    python3 scripts/evaluate_kpi_gate.py --input events.json --report-date 2026-12-26
    python3 scripts/evaluate_kpi_gate.py --games tft,lol,silver-palace --format json
    python3 scripts/evaluate_kpi_gate.py --out reports/143a-kpi-gate.md
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import kpi_report_125a as kpi125  # noqa: E402

ROOT = _SCRIPT_DIR.parent
KST = timezone(timedelta(hours=9))

SCHEMA = "nexa-kpi-gate-report"
SCHEMA_VERSION = "1.0.0"
TASK = "143-A"

TARGET_FIRST_SEARCH_BROWSERS = 200
TARGET_RESEARCH_RATE_14D_PCT = 15.0

# 결정론적 순서의 KPI 정의
KPI_DEFS = {
    "first_search_browsers": {
        "label": "첫 검색 브라우저",
        "target": TARGET_FIRST_SEARCH_BROWSERS,
        "operator": ">=",
        "unit": "browsers",
    },
    "research_rate_14d_pct": {
        "label": "14일 KST 재검색률",
        "target": TARGET_RESEARCH_RATE_14D_PCT,
        "operator": ">=",
        "unit": "percent",
    },
}

PASS = "PASS"
FAIL = "FAIL"
PENDING_DATA = "PENDING_DATA"
DECISIONS = (PASS, FAIL, PENDING_DATA)

# 서버의 검색 이벤트에는 game 컬럼이 없다 — 게임별 측정은 수집 시 game 을 붙인
# 집계 입력(또는 향후 search_events.game_slug)을 전제로 한다. 미측정은 PENDING_DATA.
SUMMARY_VALUE_KEYS = {
    "first_search_browsers": ("first_search_browsers",),
    "research_rate_14d_pct": ("research_rate_14d_pct", "researched_rate_14d_pct"),
}

# data/apps.json 의 공통 도구(게임 아님) — 게임 목록에서 제외
NON_GAME_APP_SLUGS = frozenset({"codes", "calendar", "my", "feed"})

# 요약 입력에 허용하는 상한 (단위: %)
_RATE_HARD_LIMIT = Decimal("100")


# --------------------------------------------------------------------------- #
# 게임 목록 · 날짜
# --------------------------------------------------------------------------- #
def discover_games(root: Path | str | None = None) -> list[str]:
    """알려진 NEXA 게임 slug 목록(정렬·중복 제거).

    data/apps.json 의 독립 허브(게임 허브) + data/registry.json 의 등록 게임.
    공통 도구(codes·calendar·my·feed)는 제외한다.
    """
    base = Path(root) if root else ROOT
    slugs: set[str] = set()
    apps_path = base / "data" / "apps.json"
    if apps_path.exists():
        try:
            apps = json.loads(apps_path.read_text(encoding="utf-8")).get("apps", {})
            if isinstance(apps, dict):
                slugs.update(
                    str(slug)
                    for slug in apps
                    if isinstance(slug, str) and slug not in NON_GAME_APP_SLUGS
                )
        except (ValueError, TypeError):
            pass
    registry_path = base / "data" / "registry.json"
    if registry_path.exists():
        try:
            reg = json.loads(registry_path.read_text(encoding="utf-8"))
            for game in reg.get("games", []) if isinstance(reg, dict) else []:
                if isinstance(game, dict) and isinstance(game.get("slug"), str):
                    slugs.add(game["slug"])
        except (ValueError, TypeError):
            pass
    return sorted(slugs)


def _parse_report_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"invalid report_date: {value!r}") from exc


def _window_dict(rd: date | None) -> dict:
    out = {
        "timezone": "Asia/Seoul",
        "rule": "[D-13 00:00:00 KST, D+1 00:00:00 KST)",
        "half_open": True,
        "days": 14,
        "report_date": rd.isoformat() if rd else None,
        "start_kst": None,
        "end_kst": None,
        "observation_cutoff": None,
    }
    if rd is not None:
        start, end = kpi125.kst_window(rd)
        out["start_kst"] = start.isoformat()
        out["end_kst"] = end.isoformat()
        out["observation_cutoff"] = kpi125.observation_cutoff(rd).isoformat()
    return out


# --------------------------------------------------------------------------- #
# 단일 KPI · 게임 판정
# --------------------------------------------------------------------------- #
def _to_decimal(value) -> Decimal | None:
    """측정값을 Decimal 로. None·bool·비수치·NaN/Inf 는 ``None``(미측정 취급)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
        except InvalidOperation:
            return None
        if not d.is_finite():
            return None
        return d
    return None


def decide_metric(metric: str, value) -> str:
    """단일 KPI 판정 — 값 없음/비수치 → PENDING_DATA, 임계치 이상(>=) → PASS, 미만 → FAIL."""
    if metric not in KPI_DEFS:
        raise KeyError(f"unknown KPI metric: {metric!r}")
    d = _to_decimal(value)
    if d is None:
        return PENDING_DATA
    target = Decimal(str(KPI_DEFS[metric]["target"]))
    return PASS if d >= target else FAIL


def _clean_value(value):
    """리포트에 싣는 값 — 유효한 JSON 수치만, 아니면 None(가짜 수치 금지)."""
    if _to_decimal(value) is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return value


def _rate_is_sane(value: Decimal | None) -> bool:
    return value is None or Decimal(0) <= value <= _RATE_HARD_LIMIT


def evaluate_game(slug: str, measurement: dict | None = None) -> dict:
    """게임 1종의 KPI 2개 + 종합 판정."""
    m = measurement if isinstance(measurement, dict) else {}
    kpi_results = {}
    for metric, keys in SUMMARY_VALUE_KEYS.items():
        raw = None
        present = False
        for key in keys:
            if key in m and m[key] is not None:
                raw = m[key]
                present = True
                break
            if key in m and m[key] is None:
                present = True
        d = _to_decimal(raw)
        if metric == "research_rate_14d_pct" and d is not None and not _rate_is_sane(d):
            # 0~100 밖의 비율은 측정 오류로 본다 — 수치를 싣지 않고 PENDING_DATA.
            d = None
        decision = decide_metric(metric, d)
        if d is None:
            reason = "missing" if not present or raw is None else "invalid"
        else:
            reason = "measured"
        kpi_results[metric] = {
            "label": KPI_DEFS[metric]["label"],
            "value": _clean_value(d),
            "target": KPI_DEFS[metric]["target"],
            "operator": KPI_DEFS[metric]["operator"],
            "unit": KPI_DEFS[metric]["unit"],
            "decision": decision,
            "reason": reason,
        }

    decisions = [k["decision"] for k in kpi_results.values()]
    if FAIL in decisions:
        overall = FAIL
    elif PENDING_DATA in decisions:
        overall = PENDING_DATA
    else:
        overall = PASS

    return {
        "slug": slug,
        "kpis": kpi_results,
        "decision": overall,
        "ugc_open_eligible": overall == PASS,
        # 참고용 민감도 — FAIL/PENDING_DATA 사유 한 줄
        "blocking_reasons": [
            f"{metric}:{kpi_results[metric]['decision']}"
            for metric in KPI_DEFS
            if kpi_results[metric]["decision"] != PASS
        ],
    }


# --------------------------------------------------------------------------- #
# 입력 해석
# --------------------------------------------------------------------------- #
def measurements_from_summary(data: dict) -> dict[str, dict]:
    """요약 JSON ``{"games": {"<slug>": {...}}}`` → ``{slug: measurement}``."""
    raw_games = data.get("games")
    if raw_games is None:
        return {}
    if not isinstance(raw_games, dict):
        raise ValueError("'games' must be an object keyed by game slug")
    out: dict[str, dict] = {}
    for slug, m in raw_games.items():
        if m is None:
            out[str(slug)] = {}
        elif isinstance(m, dict):
            out[str(slug)] = dict(m)
        else:
            raise ValueError(f"measurement for {slug!r} must be an object or null")
    return out


def measurements_from_events(events: list, report_date: date) -> dict[str, dict]:
    """이벤트 목록 → 게임별 ``first_search_browsers``·``research_rate_14d_pct``.

    116-A·125-A 와 같은 ``kpi_report_125a`` 순수 함수를 그대로 쓴다.
    각 이벤트는 ``game`` slug 가 필수다(없으면 조용히 버리지 않고 오류).
    """
    if not isinstance(events, list):
        raise ValueError("'events' must be a list")
    grouped: dict[str, list[dict]] = {}
    for idx, ev in enumerate(events):
        if not isinstance(ev, dict):
            raise ValueError(f"event #{idx} must be an object")
        game = ev.get("game")
        if not isinstance(game, str) or not game.strip():
            raise ValueError(f"event #{idx} requires a non-empty 'game' slug")
        grouped.setdefault(game.strip(), []).append(ev)

    out: dict[str, dict] = {}
    for slug in sorted(grouped):
        evs = grouped[slug]
        browsers = kpi125.count_first_search_browsers(evs, report_date)
        rate = kpi125.compute_research_rate(evs, report_date)
        out[slug] = {
            "first_search_browsers": browsers["first_search_browsers"],
            "new_first_seen_browsers": browsers["new_first_seen_browsers"],
            "research_rate_14d_pct": rate["researched_rate_14d_pct"],
            "zero_result_events": rate["zero_result_events"],
            "researched_events": rate["researched_events"],
            "event_count": len(evs),
            "computed_from": "events",
        }
    return out


def load_measurements(input_path: str | Path | None, report_date=None) -> tuple[dict[str, dict], date | None, str, str]:
    """입력 파일 → ``(measurements, report_date, input_kind, source)``.

    입력이 없으면 ``({}, None, "none", "none")`` — 호출부가 전 게임 PENDING_DATA 로 낸다.
    """
    if not input_path:
        return {}, _parse_report_date(report_date), "none", "none"

    path = Path(input_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("input JSON must be an object")

    rd = _parse_report_date(report_date if report_date is not None else data.get("report_date"))
    if isinstance(data.get("events"), list):
        if rd is None:
            raise ValueError("events input requires 'report_date' (in JSON or --report-date)")
        return measurements_from_events(data["events"], rd), rd, "events", str(path)
    if "games" in data or not data:
        return measurements_from_summary(data), rd, "summary", str(path)
    return {}, rd, "none", str(path)


# --------------------------------------------------------------------------- #
# 리포트 조립
# --------------------------------------------------------------------------- #
def build_report(
    measurements: dict[str, dict] | None = None,
    report_date: date | str | None = None,
    games: list[str] | None = None,
    source: str = "none",
    input_kind: str = "none",
    known_games: list[str] | None = None,
) -> dict:
    """게임별 KPI 게이트 판정 리포트(JSON 직렬화 가능한 dict)."""
    rd = _parse_report_date(report_date)
    measured = dict(measurements or {})

    if games is not None:
        slugs = sorted({str(g) for g in games})
    else:
        base = list(known_games) if known_games is not None else discover_games()
        # 입력에만 있는 게임도 누락하지 않는다.
        slugs = sorted(set(base) | set(measured))

    game_reports = {slug: evaluate_game(slug, measured.get(slug)) for slug in slugs}

    summary = {PASS: 0, FAIL: 0, PENDING_DATA: 0}
    for g in game_reports.values():
        summary[g["decision"]] += 1
    ugc_eligible = [slug for slug, g in game_reports.items() if g["ugc_open_eligible"]]
    live = any(
        k["value"] is not None
        for g in game_reports.values()
        for k in g["kpis"].values()
    )

    notes = []
    if not live:
        notes.append(
            "실측 데이터 없음 — 수집 전이므로 모든 게임·KPI 가 PENDING_DATA 이고 수치 칸은 비어 있다(가짜 수치 없음)."
        )
    else:
        notes.append(
            "PASS 게임만 UGC 선택 오픈 후보다. 실제 오픈은 public.game_tip_features.feature_enabled 를 운영자가 켠다(기본 false)."
        )
    notes.append("1차 검증 KPI 는 내부 기준이며 사이트 화면에 표시하지 않는다(site_visible=false).")

    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "site_visible": False,
        "live_data_available": live,
        "input": {"kind": input_kind, "source": source, "report_date": rd.isoformat() if rd else None},
        "thresholds": {
            "first_search_browsers": {
                "target": TARGET_FIRST_SEARCH_BROWSERS,
                "operator": ">=",
                "unit": "browsers",
            },
            "research_rate_14d_pct": {
                "target": TARGET_RESEARCH_RATE_14D_PCT,
                "operator": ">=",
                "unit": "percent",
            },
        },
        "window": _window_dict(rd),
        "games": game_reports,
        "summary": {
            "total": len(game_reports),
            PASS: summary[PASS],
            FAIL: summary[FAIL],
            PENDING_DATA: summary[PENDING_DATA],
            "ugc_open_eligible": ugc_eligible,
        },
        "notes": notes,
    }


# --------------------------------------------------------------------------- #
# 렌더링
# --------------------------------------------------------------------------- #
def _fmt_value(value, unit: str) -> str:
    if value is None:
        return "—"
    if unit == "percent":
        return f"{float(value):.1f}%"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def render_markdown(report: dict) -> str:
    """사람이 읽는 마크다운 판정 리포트."""
    window = report["window"]
    lines = [
        "# NEXA 1차 검증 KPI 게이트 판정 리포트 (143-A)",
        "",
        f"- 기준일(D, KST): {window['report_date'] or '—'} · 측정 창: {window['rule']}"
        + (f" → [{window['start_kst']}, {window['end_kst']})" if window["start_kst"] else ""),
        f"- 실측 데이터: {'있음' if report['live_data_available'] else '없음 (전부 PENDING_DATA)'}"
        f" · 입력: {report['input']['kind']} ({report['input']['source']})",
        "- 임계치: 첫 검색 브라우저 >= 200 · 14일 KST 재검색률 >= 15.0%",
        "",
        "| 게임 | 첫 검색 브라우저 (>=200) | 판정 | 14일 KST 재검색률 (>=15.0%) | 판정 | 종합 | UGC 오픈 후보 |",
        "|---|---:|---|---:|---|---|---|",
    ]
    for slug, g in report["games"].items():
        b = g["kpis"]["first_search_browsers"]
        r = g["kpis"]["research_rate_14d_pct"]
        lines.append(
            "| {slug} | {bv} | {bd} | {rv} | {rd} | **{overall}** | {ugc} |".format(
                slug=slug,
                bv=_fmt_value(b["value"], b["unit"]),
                bd=b["decision"],
                rv=_fmt_value(r["value"], r["unit"]),
                rd=r["decision"],
                overall=g["decision"],
                ugc="예" if g["ugc_open_eligible"] else "아니오",
            )
        )
    s = report["summary"]
    lines += [
        "",
        f"**합계**: 총 {s['total']}게임 · PASS {s[PASS]} · FAIL {s[FAIL]} · PENDING_DATA {s[PENDING_DATA]}",
        f"**UGC 선택 오픈 후보(PASS)**: {', '.join(s['ugc_open_eligible']) if s['ugc_open_eligible'] else '없음'}",
        "",
        "> " + " / ".join(report["notes"]),
        "",
    ]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="NEXA 1차 검증 KPI 게이트 판정 리포트 집계기 (143-A) — 실측 없으면 PENDING_DATA"
    )
    parser.add_argument("--input", help="측정 요약 JSON 또는 이벤트 JSON 경로 (없으면 전 게임 PENDING_DATA)")
    parser.add_argument("--report-date", help="기준일 D (YYYY-MM-DD, KST). 이벤트 입력이면 필수")
    parser.add_argument("--games", help="쉼표로 구분한 게임 slug 목록 (기본: 알려진 게임 14종)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown", help="출력 형식")
    parser.add_argument("--out", help="출력 파일 경로 (선택). 없으면 표준 출력")
    args = parser.parse_args(argv)

    try:
        measurements, rd, input_kind, source = load_measurements(args.input, args.report_date)
        games = [g.strip() for g in args.games.split(",") if g.strip()] if args.games else None
        report = build_report(
            measurements=measurements,
            report_date=rd,
            games=games,
            source=source,
            input_kind=input_kind,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else render_markdown(report)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
