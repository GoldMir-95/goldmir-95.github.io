#!/usr/bin/env python3
"""151-A — 1차 KPI 판정 결과 → `ugc_enabled_games` Feature Flag 안전 토글 CLI.

1차 검증 KPI 판정기(143-A `scripts/evaluate_kpi_gate.py --format json`, 지시서 별칭
`evaluate_phase1_kpi.py`)의 **판정 리포트** 를 입력받아, UGC 선택 오픈 Feature Flag
`ugc_enabled_games` (150-A `nextjs-app/src/lib/feature-flags.ts` 계약) 를 안전하게
바꾸는 dry-run/변경 페이로드를 만든다.

안전 규칙 (fail closed)
  1) **PASS 게임만 활성화한다** — FAIL · PENDING_DATA · 측정값 없음 · 리포트에 없는 게임은
     절대 목록에 들어가지 않는다. 요청(`--enable`)에 그런 게임이 있으면 작업 전체를 차단하고
     종료 코드 3 으로 끝낸다(파일을 쓰지 않는다).
  2) 판정 리포트의 `decision` 문자열만 믿지 않고 **수치를 임계치로 다시 계산**해 더 보수적인
     쪽을 쓴다(첫 검색 브라우저 >= 200 · 14일 KST 재검색률 >= 15.0% · 199/14.9 는 FAIL).
  3) 현재 목록(`--current` 또는 환경변수 `ugc_enabled_games`)에 PASS 가 아닌 게임이 남아 있으면
     다음 목록에서 뺀다(`removed_not_pass`). 결과가 비면 킬 스위치(`ugc_enabled_games=`)다.
  4) 기본은 **dry-run** — `--apply` 와 출력 대상(`--out` / `--env-file` / `--github-env`)을
     함께 줘야만 파일을 쓴다.
  5) 게임 slug 는 `^[a-z0-9]+(?:-[a-z0-9]+)*$` 만 허용한다.

입력 리포트 형태(둘 다 지원)
  A. 143-A `evaluate_kpi_gate.py --format json`:
       {"report_date": "2026-12-26",
        "games": {"tft": {"decision": "PASS",
                          "kpis": {"first_search_browsers": {"value": 210, "decision": "PASS"},
                                   "research_rate_14d_pct": {"value": 15.0, "decision": "PASS"}}}}}
  B. 측정 요약(수치만) — 이 CLI 가 같은 임계치로 판정:
       {"report_date": "2026-12-26",
        "games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}
  `--report -` 이면 표준 입력에서 읽는다:
       python3 scripts/evaluate_kpi_gate.py --format json | python3 scripts/toggle_ugc_flag.py --report -

사용
    python3 scripts/toggle_ugc_flag.py --report kpi.json                      # dry-run(전체 PASS)
    python3 scripts/toggle_ugc_flag.py --report kpi.json --enable tft,lol     # 요청 목록
    python3 scripts/toggle_ugc_flag.py --report kpi.json --current tft --disable tft
    python3 scripts/toggle_ugc_flag.py --report kpi.json --clear              # 킬 스위치
    python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --out reports/ugc-flag-payload.json
    python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --env-file .env.local
    python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --github-env "$GITHUB_ENV"
    python3 scripts/toggle_ugc_flag.py --report kpi.json --format json

종료 코드: 0 정상(dry-run 포함) · 2 입력 오류 · 3 PASS 미달 게임 활성화 시도 차단 · 1 쓰기 실패
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
import tempfile
from decimal import Decimal, InvalidOperation

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
KST = dt.timezone(dt.timedelta(hours=9))

TASK = "151-A"
SCHEMA = "nexa-ugc-flag-toggle"
SCHEMA_VERSION = "1.0.0"
FLAG_KEY = "ugc_enabled_games"

PASS = "PASS"
FAIL = "FAIL"
PENDING_DATA = "PENDING_DATA"

# 143-A evaluate_kpi_gate.py · 150-A feature-flags.ts 와 같은 임계치(모두 >=)
THRESHOLDS = {
    "first_search_browsers": {"target": Decimal("200"), "operator": ">=", "unit": "browsers"},
    "research_rate_14d_pct": {"target": Decimal("15.0"), "operator": ">=", "unit": "percent"},
}

# 리포트에서 같은 의미로 쓰이는 키 별칭
METRIC_KEYS = {
    "first_search_browsers": ("first_search_browsers", "firstSearchBrowsers"),
    "research_rate_14d_pct": (
        "research_rate_14d_pct",
        "researched_rate_14d_pct",
        "researchRate14dPct",
    ),
}

GAME_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
NON_GAME_APP_SLUGS = frozenset({"codes", "calendar", "my", "feed"})
_RATE_HARD_LIMIT = Decimal("100")

# 보수적 순서: FAIL 이 가장 강함, 그다음 PENDING_DATA, PASS
_SEVERITY = {PASS: 0, PENDING_DATA: 1, FAIL: 2}


class ReportError(ValueError):
    """입력 리포트를 해석할 수 없음 (종료 코드 2)."""


def now_kst() -> str:
    return dt.datetime.now(KST).isoformat(timespec="seconds")


def discover_games(root: pathlib.Path | str | None = None) -> list[str]:
    """알려진 NEXA 게임 slug(정렬·중복 제거) — data/apps.json + data/registry.json."""
    base = pathlib.Path(root) if root else ROOT
    slugs: set[str] = set()
    apps_path = base / "data" / "apps.json"
    if apps_path.is_file():
        try:
            apps = json.loads(apps_path.read_text(encoding="utf-8")).get("apps", {})
            if isinstance(apps, dict):
                slugs.update(str(s) for s in apps
                             if isinstance(s, str) and s not in NON_GAME_APP_SLUGS)
        except (ValueError, TypeError):
            pass
    registry_path = base / "data" / "registry.json"
    if registry_path.is_file():
        try:
            reg = json.loads(registry_path.read_text(encoding="utf-8"))
            for game in (reg.get("games", []) if isinstance(reg, dict) else []):
                if isinstance(game, dict) and isinstance(game.get("slug"), str):
                    slugs.add(game["slug"])
        except (ValueError, TypeError):
            pass
    return sorted(slugs)


# --------------------------------------------------------------------------- #
# 판정 — 수치 재계산 + 리포트 판정 중 더 보수적인 쪽
# --------------------------------------------------------------------------- #
def to_decimal(value) -> Decimal | None:
    """측정값을 Decimal 로. None · bool · 비수치 · NaN/Inf 는 None(미측정)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    if isinstance(value, str):
        try:
            d = Decimal(value.strip())
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def worst(*decisions: str | None) -> str:
    valid = [d for d in decisions if d in _SEVERITY]
    if not valid:
        return PENDING_DATA
    return max(valid, key=lambda d: _SEVERITY[d])


def decide_from_value(metric: str, value) -> tuple[str, float | int | None]:
    """수치 1개 → (판정, 리포트에 실을 정규화 값)."""
    d = to_decimal(value)
    if metric == "research_rate_14d_pct" and d is not None:
        if d < 0 or d > _RATE_HARD_LIMIT:
            d = None  # 0~100 밖은 측정 오류 → 미측정
    if d is None:
        return PENDING_DATA, None
    target = THRESHOLDS[metric]["target"]
    decision = PASS if d >= target else FAIL
    cleaned = float(d) if isinstance(value, float) or "." in str(value) else int(d)
    return decision, cleaned


def _decision_from_report(entry: dict, metric: str) -> tuple[str | None, object, bool]:
    """143-A 리포트 `kpis.<metric>` 형태 → (리포트 판정, 값, 값 키 존재 여부)."""
    kpis = entry.get("kpis")
    if not isinstance(kpis, dict):
        return None, None, False
    item = kpis.get(metric)
    if not isinstance(item, dict):
        return None, None, False
    decision = item.get("decision")
    decision = decision if isinstance(decision, str) and decision.upper() in _SEVERITY else None
    value = item.get("value")
    present = ("value" in item) and value is not None
    return (decision.upper() if decision else None), value, present


def _flat_value(entry: dict, metric: str) -> tuple[object, bool]:
    for key in METRIC_KEYS[metric]:
        if key in entry and entry[key] is not None:
            return entry[key], True
    return None, False


def classify_game(slug: str, entry) -> dict:
    """게임 1종의 KPI 판정(보수적). entry 는 143-A 게임 리포트 또는 측정 요약."""
    slug = str(slug)
    if entry is None:
        entry = {}
    if not isinstance(entry, dict):
        raise ReportError(f"report entry for game {slug!r} must be an object or null")

    metrics: dict[str, dict] = {}
    for metric in THRESHOLDS:
        rep_decision, kpi_value, kpi_present = _decision_from_report(entry, metric)
        flat_val, flat_present = _flat_value(entry, metric)
        if kpi_present and flat_present:
            # 둘 다 있으면 더 보수적인 수치를 쓴다
            decisions = []
            values = []
            for v in (kpi_value, flat_val):
                d, cleaned = decide_from_value(metric, v)
                decisions.append(d)
                values.append(cleaned)
            value_decision = worst(*decisions)
            cleaned = values[0] if decisions[0] == value_decision else values[1]
            present = True
        elif kpi_present:
            value_decision, cleaned = decide_from_value(metric, kpi_value)
            present = True
        elif flat_present:
            value_decision, cleaned = decide_from_value(metric, flat_val)
            present = True
        else:
            value_decision, cleaned = PENDING_DATA, None
            present = False

        metric_decision = worst(value_decision, rep_decision)
        # 값이 없는데 리포트가 PASS 라면 믿지 않는다(가짜 PASS 차단)
        if cleaned is None and metric_decision == PASS:
            metric_decision = PENDING_DATA
        metrics[metric] = {
            "value": cleaned,
            "present": present,
            "decision": metric_decision,
            "target": float(THRESHOLDS[metric]["target"]),
            "operator": THRESHOLDS[metric]["operator"],
            "unit": THRESHOLDS[metric]["unit"],
        }

    overall = worst(*(m["decision"] for m in metrics.values()))
    # 리포트에 종합 판정·후보 플래그가 있으면 더 보수적으로
    reported_overall = entry.get("decision") or entry.get("kpi_decision")
    if isinstance(reported_overall, str) and reported_overall.upper() in _SEVERITY:
        overall = worst(overall, reported_overall.upper())
    if "ugc_open_eligible" in entry and entry.get("ugc_open_eligible") is not True:
        overall = worst(overall, PENDING_DATA if overall == PASS else overall)

    return {
        "slug": slug,
        "decision": overall,
        "eligible": overall == PASS,
        "kpis": metrics,
        "blocking_reasons": [f"{m}:{metrics[m]['decision']}" for m in THRESHOLDS
                             if metrics[m]["decision"] != PASS],
    }


def parse_report(data) -> dict:
    """판정 리포트 JSON → {report_date, schema, source, games:{slug: classification}}."""
    if not isinstance(data, dict):
        raise ReportError("report JSON must be an object")
    raw_games = None
    for key in ("games", "results"):
        if key in data:
            raw_games = data[key]
            break
    if raw_games is None:
        raise ReportError("report JSON has no 'games' object (evaluate_kpi_gate.py --format json)")
    items: list[tuple[str, object]] = []
    if isinstance(raw_games, dict):
        items = [(str(slug), entry) for slug, entry in raw_games.items()]
    elif isinstance(raw_games, list):
        for idx, entry in enumerate(raw_games):
            if not isinstance(entry, dict) or not entry.get("slug"):
                raise ReportError(f"games[{idx}] must be an object with 'slug'")
            items.append((str(entry["slug"]), entry))
    else:
        raise ReportError("'games' must be an object keyed by game slug or a list")
    if not items:
        raise ReportError("report JSON has no games")

    games: dict[str, dict] = {}
    for slug, entry in items:
        slug_norm = slug.strip().lower()
        if not GAME_SLUG_RE.match(slug_norm):
            raise ReportError(f"invalid game slug in report: {slug!r}")
        games[slug_norm] = classify_game(slug_norm, entry)

    report_date = data.get("report_date")
    if report_date is None and isinstance(data.get("input"), dict):
        report_date = data["input"].get("report_date")
    return {
        "report_date": report_date,
        "schema": data.get("schema"),
        "task": data.get("task"),
        "games": games,
    }


# --------------------------------------------------------------------------- #
# 목록 정규화 · 계획
# --------------------------------------------------------------------------- #
def parse_game_list(value) -> list[str]:
    """쉼표 구분 문자열 또는 리스트 → 정규화 slug 목록(순서 유지·중복 제거)."""
    if value is None:
        return []
    if isinstance(value, str):
        parts = value.split(",")
    elif isinstance(value, (list, tuple, set)):
        parts = [str(v) for v in value]
    else:
        raise ReportError("game list must be a comma-separated string or list")
    out: list[str] = []
    for part in parts:
        slug = part.strip().lower()
        if not slug:
            continue
        if not GAME_SLUG_RE.match(slug):
            raise ReportError(f"invalid game slug: {part!r} (allowed: ^[a-z0-9]+(?:-[a-z0-9]+)*$)")
        if slug not in out:
            out.append(slug)
    return out


def build_plan(report: dict, current: list[str] | None = None,
               enable: list[str] | None = None, disable: list[str] | None = None,
               clear: bool = False, known_games: list[str] | None = None) -> dict:
    """판정 리포트 + 현재 목록 + 요청 → 다음 ugc_enabled_games 목록/페이로드.

    PASS 게임만 다음 목록에 들어간다. PASS 가 아닌 게임을 --enable 로 요청하면
    blocked 에 남기고 status='blocked' 로 끝낸다(적용 금지).
    """
    games: dict[str, dict] = report["games"]
    eligible = sorted(slug for slug, g in games.items() if g["eligible"])
    eligible_set = set(eligible)
    current_list = list(dict.fromkeys(current or []))
    known = set(known_games) if known_games is not None else set(games)

    requested = [] if clear else (eligible if enable is None else list(dict.fromkeys(enable)))
    blocked: list[dict] = []
    requested_allowed: list[str] = []
    for slug in requested:
        if slug not in games:
            reason = "unknown_game" if known and slug not in known else "not_in_report"
            blocked.append({"game": slug, "reason": reason})
            continue
        classification = games[slug]
        if not classification["eligible"]:
            reason = "kpi_fail" if classification["decision"] == FAIL else "kpi_pending_data"
            blocked.append({"game": slug, "reason": reason,
                            "blocking_reasons": classification["blocking_reasons"]})
            continue
        requested_allowed.append(slug)

    # 현재 목록에 PASS 가 아닌 게임이 남아 있으면 fail closed — 다음 목록에서 뺀다
    removed_not_pass = [slug for slug in current_list if slug not in eligible_set]
    retained = [slug for slug in current_list if slug in eligible_set]

    if clear:
        next_games: list[str] = []
    else:
        disable_set = set(parse_game_list(disable or []))
        next_games = sorted((set(requested_allowed) | set(retained)) - disable_set)

    baseline = sorted(set(current_list))
    changed = next_games != baseline
    if clear and not current_list:
        changed = False
    if not next_games and current_list:
        action = "clear"
    elif changed:
        action = "update"
    else:
        action = "noop"

    return {
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "task": TASK,
        "generated_at": now_kst(),
        "key": FLAG_KEY,
        "value": ",".join(next_games),
        "games": next_games,
        "previous": current_list,
        "changed": changed,
        "action": action,
        "eligible": eligible,
        "blocked": blocked,
        "status": "blocked" if blocked else "ok",
        "removed_not_pass": removed_not_pass,
        "report": {
            "report_date": report.get("report_date"),
            "schema": report.get("schema"),
            "task": report.get("task"),
        },
        "thresholds": {m: {"target": float(t["target"]), "operator": t["operator"], "unit": t["unit"]}
                       for m, t in THRESHOLDS.items()},
        "games_report": {slug: {"decision": g["decision"], "eligible": g["eligible"],
                                "kpis": g["kpis"], "blocking_reasons": g["blocking_reasons"]}
                         for slug, g in games.items()},
    }


# --------------------------------------------------------------------------- #
# 출력 대상 쓰기 (--apply 일 때만)
# --------------------------------------------------------------------------- #
def env_assignment_line(value: str) -> str:
    return f"{FLAG_KEY}={value}\n"


def render_env_file_update(existing_text: str, value: str) -> tuple[str, str, bool]:
    """dotenv 텍스트에서 ugc_enabled_games 줄을 교체(없으면 추가). (새 텍스트, before, existed)."""
    lines = existing_text.splitlines(keepends=True)
    out: list[str] = []
    replaced = False
    before = ""
    pattern = re.compile(r"^\s*(?:export\s+)?" + re.escape(FLAG_KEY) + r"\s*=")
    for line in lines:
        if pattern.match(line):
            if not replaced:
                before = line.rstrip("\n")
                out.append(env_assignment_line(value))
                replaced = True
            # 중복 줄은 제거
            continue
        out.append(line)
    if not replaced:
        if out and not out[-1].endswith("\n"):
            out[-1] += "\n"
        out.append(env_assignment_line(value))
    return "".join(out), before, replaced


def write_atomic(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".ugc-flag-", dir=str(path.parent))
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


def apply_plan(plan: dict, *, out: str | None = None, env_file: str | None = None,
               github_env: str | None = None) -> dict:
    """plan 을 실제 출력 대상에 쓴다. 반환: 쓴 대상 목록."""
    if plan.get("blocked"):
        raise ValueError("blocked plan must not be applied")
    written: dict = {}
    value = plan["value"]
    if out:
        payload = dict(plan)
        payload["dry_run"] = False
        payload["applied"] = True
        write_atomic(pathlib.Path(out), json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        written["json_out"] = out
    if env_file:
        path = pathlib.Path(env_file)
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        new_text, before, existed = render_env_file_update(existing, value)
        write_atomic(path, new_text)
        written["env_file"] = env_file
        written["env_file_previous_line"] = before
        written["env_file_replaced_existing"] = existed
    if github_env:
        path = pathlib.Path(github_env)
        existing = path.read_text(encoding="utf-8") if path.is_file() else ""
        if existing and not existing.endswith("\n"):
            existing += "\n"
        write_atomic(path, existing + env_assignment_line(value))
        written["github_env"] = github_env
    return written


# --------------------------------------------------------------------------- #
# 텍스트 렌더
# --------------------------------------------------------------------------- #
def render_text(plan: dict) -> str:
    lines = [
        f"[{TASK}] ugc_enabled_games 토글 계획 ({'DRY-RUN' if plan.get('dry_run', True) else 'APPLIED'})",
        f"  상태: {plan['status']} · 동작: {plan['action']} · 변경: {'예' if plan['changed'] else '아니오'}",
        f"  판정 리포트: 기준일 {plan['report'].get('report_date') or '—'} · schema {plan['report'].get('schema') or '—'}",
        f"  PASS 게임(활성 가능): {', '.join(plan['eligible']) if plan['eligible'] else '없음'}",
        f"  현재 → 다음: [{', '.join(plan['previous'])}] → [{', '.join(plan['games'])}]",
        f"  {FLAG_KEY}={plan['value']}",
    ]
    if plan["removed_not_pass"]:
        lines.append(f"  PASS 아님으로 현재 목록에서 제거: {', '.join(plan['removed_not_pass'])}")
    if plan["blocked"]:
        lines.append("  ⛔ 차단된 요청(PASS 미달 — 활성화 금지):")
        for b in plan["blocked"]:
            extra = f" ({', '.join(b.get('blocking_reasons') or [])})" if b.get("blocking_reasons") else ""
            lines.append(f"    - {b['game']}: {b['reason']}{extra}")
    lines.append("")
    lines.append("| 게임 | 판정 | 첫 검색 브라우저 | 재검색률(%) | 활성 |")
    lines.append("|---|---|---:|---:|---|")
    for slug, g in plan["games_report"].items():
        b = g["kpis"]["first_search_browsers"]
        r = g["kpis"]["research_rate_14d_pct"]
        bv = "—" if b["value"] is None else str(b["value"])
        rv = "—" if r["value"] is None else f"{float(r['value']):.1f}"
        lines.append(f"| {slug} | {g['decision']} | {bv} | {rv} | {'예' if g['eligible'] else '아니오'} |")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def load_report_arg(path: str) -> dict:
    if path == "-":
        raw = sys.stdin.read()
    else:
        p = pathlib.Path(path)
        if not p.is_file():
            raise ReportError(f"report file not found: {path}")
        raw = p.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ReportError(f"report JSON parse error: {exc}") from exc
    return parse_report(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="1차 KPI 판정 결과 → ugc_enabled_games Feature Flag 안전 토글 (dry-run 기본) — 151-A"
    )
    parser.add_argument("--report", required=True,
                        help="KPI 판정 리포트 JSON 경로 (evaluate_kpi_gate.py --format json / '-' = stdin)")
    parser.add_argument("--current", default=None,
                        help="현재 ugc_enabled_games 값 (쉼표 구분). 없으면 환경변수 ugc_enabled_games")
    parser.add_argument("--enable", default=None,
                        help="활성화 요청 게임 목록(쉼표 구분). 생략하면 PASS 게임 전체가 요청")
    parser.add_argument("--disable", default=None, help="비활성화할 게임 목록(쉼표 구분)")
    parser.add_argument("--clear", action="store_true", help="킬 스위치 — 다음 목록을 빈 값으로")
    parser.add_argument("--apply", action="store_true", help="실제로 쓰기(기본은 dry-run)")
    parser.add_argument("--out", default=None, help="JSON 페이로드 출력 경로")
    parser.add_argument("--env-file", default=None, help="dotenv 파일의 ugc_enabled_games 줄을 갱신")
    parser.add_argument("--github-env", default=None, help="GITHUB_ENV 파일에 ugc_enabled_games 줄 추가")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="표준 출력 형식")
    args = parser.parse_args(argv)

    try:
        report = load_report_arg(args.report)
        current_raw = args.current if args.current is not None else os.environ.get(FLAG_KEY, "")
        current = parse_game_list(current_raw)
        enable = parse_game_list(args.enable) if args.enable is not None else None
        disable = parse_game_list(args.disable) if args.disable is not None else None
    except ReportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    plan = build_plan(report, current=current, enable=enable, disable=disable,
                      clear=args.clear, known_games=discover_games())
    dry_run = not args.apply
    plan["dry_run"] = dry_run
    plan["applied"] = False
    plan["targets"] = {"json_out": args.out, "env_file": args.env_file, "github_env": args.github_env}

    if args.apply and not (args.out or args.env_file or args.github_env):
        print("error: --apply 에는 --out / --env-file / --github-env 중 하나 이상이 필요합니다", file=sys.stderr)
        return 2

    if plan["blocked"]:
        # PASS 미달 게임 활성화 요청 → 어떤 파일도 쓰지 않고 차단
        if args.format == "json":
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            print(render_text(plan), end="")
            print("  → PASS 미달 게임이 포함되어 적용하지 않았습니다(종료 코드 3).", file=sys.stderr)
        return 3

    written: dict = {}
    if args.apply:
        try:
            written = apply_plan(plan, out=args.out, env_file=args.env_file, github_env=args.github_env)
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        plan["applied"] = True
        plan["dry_run"] = False
        plan["written"] = written
        if args.out:
            # out JSON 자체에 applied/dry_run/written 반영은 apply_plan 이 이미 씀
            pass

    if args.format == "json":
        print(json.dumps(plan, ensure_ascii=False, indent=2))
    else:
        print(render_text(plan), end="")
        if written:
            print("  기록: " + ", ".join(f"{k}={v}" for k, v in written.items()
                                       if not k.startswith("env_file_") and k != "github_env"))
        elif dry_run:
            print("  (dry-run — 파일을 쓰지 않았습니다. 적용하려면 --apply 와 --out/--env-file/--github-env)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
