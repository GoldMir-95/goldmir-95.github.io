#!/usr/bin/env python3
"""181-A — 2단계(UGC·LFG) Feature Flag 안전 토글 CLI.

1차 KPI 판정 리포트(`evaluate_phase1_kpi.py` / 143-A `evaluate_kpi_gate.py --format json`)를
입력(`--kpi-json`)받아, 2단계 선택 오픈 Feature Flag 인 **허용 목록**
`ugc_enabled_games` · `lfg_enabled_games` 를 안전하게 갱신한다.

1차 KPI (150-A `feature-flags.ts` · 143-A `evaluate_kpi_gate.py` 와 같은 임계치 · 모두 >=)
  · 첫 검색 브라우저  >= 200       (199 FAIL / 200 PASS)
  · 14일 KST 재검색률 >= 15.0%     (14.9 FAIL / 15.0 PASS)
  · 측정값 없음 · 비수치 · 비율 0~100 밖 → PENDING_DATA (차단)

안전 규칙 (fail closed · No bypass)
  1) **1차 KPI 를 통과한 게임만** `ugc_enabled_games` / `lfg_enabled_games` 에 들어간다.
     FAIL · PENDING_DATA · 리포트에 없는 게임 · 알 수 없는 slug 는 어떤 목록에도 못 들어간다.
     `--enable-ugc` / `--enable-lfg` 에 그런 게임을 넣는 "강제 활성화 시도"는 작업 전체를
     **종료 코드 3 으로 차단**하고 파일을 쓰지 않는다.
  2) 리포트의 `decision` 문자열만 믿지 않고 수치를 임계치로 다시 계산해 더 보수적인 쪽을 쓴다
     (150-A 와 같은 경계: 199/14.9 FAIL · 200/15.0 PASS).
  3) **1단계 수익화 플래그는 0% · 비활성 강제 유지** — `phase1_monetization_enabled=false`,
     `phase1_monetization_pct=0`. 설정에 0/false 가 아닌 수익화 값이 있거나
     `--monetization-pct > 0` · `--enable-monetization` 으로 켜려 하면 **종료 코드 4 로 차단**
     (파일을 쓰지 않는다). 정상 설정을 쓸 때도 항상 0/false 로 정규화해 기록한다.
  4) 현재 설정 목록에 1차 KPI PASS 가 아닌 게임이 남아 있으면 다음 목록에서 뺀다
     (`removed_not_pass`). 결과가 비면 킬 스위치(`[]` · 값 "") 상태다.
  5) 기본은 **dry-run** — `--apply` 와 `--config` 를 함께 줘야만 그 설정 파일 **하나만**
     원자적으로(임시 파일 → 교체) 갱신한다. 강제 활성화·수익화 위반 시에는 `--apply` 여도 쓰지 않는다.
  6) 게임 slug 는 `^[a-z0-9]+(?:-[a-z0-9]+)*$` 만 허용한다.

`--config` 설정 파일 형식 (JSON · 이 CLI 가 읽고 쓰는 운영자용 Flag 매니페스트)
  {
    "schema": "nexa-phase2-flags",
    "schema_version": "1.0.0",
    "ugc_enabled_games": ["tft"],
    "lfg_enabled_games": ["tft"],
    "phase1_monetization_enabled": false,
    "phase1_monetization_pct": 0
  }
  · `ugc_enabled_games` / `lfg_enabled_games` 는 배열 또는 쉼표 구분 문자열(`"tft,lol"`)을 읽고
    항상 정렬된 배열로 쓴다. 없는 파일이면 빈 목록([])에서 시작한다.
  · `nextjs-app` 런타임은 환경변수 `ugc_enabled_games`(서버 전용)를 읽는다(150-A
    `feature-flags.ts`). 이 설정 파일은 운영자가 안전하게 값을 검증·보관하는 매니페스트이며,
    실제 배포 환경변수에는 `ugc_enabled_games` 값을 그대로 복사한다(쉼표 구분).

입력 리포트 형태 (181-A `--kpi-json`)
  A. 143-A `evaluate_kpi_gate.py --format json` (지시서 별칭 `evaluate_phase1_kpi.py`):
       {"report_date": "2026-12-27",
        "games": {"tft": {"decision": "PASS",
                          "kpis": {"first_search_browsers": {"value": 210, "decision": "PASS"},
                                   "research_rate_14d_pct": {"value": 15.0, "decision": "PASS"}}}}}
  B. 수치 요약 (같은 임계치로 이 CLI 가 판정):
       {"report_date": "2026-12-27",
        "games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}
  C. `games` 를 목록으로 (`[{"slug": "tft", ...}]`) 또는 게임 slug → 객체 맵만 있는 형태도 지원.
  `--kpi-json -` 이면 표준 입력에서 읽는다:
       python3 scripts/evaluate_kpi_gate.py --format json | python3 scripts/toggle_phase2_flags.py --kpi-json -

사용
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json                    # dry-run(전체 PASS)
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --config flags.json
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --enable-ugc tft --enable-lfg tft
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --flags ugc       # ugc 만 갱신
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --clear           # 킬 스위치
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --apply --config flags.json
    python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --json

종료 코드: 0 정상(dry-run 포함) · 2 입력 오류 · 3 1차 KPI 미통과 게임 강제 활성화 차단 ·
          4 1단계 수익화 플래그(0% 비활성) 위반 차단 · 1 쓰기 실패
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import tempfile

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
KST = dt.timezone(dt.timedelta(hours=9))

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# 143-A/151-A 1차 KPI 판정 로직(임계치 200 · 15.0 · 경계 · 보수적 재계산)을 그대로 재사용한다.
import toggle_ugc_flag as kpi  # noqa: E402

TASK = "181-A"
SCHEMA = "nexa-phase2-flags-toggle"
CONFIG_SCHEMA = "nexa-phase2-flags"
SCHEMA_VERSION = "1.0.0"

UGC_KEY = "ugc_enabled_games"
LFG_KEY = "lfg_enabled_games"
FLAG_KEYS = (UGC_KEY, LFG_KEY)
FLAG_SHORT = {"ugc": UGC_KEY, "lfg": LFG_KEY}

# 1단계 수익화 플래그는 항상 0% · 비활성 (181-A 규칙)
MONETIZATION_CONFIG = {"enabled": False, "rollout_pct": 0}

# --kpi-json 에서 같은 의미로 쓰일 수 있는 키 별칭(정규화용)
METRIC_ALIASES = {
    "first_search_browsers": (
        "first_search_browsers",
        "firstSearchBrowsers",
        "first_search_browser_count",
        "first_search_users",
    ),
    "research_rate_14d_pct": (
        "research_rate_14d_pct",
        "researched_rate_14d_pct",
        "research_rate_14d_percent",
        "research_rate_14d",
        "researched_rate_14d",
        "researchRate14dPct",
        "research_rate_14d_rate_pct",
    ),
}


class InputError(ValueError):
    """입력·설정 오류 (종료 코드 2)."""


def now_kst() -> str:
    return dt.datetime.now(KST).isoformat(timespec="seconds")


# --------------------------------------------------------------------------- #
# KPI 리포트 정규화 · 파싱
# --------------------------------------------------------------------------- #
def _canonical_metric(entry: dict, metric: str):
    """게임 항목에서 metric 값을 (값, 존재 여부) 로 꺼낸다 — 별칭 · kpis 중첩 모두 지원."""
    for alias in METRIC_ALIASES[metric]:
        if alias in entry and entry[alias] is not None:
            val = entry[alias]
            if isinstance(val, dict) and "value" in val:
                return val, True
            return val, True
    kpis = entry.get("kpis")
    if isinstance(kpis, dict):
        for alias in METRIC_ALIASES[metric]:
            if alias in kpis and kpis[alias] is not None:
                return kpis[alias], True
    return None, False


def _normalize_game_entry(entry) -> dict:
    """게임 1종 항목을 toggle_ugc_flag.classify_game 이 읽는 표준 형태로 정규화한다."""
    if entry is None:
        return {}
    if not isinstance(entry, dict):
        raise InputError("KPI 리포트의 게임 항목은 객체여야 합니다")
    out = dict(entry)
    kpis = dict(out.get("kpis")) if isinstance(out.get("kpis"), dict) else {}
    for metric in ("first_search_browsers", "research_rate_14d_pct"):
        val, present = _canonical_metric(out, metric)
        if not present:
            continue
        # flat 자리에 kpis 중첩 항목이 오면 kpis 로 옮긴다
        if isinstance(val, dict):
            kpis.setdefault(metric, val)
            out.pop(metric, None)
        else:
            # 별칭으로 들어온 수치는 표준 키에도 채운다
            if metric not in out or out.get(metric) is None:
                out[metric] = val
    if kpis:
        out["kpis"] = kpis
    return out


def normalize_kpi_data(data) -> dict:
    """지원하는 여러 KPI JSON 형태 → toggle_ugc_flag.parse_report 가 읽는 {"games": ...}."""
    if isinstance(data, list):
        return {"games": data}
    if not isinstance(data, dict):
        raise InputError("KPI JSON 은 객체 또는 게임 목록(array)이어야 합니다")
    if "games" in data or "results" in data:
        raw_games = data.get("games", data.get("results"))
    elif data and all(isinstance(v, dict) for v in data.values()) \
            and not any(k in data for k in ("report_date", "schema", "schema_version", "task")):
        # slug → 게임항목 맵만 있는 출력
        raw_games = data
    else:
        raise InputError("KPI JSON 에 'games' 객체가 없습니다 (evaluate_phase1_kpi.py --json 출력)")

    if isinstance(raw_games, dict):
        games = {str(slug): _normalize_game_entry(entry) for slug, entry in raw_games.items()}
    elif isinstance(raw_games, list):
        games = []
        for idx, entry in enumerate(raw_games):
            if not isinstance(entry, dict) or not entry.get("slug"):
                raise InputError(f"games[{idx}] 는 'slug' 가 있는 객체여야 합니다")
            norm = _normalize_game_entry(entry)
            games.append(norm)
    else:
        raise InputError("'games' 는 slug→객체 맵 또는 목록이어야 합니다")

    out = {k: v for k, v in data.items() if k not in ("games", "results")}
    out["games"] = games
    return out


def load_kpi_json(path: str) -> dict:
    if path == "-":
        raw = sys.stdin.read()
    else:
        p = pathlib.Path(path)
        if not p.is_file():
            raise InputError(f"KPI JSON 파일을 찾지 못했습니다: {path}")
        raw = p.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InputError(f"KPI JSON 파싱 오류: {exc}") from exc
    try:
        report = kpi.parse_report(normalize_kpi_data(data))
    except kpi.ReportError as exc:
        raise InputError(f"KPI 리포트 해석 오류: {exc}") from exc
    return report


# --------------------------------------------------------------------------- #
# 설정 파일 · 1단계 수익화 가드
# --------------------------------------------------------------------------- #
def _digits_zero(value) -> bool:
    """수익화 비율 값이 0 인지 (숫자·숫자 문자열 허용)."""
    d = kpi.to_decimal(value)
    return d is not None and d == 0


def detect_monetization_violations(node, path: tuple[str, ...] = ()) -> list[dict]:
    """1단계 수익화 플래그가 0% · 비활성이 아닌 설정을 찾는다 (재귀).

    경로 어딘가에 'monetiz' 가 들어간 키만 검사한다:
      · bool 값이 True            → enabled 위반
      · 숫자 값이 0 이 아님        → pct 위반
      · 숫자로 읽을 수 없는 pct/enable 성격 값 → invalid 위반
      · false · 0 · null · 빈 객체 → 정상
    """
    out: list[dict] = []
    if not isinstance(node, dict):
        return out
    for key, value in node.items():
        kl = str(key).lower()
        cur_path = path + (str(key),)
        in_monet = ("monetiz" in kl) or any("monetiz" in p.lower() for p in path)
        if isinstance(value, dict):
            out.extend(detect_monetization_violations(value, cur_path))
            continue
        if not in_monet:
            continue
        if isinstance(value, bool):
            if value:
                out.append({"key": ".".join(cur_path), "value": value, "issue": "enabled"})
            continue
        if value is None:
            continue
        if isinstance(value, (int, float, str)):
            if isinstance(value, str) and not value.strip():
                continue
            if _digits_zero(value):
                continue
            d = kpi.to_decimal(value)
            if d is None:
                if any(tok in kl for tok in ("pct", "percent", "ratio", "share", "enable")):
                    out.append({"key": ".".join(cur_path), "value": value, "issue": "invalid"})
            else:
                out.append({"key": ".".join(cur_path), "value": value, "issue": "nonzero"})
    return out


def load_config(path: str | None) -> tuple[dict, bool]:
    """(--config JSON 객체, 파일 존재 여부). 없으면 ({}, False)."""
    if not path:
        return {}, False
    p = pathlib.Path(path)
    if not p.is_file():
        return {}, False
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"설정 파일을 읽지 못했습니다: {path} ({exc})") from exc
    if not isinstance(raw, dict):
        raise InputError(f"설정 파일 최상위는 JSON 객체여야 합니다: {path}")
    return raw, True


def config_lists(raw: dict) -> dict[str, list[str]]:
    """설정에서 현재 ugc/lfg 허용 목록을 읽는다 (배열 또는 쉼표 문자열 · slug 검증)."""
    out: dict[str, list[str]] = {}
    for key in FLAG_KEYS:
        try:
            out[key] = kpi.parse_game_list(raw.get(key))
        except kpi.ReportError as exc:
            raise InputError(f"설정 {key} 값 오류: {exc}") from exc
    return out


def build_next_config(raw: dict, next_lists: dict[str, list[str]]) -> dict:
    """다음 설정 객체 — 수익화 플래그는 항상 0% · 비활성으로 정규화한다."""
    cfg = dict(raw) if isinstance(raw, dict) else {}
    cfg.setdefault("schema", CONFIG_SCHEMA)
    cfg.setdefault("schema_version", SCHEMA_VERSION)
    cfg[UGC_KEY] = list(next_lists.get(UGC_KEY, []))
    cfg[LFG_KEY] = list(next_lists.get(LFG_KEY, []))
    cfg["phase1_monetization_enabled"] = bool(MONETIZATION_CONFIG["enabled"])
    cfg["phase1_monetization_pct"] = MONETIZATION_CONFIG["rollout_pct"]
    nested = cfg.get("phase1_monetization")
    if isinstance(nested, dict):
        nested = dict(nested)
        nested["enabled"] = bool(MONETIZATION_CONFIG["enabled"])
        nested["rollout_pct"] = MONETIZATION_CONFIG["rollout_pct"]
        cfg["phase1_monetization"] = nested
    return cfg


# --------------------------------------------------------------------------- #
# 계획
# --------------------------------------------------------------------------- #
def _flag_plan(report: dict, flag_key: str, current: list[str], enable: list[str] | None,
               disable: list[str], clear: bool, selected: bool) -> tuple[dict, list[dict]]:
    """허용 목록 1개(ugc 또는 lfg)의 다음 목록과 차단 요청."""
    games: dict[str, dict] = report["games"]
    eligible = sorted(slug for slug, g in games.items() if g["eligible"])
    eligible_set = set(eligible)
    blocked: list[dict] = []

    if not selected:
        return (
            {
                "key": flag_key,
                "updated": False,
                "previous": list(current),
                "next": list(current),
                "value": ",".join(sorted(set(current))),
                "changed": False,
                "action": "noop",
                "requested": [],
                "removed_not_pass": [],
            },
            blocked,
        )

    requested_slugs = [] if clear else (list(eligible) if enable is None else list(dict.fromkeys(enable)))
    allowed: list[str] = []
    for slug in requested_slugs:
        if slug not in games:
            blocked.append({"flag": flag_key, "game": slug, "reason": "not_in_report"})
            continue
        classification = games[slug]
        if not classification["eligible"]:
            reason = "kpi_fail" if classification["decision"] == kpi.FAIL else "kpi_pending_data"
            blocked.append({
                "flag": flag_key,
                "game": slug,
                "reason": reason,
                "blocking_reasons": classification["blocking_reasons"],
            })
            continue
        allowed.append(slug)

    previous = sorted(set(current))
    retained = [slug for slug in previous if slug in eligible_set]
    removed_not_pass = [slug for slug in previous if slug not in eligible_set]

    if clear:
        next_games: list[str] = []
    else:
        disable_set = set(disable)
        next_games = sorted((set(allowed) | set(retained)) - disable_set)

    changed = next_games != previous
    if not next_games and previous:
        action = "clear"
    elif changed:
        action = "update"
    else:
        action = "noop"

    return (
        {
            "key": flag_key,
            "updated": True,
            "previous": previous,
            "next": next_games,
            "value": ",".join(next_games),
            "changed": changed,
            "action": action,
            "requested": requested_slugs,
            "removed_not_pass": removed_not_pass,
        },
        blocked,
    )


def build_plan(report: dict, raw_config: dict, *, flags: tuple[str, ...] = FLAG_KEYS,
               enable_ugc: list[str] | None = None, enable_lfg: list[str] | None = None,
               disable_ugc: list[str] | None = None, disable_lfg: list[str] | None = None,
               clear: bool = False, cli_monetization_violations: list[dict] | None = None,
               config_path: str | None = None) -> dict:
    games: dict[str, dict] = report["games"]
    eligible = sorted(slug for slug, g in games.items() if g["eligible"])
    current = config_lists(raw_config)

    per_flag: dict[str, dict] = {}
    blocked: list[dict] = []
    for flag_key, enable, disable in (
        (UGC_KEY, enable_ugc, disable_ugc or []),
        (LFG_KEY, enable_lfg, disable_lfg or []),
    ):
        plan, flag_blocked = _flag_plan(
            report, flag_key, current[flag_key], enable, disable, clear, flag_key in flags
        )
        per_flag[flag_key] = plan
        blocked.extend(flag_blocked)

    violations = detect_monetization_violations(raw_config) + list(cli_monetization_violations or [])
    # 같은 키가 두 번 나오면 중복 제거
    seen = set()
    dedup_violations = []
    for v in violations:
        sig = (v["key"], str(v["value"]), v["issue"])
        if sig not in seen:
            seen.add(sig)
            dedup_violations.append(v)
    violations = dedup_violations

    next_lists = {key: per_flag[key]["next"] for key in FLAG_KEYS}
    next_config = build_next_config(raw_config, next_lists)

    if violations:
        status = "blocked_monetization"
    elif blocked:
        status = "blocked"
    else:
        status = "ok"

    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "generated_at": now_kst(),
        "dry_run": True,
        "applied": False,
        "status": status,
        "flags": list(flags),
        "eligible": eligible,
        "blocked": blocked,
        "phase1_monetization": {
            "enabled": bool(MONETIZATION_CONFIG["enabled"]),
            "rollout_pct": MONETIZATION_CONFIG["rollout_pct"],
            "forced": True,
            "violations": violations,
        },
        "ugc_enabled_games": per_flag[UGC_KEY],
        "lfg_enabled_games": per_flag[LFG_KEY],
        "next_config": next_config,
        "config_path": config_path,
        "written": {},
        "thresholds": {m: {"target": float(t["target"]), "operator": t["operator"], "unit": t["unit"]}
                       for m, t in kpi.THRESHOLDS.items()},
        "report": {
            "report_date": report.get("report_date"),
            "schema": report.get("schema"),
            "task": report.get("task"),
        },
        "games_report": {
            slug: {
                "decision": g["decision"],
                "eligible": g["eligible"],
                "kpis": g["kpis"],
                "blocking_reasons": g["blocking_reasons"],
            }
            for slug, g in games.items()
        },
    }


# --------------------------------------------------------------------------- #
# 쓰기 (--apply + --config 일 때만)
# --------------------------------------------------------------------------- #
def write_atomic(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".phase2-flags-", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------- #
# 텍스트 출력
# --------------------------------------------------------------------------- #
def render_text(plan: dict) -> str:
    mode = "APPLIED" if plan.get("applied") else "DRY-RUN"
    lines = [
        f"[{TASK}] 2단계(UGC·LFG) Feature Flag 토글 계획 ({mode})",
        f"  상태: {plan['status']} · 리포트 기준일 {plan['report'].get('report_date') or '—'}"
        f" · schema {plan['report'].get('schema') or '—'}",
        f"  1차 KPI 통과 게임(활성 가능): {', '.join(plan['eligible']) if plan['eligible'] else '없음'}",
        f"  {UGC_KEY}: [{', '.join(plan['ugc_enabled_games']['previous'])}] →"
        f" [{', '.join(plan['ugc_enabled_games']['next'])}]"
        f" ({plan['ugc_enabled_games']['action']})",
        f"  {LFG_KEY}: [{', '.join(plan['lfg_enabled_games']['previous'])}] →"
        f" [{', '.join(plan['lfg_enabled_games']['next'])}]"
        f" ({plan['lfg_enabled_games']['action']})",
        f"  1단계 수익화 플래그: enabled={str(plan['phase1_monetization']['enabled']).lower()}"
        f" · rollout_pct={plan['phase1_monetization']['rollout_pct']} (0% 비활성 강제 유지)",
    ]
    for key in FLAG_KEYS:
        fp = plan[key]
        if fp.get("removed_not_pass"):
            lines.append(f"  {key}: PASS 아님으로 제거 → {', '.join(fp['removed_not_pass'])}")
    if plan["phase1_monetization"]["violations"]:
        lines.append("  ⛔ 1단계 수익화 플래그 위반(0% 비활성만 허용):")
        for v in plan["phase1_monetization"]["violations"]:
            lines.append(f"    - {v['key']}={v['value']!r} ({v['issue']})")
    if plan["blocked"]:
        lines.append("  ⛔ 차단된 강제 활성화 요청(1차 KPI 미통과 — 활성화 금지):")
        for b in plan["blocked"]:
            extra = f" ({', '.join(b.get('blocking_reasons') or [])})" if b.get("blocking_reasons") else ""
            lines.append(f"    - {b['flag']} · {b['game']}: {b['reason']}{extra}")
    lines.append("")
    lines.append("| 게임 | 판정 | 첫 검색 브라우저 | 재검색률(%) | 2단계 활성 가능 |")
    lines.append("|---|---|---:|---:|---|")
    for slug, g in plan["games_report"].items():
        b = g["kpis"]["first_search_browsers"]
        r = g["kpis"]["research_rate_14d_pct"]
        bv = "—" if b["value"] is None else str(b["value"])
        rv = "—" if r["value"] is None else f"{float(r['value']):.1f}"
        lines.append(f"| {slug} | {g['decision']} | {bv} | {rv} | {'예' if g['eligible'] else '아니오'} |")
    if plan.get("written"):
        lines.append("  기록: " + ", ".join(f"{k}={v}" for k, v in plan["written"].items()))
    elif plan.get("dry_run"):
        lines.append("  (dry-run — 파일을 쓰지 않았습니다. 적용하려면 --apply --config <파일>)")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _parse_flag_selection(text: str | None) -> tuple[str, ...]:
    if text is None:
        return FLAG_KEYS
    selected: list[str] = []
    for part in str(text).split(","):
        tok = part.strip().lower()
        if not tok:
            continue
        if tok in FLAG_SHORT:
            if FLAG_SHORT[tok] not in selected:
                selected.append(FLAG_SHORT[tok])
        elif tok in FLAG_KEYS:
            if tok not in selected:
                selected.append(tok)
        else:
            raise InputError(f"--flags 값 오류: {part!r} (ugc · lfg 중 하나 또는 쉼표 목록)")
    if not selected:
        raise InputError("--flags 가 비었습니다 (ugc · lfg)")
    return tuple(selected)


def _list_or_input_error(value: str | None, opt: str) -> list[str] | None:
    if value is None:
        return None
    try:
        return kpi.parse_game_list(value)
    except kpi.ReportError as exc:
        raise InputError(f"{opt} 값 오류: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="181-A 2단계(UGC·LFG) Feature Flag 안전 토글 — 1차 KPI 통과 게임만 허용 (기본 dry-run)"
    )
    parser.add_argument("--kpi-json", required=True,
                        help="evaluate_phase1_kpi.py / evaluate_kpi_gate.py --format json 출력 경로 ('-' = stdin)")
    parser.add_argument("--config", default=None,
                        help="갱신할 Flag 설정 JSON 파일 (현재 목록을 읽고 --apply 시 이 파일만 원자적으로 갱신)")
    parser.add_argument("--flags", default=None,
                        help="갱신할 허용 목록 선택: ugc · lfg (쉼표 목록). 기본 둘 다")
    parser.add_argument("--enable-ugc", default=None, help="ugc_enabled_games 에 넣을 게임(쉼표). 생략 시 KPI PASS 전체")
    parser.add_argument("--enable-lfg", default=None, help="lfg_enabled_games 에 넣을 게임(쉼표). 생략 시 KPI PASS 전체")
    parser.add_argument("--disable-ugc", default=None, help="ugc_enabled_games 에서 뺄 게임(쉼표)")
    parser.add_argument("--disable-lfg", default=None, help="lfg_enabled_games 에서 뺄 게임(쉼표)")
    parser.add_argument("--clear", action="store_true", help="킬 스위치 — 선택한 허용 목록을 빈 값([])으로")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="계획만 출력하고 파일을 쓰지 않는다 (기본)")
    mode.add_argument("--apply", action="store_true", help="--config 파일을 실제로 갱신(차단 시 쓰지 않음)")
    parser.add_argument("--monetization-pct", default=None,
                        help="(차단용) 1단계 수익화 비율 시도 — 0 이외의 값은 종료 코드 4 로 차단")
    parser.add_argument("--enable-monetization", action="store_true",
                        help="(차단용) 1단계 수익화 활성화 시도 — 항상 종료 코드 4 로 차단")
    parser.add_argument("--json", action="store_true", help="표준출력에 JSON 하나만 출력")
    parser.add_argument("--format", choices=("text", "json"), default="text",
                        help="표준출력 형식 (기본 text). --json 과 동일")
    args = parser.parse_args(argv)

    output_json = bool(args.json) or args.format == "json"

    try:
        flags = _parse_flag_selection(args.flags)
        enable_ugc = _list_or_input_error(args.enable_ugc, "--enable-ugc")
        enable_lfg = _list_or_input_error(args.enable_lfg, "--enable-lfg")
        disable_ugc = _list_or_input_error(args.disable_ugc, "--disable-ugc") or []
        disable_lfg = _list_or_input_error(args.disable_lfg, "--disable-lfg") or []

        if args.apply and not args.config:
            raise InputError("--apply 에는 --config <파일> 이 필요합니다 (갱신 대상 파일 하나만)")

        # 선택하지 않은 flag 에 대해 enable/disable 요청을 주면 오해를 막기 위해 입력 오류로 끝낸다.
        if UGC_KEY not in flags and (args.enable_ugc is not None or args.disable_ugc is not None):
            raise InputError("--flags 에 ugc 가 없는데 --enable-ugc/--disable-ugc 가 지정되었습니다")
        if LFG_KEY not in flags and (args.enable_lfg is not None or args.disable_lfg is not None):
            raise InputError("--flags 에 lfg 가 없는데 --enable-lfg/--disable-lfg 가 지정되었습니다")

        report = load_kpi_json(args.kpi_json)
        raw_config, _exists = load_config(args.config)
        # 설정 목록 값도 여기서 미리 검증한다 (오류면 exit 2)
        config_lists(raw_config)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    cli_violations: list[dict] = []
    if args.enable_monetization:
        cli_violations.append({"key": "--enable-monetization", "value": True, "issue": "enabled"})
    if args.monetization_pct is not None:
        d = kpi.to_decimal(args.monetization_pct)
        if d is None or d != 0:
            cli_violations.append({"key": "--monetization-pct", "value": args.monetization_pct, "issue": "nonzero"})

    plan = build_plan(
        report, raw_config, flags=flags,
        enable_ugc=enable_ugc, enable_lfg=enable_lfg,
        disable_ugc=disable_ugc, disable_lfg=disable_lfg,
        clear=args.clear, cli_monetization_violations=cli_violations,
        config_path=args.config,
    )

    dry_run = not args.apply
    plan["dry_run"] = dry_run
    plan["applied"] = False

    def emit() -> None:
        if output_json:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            print(render_text(plan), end="")
            if plan["status"] == "blocked_monetization":
                print("  → 1단계 수익화 플래그는 0% · 비활성만 허용 — 차단(종료 코드 4).",
                      file=sys.stderr)
            elif plan["status"] == "blocked":
                print("  → 1차 KPI 미통과 게임이 포함되어 적용하지 않았습니다(종료 코드 3).",
                      file=sys.stderr)

    if plan["status"] == "blocked_monetization":
        emit()
        return 4
    if plan["status"] == "blocked":
        emit()
        return 3

    if args.apply:
        try:
            text = json.dumps(plan["next_config"], ensure_ascii=False, indent=2) + "\n"
            write_atomic(pathlib.Path(args.config), text)
        except (OSError, ValueError) as exc:
            print(f"error: 설정 파일 쓰기 실패: {exc}", file=sys.stderr)
            return 1
        plan["applied"] = True
        plan["dry_run"] = False
        plan["written"] = {"config": args.config}

    emit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
