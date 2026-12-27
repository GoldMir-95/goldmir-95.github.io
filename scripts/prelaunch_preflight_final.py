#!/usr/bin/env python3
"""[179-A] NEXA 프로덕션 런칭 직전 원샷 프리플라이트 (6개 핵심 게이트 오케스트레이터).

단일 명령으로 아래 6개 핵심 게이트를 순서대로 실행·판정하고, 요약 JSON · 마크다운 체크리스트 ·
사람용 텍스트 표 중 하나를 출력한다.

    1. supabase_migration   verify_supabase_migration_order.py --json  (001~007 순서·의존·문법)
                            + (있으면) scripts/rls_policy_audit.py --json  (RLS 정책 보조 감사)
    2. vercel_env            check_vercel_env.py --json [--actual ENVFILE]
                            + 운영 가드 USE_DEV_SAMPLE_DATA=false · ANALYTICS_IS_TEST=false
    3. stale_hubs            auto_refresh_stale_hubs.py --dry-run --json  (3대 허브 14일 신선도 경계)
    4. seo_schema_rich       audit_seo_schema_rich.py --json  (리치 SEO/JSON-LD·canonical·hreflang·OG)
    5. gacha_math            verify_gacha_calculators_math.py --json  (6대 가챠 계산기 수학 불변식)
    6. overlay_bundle        build_overlay_bundle.py --check --json  (< 50KB 오버레이 번들 검증)

정직성 원칙 (No Stub)
  · 스크립트가 실행 환경에 실제로 존재하면 subprocess 로 실행한다(타임아웃 · stdout/stderr 캡처 ·
    JSON 파싱 시도 · 종료 코드 판정).
  · 아직 `source` 에 병합되지 않아 스크립트가 없으면 가짜 통과를 만들지 않고
    status="not_present" 로 표기한다. `--require-all` 이면 not_present 1건만으로도 exit 1.
  · 기본 `source` 에서는 ①~⑤ 가 아직 열린 Draft PR(#292·#318·#320 등)에 있어 not_present 로 나온다.

비밀값 규칙
  · 민감 환경변수 값·토큰·시크릿은 JSON · 마크다운 · 텍스트 어디에도 원문으로 쓰지 않는다.
    (check_vercel_env.py 자체가 키 이름만 출력하고, 이 스크립트도 출력 문자열 전체를 마스킹한다.)
  · 운영 가드 값은 true/false 여부(상태 이름 disabled / enabled / unset / invalid)만 기록한다.

종료 코드
  0 = GO / GO_PARTIAL   FAIL 0건이고, (--require-all 이면) not_present 도 0건 (WARN 은 통과)
  1 = NO-GO              FAIL 1건 이상, 또는 --require-all 에서 not_present 1건 이상
  2 = 사용 오류          잘못된 인자 · env 파일 없음 · --out 쓰기 실패

사용 예
  python3 scripts/prelaunch_preflight_final.py
  python3 scripts/prelaunch_preflight_final.py --json --out reports/prelaunch-preflight.json
  python3 scripts/prelaunch_preflight_final.py --markdown --out reports/prelaunch-preflight.md
  python3 scripts/prelaunch_preflight_final.py --require-all --timeout 180 --json
  python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all
  python3 scripts/prelaunch_preflight_final.py --json --markdown --out reports/prelaunch-preflight.md
                                                                  # stdout=JSON · --out=마크다운
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

TASK_ID = "179-A"
SCHEMA = "nexa.prelaunch-preflight-final.v1"
VERSION = "1.0"
DEFAULT_TIMEOUT_S = 120.0
OUTPUT_TAIL_CHARS = 600
REASON_LIST_MAX = 4

STATUS_PASS = "pass"
STATUS_WARN = "warn"
STATUS_FAIL = "fail"
STATUS_NOT_PRESENT = "not_present"

STATUS_ORDER = {STATUS_PASS: 0, STATUS_WARN: 1, STATUS_FAIL: 2}
STATUS_LABEL = {
    STATUS_PASS: "PASS",
    STATUS_WARN: "WARN",
    STATUS_FAIL: "FAIL",
    STATUS_NOT_PRESENT: "NOT_PRESENT",
}
STATUS_ICON = {STATUS_PASS: "✓", STATUS_WARN: "!", STATUS_FAIL: "✗", STATUS_NOT_PRESENT: "·"}

DECISION_GO = "GO"
DECISION_GO_PARTIAL = "GO_PARTIAL"
DECISION_NO_GO = "NO-GO"

EXIT_OK = 0
EXIT_BLOCKED = 1
EXIT_USAGE = 2

# 운영 가드 — 프로덕션 런칭 직전 반드시 false 여야 하는 스위치 (값은 절대 출력하지 않는다)
GUARD_FALSE_VARS: tuple[str, ...] = ("USE_DEV_SAMPLE_DATA", "ANALYTICS_IS_TEST")
GUARD_TRUTHY = {"1", "true", "yes", "on", "y", "t"}
GUARD_FALSY = {"0", "false", "no", "off", "n", "f"}

RLS_AUDIT_CANDIDATES: tuple[str, ...] = ("scripts/rls_policy_audit.py",)
MIGRATIONS_REL = ("nextjs-app", "supabase", "migrations")

# 민감값 마스킹
REDACTED = "***"
SECRET_ENV_NAME_RE = re.compile(
    r"(SECRET|TOKEN|PASSWORD|PASSWD|KEY|CREDENTIAL|AUTH|COOKIE|SESSION)",
    re.IGNORECASE,
)
SECRET_MIN_LEN = 8
PEM_BLOCK_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
    re.DOTALL,
)
TOKEN_SHAPE_RE = re.compile(
    r"(?<![A-Za-z0-9])("
    r"sk-[A-Za-z0-9_-]{12,}"
    r"|AIza[0-9A-Za-z_-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{16,}"
    r"|github_pat_[A-Za-z0-9_]{16,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}"
    r")"
)
KEY_VALUE_SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|secret|token|api[_-]?key|apikey|authorization|bearer)"
    r"(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;]+)"
)

SKIP_SEARCH_DIRS = {".git", "node_modules", "__pycache__", "dist", ".next", ".venv", "venv"}


# --------------------------------------------------------------------------- #
# 게이트 명세
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class GateSpec:
    key: int
    id: str
    title: str
    goal: str
    candidates: tuple[str, ...]
    args: tuple[str, ...]
    pr_hint: str


GATES: tuple[GateSpec, ...] = (
    GateSpec(
        key=1,
        id="supabase_migration",
        title="Supabase 마이그레이션 순서(001~007) · RLS",
        goal="nextjs-app/supabase/migrations 001~007 순서·의존·SQL 문법 + RLS 정책 보조 감사",
        candidates=(
            "scripts/verify_supabase_migration_order.py",
            "docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py",
        ),
        args=("--json",),
        pr_hint="PR #292(159-A, docs/159a-vercel-supabase-sheets-seed/) · 006=PR #316 · 007=PR #321 — 병합되면 자동 발견",
    ),
    GateSpec(
        key=2,
        id="vercel_env",
        title="Vercel 환경변수 · 운영 가드(USE_DEV_SAMPLE_DATA=false · ANALYTICS_IS_TEST=false)",
        goal="필수 환경변수 충족 + 운영 가드 2종이 true 로 켜지지 않았는지 확인",
        candidates=(
            "scripts/check_vercel_env.py",
            "docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py",
        ),
        args=("--json",),
        pr_hint="PR #292(159-A, docs/159a-vercel-supabase-sheets-seed/) — 병합되면 자동 발견",
    ),
    GateSpec(
        key=3,
        id="stale_hubs",
        title="3대 주력 허브 데이터 신선도(dry-run)",
        goal="LoL·TFT·실버 팰리스 14일 stale 경계 감지 — dry-run 이라 파일을 수정하지 않음",
        candidates=("scripts/auto_refresh_stale_hubs.py",),
        args=("--dry-run", "--json"),
        pr_hint="PR #318(174-A) — source 미병합",
    ),
    GateSpec(
        key=4,
        id="seo_schema_rich",
        title="리치 SEO/JSON-LD 감사",
        goal="dist/ 전 페이지 JSON-LD·canonical·hreflang·OG 정합성 감사 (dist/ 빌드 필요)",
        candidates=("scripts/audit_seo_schema_rich.py",),
        args=("--json",),
        pr_hint="PR #318(174-A) — source 미병합 · 먼저 python3 scripts/build.py --clean",
    ),
    GateSpec(
        key=5,
        id="gacha_math",
        title="6대 가챠 계산기 수학 불변식",
        goal="6대 가챠 계산기 확률·천장·경계값 불변식 검증",
        candidates=("scripts/verify_gacha_calculators_math.py",),
        args=("--json",),
        pr_hint="PR #320(176-A) — source 미병합",
    ),
    GateSpec(
        key=6,
        id="overlay_bundle",
        title="오버레이 경량 번들(< 50KB) 검증",
        goal="overlay-app/api/generated 3종 번들이 최신이고 50KB 미만인지 확인",
        candidates=("scripts/build_overlay_bundle.py",),
        args=("--check", "--json"),
        pr_hint="source 에 존재(146-A·154-A)",
    ),
)

GATE_IDS: tuple[str, ...] = tuple(g.id for g in GATES)


# --------------------------------------------------------------------------- #
# 공통 유틸
# --------------------------------------------------------------------------- #
def _now_iso() -> str:
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _worse(a: str, b: str) -> str:
    return a if STATUS_ORDER.get(a, 0) >= STATUS_ORDER.get(b, 0) else b


def _to_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _first_line(text: str, limit: int = 200) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line[:limit]
    return ""


def _short_list(items: Sequence[Any], limit: int = REASON_LIST_MAX) -> str:
    rows = [str(x).strip() for x in items if str(x).strip()]
    if not rows:
        return ""
    head = " / ".join(rows[:limit])
    if len(rows) > limit:
        head += f" 외 {len(rows) - limit}건"
    return head


def _tail(text: str, limit: int = OUTPUT_TAIL_CHARS) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return "…" + text[-limit:]


def _git_info(root: Path) -> dict[str, Any]:
    info: dict[str, Any] = {"head": None, "branch": None}
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short=8", "HEAD"],
            capture_output=True, text=True, timeout=15,
        )
        if head.returncode == 0:
            info["head"] = head.stdout.strip() or None
        br = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=15,
        )
        if br.returncode == 0:
            info["branch"] = br.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return info


def parse_json_output(text: str) -> Any:
    """stdout 전체 → 마지막 JSON 줄 → 첫 '{'~마지막 '}' 순서로 JSON 파싱을 시도한다."""
    raw = (text or "").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        pass
    for line in reversed(raw.splitlines()):
        line = line.strip()
        if line.startswith("{") or line.startswith("["):
            try:
                return json.loads(line)
            except (ValueError, TypeError):
                continue
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(raw[start:end + 1])
        except (ValueError, TypeError):
            return None
    return None


# --------------------------------------------------------------------------- #
# 비밀값 마스킹
# --------------------------------------------------------------------------- #
def collect_secret_values(environ: dict[str, str] | None = None) -> list[str]:
    """민감한 이름의 환경변수 값 목록(긴 값 우선). 값 자체는 어떤 출력에도 쓰지 않는다."""
    env = os.environ if environ is None else environ
    values: list[str] = []
    for name, value in env.items():
        if not value or not SECRET_ENV_NAME_RE.search(name):
            continue
        if len(value) < SECRET_MIN_LEN:
            continue
        values.append(value)
    # 긴 값부터 치환해야 부분 문자열이 먼저 지워지지 않는다
    return sorted(set(values), key=len, reverse=True)


def mask_text(text: str, secrets: Sequence[str] = ()) -> str:
    if not text:
        return text
    out = str(text)
    for secret in secrets:
        if secret and secret in out:
            out = out.replace(secret, REDACTED)
    out = PEM_BLOCK_RE.sub(REDACTED, out)
    out = TOKEN_SHAPE_RE.sub(REDACTED, out)
    out = KEY_VALUE_SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", out)
    return out


def mask_object(obj: Any, secrets: Sequence[str] = ()) -> Any:
    if isinstance(obj, str):
        return mask_text(obj, secrets)
    if isinstance(obj, list):
        return [mask_object(x, secrets) for x in obj]
    if isinstance(obj, dict):
        return {k: mask_object(v, secrets) for k, v in obj.items()}
    return obj


# --------------------------------------------------------------------------- #
# env 파일 · 운영 가드
# --------------------------------------------------------------------------- #
def parse_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE 단순 파서 (export 접두 · 따옴표 · 주석 허용). 값은 메모리에서만 쓰고 출력하지 않는다."""
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].strip()
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key or ""):
            out[key] = value
    return out


def evaluate_guard(values: dict[str, str], source: str) -> dict[str, Any]:
    """USE_DEV_SAMPLE_DATA / ANALYTICS_IS_TEST 가 false 인지 확인한다. 값은 상태 이름으로만 기록."""
    items: dict[str, dict[str, str]] = {}
    worst = STATUS_PASS
    notes: list[str] = []
    for name in GUARD_FALSE_VARS:
        if name not in values:
            state, st = "unset", STATUS_WARN
            note = "미설정 — 운영에서는 false 명시 권장(저장소에 기본값 참조 없음)"
        else:
            raw = (values.get(name) or "").strip()
            low = raw.lower()
            if raw == "":
                state, st = "unset", STATUS_WARN
                note = "빈 값 — 운영에서는 false 명시"
            elif low in GUARD_TRUTHY:
                state, st = "enabled", STATUS_FAIL
                note = "true 로 켜짐 — 운영 배포 금지(반드시 false)"
            elif low in GUARD_FALSY:
                state, st = "disabled", STATUS_PASS
                note = "false 확인"
            else:
                state, st = "invalid", STATUS_FAIL
                note = "허용 값은 false 만 (true/false)"
        items[name] = {"state": state, "status": st, "ok": st == STATUS_PASS, "note": note}
        worst = _worse(worst, st)
        if st != STATUS_PASS:
            notes.append(f"{name} {state}")
    return {
        "source": source,
        "status": worst,
        "ok": worst == STATUS_PASS,
        "vars": items,
        "reason": " · ".join(notes),
    }


# --------------------------------------------------------------------------- #
# 스크립트 탐색
# --------------------------------------------------------------------------- #
def _iter_search(root: Path, base: str):
    base_path = root / base
    if not base_path.is_dir():
        return
    for path in sorted(base_path.rglob("*")):
        if any(part in SKIP_SEARCH_DIRS for part in path.parts):
            continue
        if path.is_file():
            yield path


def locate_script(root: Path, candidates: Sequence[str]) -> tuple[str | None, list[str], list[str]]:
    """후보 경로 → scripts/ · docs/ 하위 동명 파일 순으로 탐색한다.

    반환: (찾은 상대경로 | None, 시도한 후보 목록, 안내용 탐색 설명).
    """
    for rel in candidates:
        if (root / rel).is_file():
            return rel, list(candidates), []
    wanted = {Path(c).name for c in candidates}
    searched_bases: list[str] = []
    for base in ("scripts", "docs"):
        searched_bases.append(base)
        for path in _iter_search(root, base):
            if path.name in wanted:
                try:
                    return path.relative_to(root).as_posix(), list(candidates), []
                except ValueError:
                    continue
    notes = [f"{b}/** 에서 동명 파일 없음: {', '.join(sorted(wanted))}" for b in searched_bases]
    return None, list(candidates), notes


def list_migrations(root: Path) -> list[str]:
    mig_dir = root.joinpath(*MIGRATIONS_REL)
    if not mig_dir.is_dir():
        return []
    return sorted(p.name for p in mig_dir.glob("*.sql") if p.is_file())


# --------------------------------------------------------------------------- #
# 게이트별 판정
# --------------------------------------------------------------------------- #
def _evaluate_supabase(rc: int, payload: Any, stdout: str, stderr: str, root: Path) -> tuple[str, str, dict, list[str]]:
    migrations = list_migrations(root)
    details: dict[str, Any] = {"migrations_on_disk": migrations}
    lines: list[str] = [f"마이그레이션 파일(nextjs-app/supabase/migrations): {', '.join(migrations) if migrations else '없음'}"]

    if isinstance(payload, dict):
        files = payload.get("files") or []
        prefixes = [str(f.get("prefix")) for f in files if isinstance(f, dict) and f.get("prefix")]
        details.update({
            "ok": payload.get("ok"),
            "parser": payload.get("parser"),
            "files_checked": len(files),
            "prefixes": prefixes,
            "errors": len(payload.get("errors") or []),
            "warnings": len(payload.get("warnings") or []),
            "fatal": payload.get("fatal"),
        })
        lines.append(
            f"검사 파일 {len(files)}개 · 접두 {', '.join(prefixes) if prefixes else '없음'}"
            f" · parser {payload.get('parser')} · 오류 {details['errors']} · 경고 {details['warnings']}"
        )
    elif payload is not None:
        details["payload_type"] = type(payload).__name__

    if rc != 0:
        parts = [f"종료 코드 {rc}"]
        if isinstance(payload, dict):
            if payload.get("fatal"):
                parts.append(f"fatal: {payload['fatal']}")
            errs = payload.get("errors") or []
            if errs:
                parts.append(f"오류 {len(errs)}건 — {_short_list(errs)}")
            elif payload.get("ok") is False:
                parts.append("ok=false")
        else:
            line = _first_line(stderr or stdout)
            if line:
                parts.append(line)
        return STATUS_FAIL, " · ".join(parts), details, lines

    if payload is None:
        details["json_parsed"] = False
        return STATUS_PASS, "종료 코드 0 (JSON 출력 없음 — 종료 코드로만 판정)", details, lines
    if not isinstance(payload, dict):
        details["json_parsed"] = False
        return STATUS_PASS, "종료 코드 0 (JSON 객체 아님 — 종료 코드로만 판정)", details, lines
    if payload.get("ok") is False:
        errs = payload.get("errors") or []
        return STATUS_FAIL, "ok=false" + (f" · 오류 {len(errs)}건 — {_short_list(errs)}" if errs else ""), details, lines
    if payload.get("errors"):
        errs = payload.get("errors") or []
        return STATUS_FAIL, f"오류 {len(errs)}건 — {_short_list(errs)}", details, lines
    if payload.get("warnings"):
        warns = payload.get("warnings") or []
        return STATUS_WARN, f"경고 {len(warns)}건 — {_short_list(warns)}", details, lines
    prefixes = details.get("prefixes") or []
    return STATUS_PASS, f"순서·의존·문법 OK — {details.get('files_checked', 0)}개 파일({', '.join(prefixes) or '목록 없음'})", details, lines


def _run_rls_subaudit(root: Path, timeout_s: float) -> dict[str, Any]:
    """① 의 보조 점검 — scripts/rls_policy_audit.py 가 있으면 RLS 정책을 정적 감사한다."""
    rel, _, _ = locate_script(root, RLS_AUDIT_CANDIDATES)
    if rel is None:
        return {
            "script": None,
            "status": STATUS_NOT_PRESENT,
            "ok": None,
            "exit_code": None,
            "reason": "scripts/rls_policy_audit.py 없음 — RLS 보조 감사 생략",
            "detail_lines": [],
        }
    started = time.monotonic()
    try:
        proc = subprocess.run(
            [sys.executable, str(root / rel), "--json"],
            cwd=str(root), capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return {
            "script": rel, "status": STATUS_FAIL, "ok": False, "exit_code": None,
            "duration_s": round(time.monotonic() - started, 2),
            "reason": f"타임아웃 {timeout_s:g}초 초과 — RLS 보조 감사 실패 처리",
            "detail_lines": [],
        }
    except OSError as exc:
        return {
            "script": rel, "status": STATUS_FAIL, "ok": False, "exit_code": None,
            "duration_s": round(time.monotonic() - started, 2),
            "reason": f"실행 오류: {exc}", "detail_lines": [],
        }
    duration = round(time.monotonic() - started, 2)
    payload = parse_json_output(proc.stdout or "")
    res: dict[str, Any] = {
        "script": rel, "exit_code": proc.returncode, "duration_s": duration,
        "scope": "supabase/schema.sql (127-A 제안 DDL — 마이그레이션 파일 직접 감사 아님)",
        "ok": None, "status": STATUS_FAIL, "reason": "", "detail_lines": [],
    }
    if isinstance(payload, dict):
        tables = payload.get("tables") or {}
        checks = payload.get("checks") or []
        high = payload.get("high_findings") or []
        warns = payload.get("warnings") or []
        res["ok"] = payload.get("ok")
        res["tables"] = len(tables) if isinstance(tables, (dict, list)) else None
        res["checks_total"] = len(checks) if isinstance(checks, list) else None
        res["checks_failed"] = sum(1 for c in checks if isinstance(c, dict) and c.get("ok") is False) if isinstance(checks, list) else None
        res["high_findings"] = len(high) if isinstance(high, list) else None
        res["warnings"] = len(warns) if isinstance(warns, list) else None
        if payload.get("ok") is False or (isinstance(high, list) and high) or proc.returncode != 0:
            res["status"] = STATUS_FAIL
            res["reason"] = f"RLS high 소견 {len(high) if isinstance(high, list) else '?'}건 · 종료 코드 {proc.returncode}"
        elif isinstance(warns, list) and warns:
            res["status"] = STATUS_WARN
            res["reason"] = f"RLS 경고 {len(warns)}건 — {_short_list(warns, 2)}"
        else:
            res["status"] = STATUS_PASS
            res["reason"] = f"RLS 정책 high 소견 0 — 표 {res.get('tables')}개 · 검사 {res.get('checks_total')}개 통과"
    elif proc.returncode == 0:
        res["status"] = STATUS_PASS
        res["reason"] = "종료 코드 0 (JSON 출력 없음)"
    else:
        res["status"] = STATUS_FAIL
        res["reason"] = f"종료 코드 {proc.returncode} — {_first_line(proc.stderr or proc.stdout) or 'RLS 감사 실패'}"
    if res["status"] != STATUS_NOT_PRESENT:
        res["detail_lines"] = [f"RLS 보조 감사: {STATUS_LABEL[res['status']]} — {res['reason']}"]
    return res


def _evaluate_vercel(rc: int, payload: Any, stdout: str, stderr: str, guard: dict[str, Any], env_source: str) -> tuple[str, str, dict, list[str]]:
    details: dict[str, Any] = {"guard": guard, "env_source": env_source}
    lines: list[str] = [f"환경값 출처: {env_source}"]
    gparts = []
    for name in GUARD_FALSE_VARS:
        item = (guard.get("vars") or {}).get(name) or {}
        gparts.append(f"{name}={item.get('state', 'unknown')}")
    lines.append("운영 가드: " + " · ".join(gparts))

    if isinstance(payload, dict):
        counts = payload.get("counts") or {}
        errs = payload.get("errors") or []
        warns = payload.get("warnings") or []
        required_missing = payload.get("required_missing") or []
        details.update({
            "ok": payload.get("ok"),
            "actual_source": payload.get("actual_source"),
            "credential_method": payload.get("credential_method"),
            "required_total": counts.get("required_total"),
            "required_set": counts.get("required_set"),
            "required_missing": [str(x) for x in required_missing][:15],
            "errors": len(errs),
            "warnings": len(warns),
        })
        lines.append(
            f"필수 {counts.get('required_set', '?')}/{counts.get('required_total', '?')} 충족"
            f" · 경고 {len(warns)} · 오류 {len(errs)}"
        )
        if required_missing:
            lines.append("필수 누락: " + _short_list(required_missing, 8))

    if rc != 0:
        parts = [f"종료 코드 {rc}"]
        if isinstance(payload, dict):
            errs = payload.get("errors") or []
            missing = payload.get("required_missing") or []
            if errs:
                parts.append(f"필수 누락/오류 {len(errs)}건 — {_short_list(errs)}")
            elif missing:
                parts.append("필수 미설정: " + _short_list(missing))
            elif payload.get("ok") is False:
                parts.append("ok=false")
        else:
            line = _first_line(stderr or stdout)
            if line:
                parts.append(line)
        status, reason = STATUS_FAIL, " · ".join(parts)
    elif payload is None:
        details["json_parsed"] = False
        status, reason = STATUS_PASS, "종료 코드 0 (JSON 출력 없음 — 종료 코드로만 판정)"
    elif not isinstance(payload, dict):
        status, reason = STATUS_PASS, "종료 코드 0 (JSON 객체 아님 — 종료 코드로만 판정)"
    elif payload.get("ok") is False:
        errs = payload.get("errors") or []
        status, reason = STATUS_FAIL, "ok=false" + (f" — {_short_list(errs)}" if errs else "")
    elif payload.get("warnings"):
        warns = payload.get("warnings") or []
        status, reason = STATUS_WARN, f"경고 {len(warns)}건 — {_short_list(warns, 3)}"
    else:
        c = payload.get("counts") or {}
        status, reason = STATUS_PASS, f"필수 {c.get('required_set', '?')}/{c.get('required_total', '?')} 충족 · 경고 0"

    # 운영 가드가 스크립트 판정보다 우선한다 (true 로 켜져 있으면 무조건 FAIL)
    g_status = guard.get("status", STATUS_PASS)
    if g_status == STATUS_FAIL:
        status = STATUS_FAIL
        reason = f"운영 가드 위반: {guard.get('reason') or '가드 값 확인 필요'} · {reason}"
    elif g_status == STATUS_WARN and status == STATUS_PASS:
        status = STATUS_WARN
        reason = f"운영 가드 확인 필요: {guard.get('reason') or '가드 미설정'} · {reason}"
    return status, reason, details, lines


def _evaluate_stale(rc: int, payload: Any, stdout: str, stderr: str) -> tuple[str, str, dict, list[str]]:
    details: dict[str, Any] = {}
    lines: list[str] = []
    if isinstance(payload, dict):
        hubs = payload.get("hubs") or []
        hub_rows = [
            {
                "slug": h.get("slug"),
                "state": h.get("state"),
                "age_days": h.get("age_days"),
                "remaining_days": h.get("remaining_days"),
                "checked_at": h.get("checked_at"),
            }
            for h in hubs if isinstance(h, dict)
        ]
        findings = payload.get("findings") or []
        levels = [str(f.get("level")) for f in findings if isinstance(f, dict)]
        warn_rules = sorted({str(f.get("rule")) for f in findings if isinstance(f, dict) and f.get("level") in ("warn", "error") and f.get("rule")})
        details.update({
            "ok": payload.get("ok"),
            "mode": payload.get("mode"),
            "as_of_date": payload.get("as_of_date"),
            "hubs": hub_rows,
            "findings_total": len(findings),
            "findings_error": levels.count("error"),
            "findings_warn": levels.count("warn"),
            "warn_rules": warn_rules,
        })
        if hub_rows:
            bits = []
            for h in hub_rows:
                rem = h.get("remaining_days")
                show_rem = h.get("state") in ("due_soon", "stale") and isinstance(rem, int) and rem >= 0
                rem_txt = f", D-{rem}" if show_rem else ""
                bits.append(f"{h.get('slug')}={h.get('state')}({h.get('age_days')}일{rem_txt})")
            lines.append("허브: " + " · ".join(bits))
        lines.append(
            f"소견: warn {details['findings_warn']} · error {details['findings_error']}"
            + (f" · 규칙 {', '.join(warn_rules)}" if warn_rules else "")
        )

    if rc != 0:
        parts = [f"종료 코드 {rc}"]
        if isinstance(payload, dict) and payload.get("ok") is False:
            parts.append("ok=false")
        elif stderr.strip():
            parts.append(_first_line(stderr))
        return STATUS_FAIL, " · ".join(parts), details, lines
    if payload is None:
        details["json_parsed"] = False
        return STATUS_PASS, "종료 코드 0 (JSON 출력 없음 — 종료 코드로만 판정)", details, lines
    if not isinstance(payload, dict):
        return STATUS_PASS, "종료 코드 0 (JSON 객체 아님 — 종료 코드로만 판정)", details, lines
    if payload.get("ok") is False:
        return STATUS_FAIL, "ok=false — 신선도 점검 실패", details, lines

    hubs = details.get("hubs") or []
    stale = [h["slug"] for h in hubs if h.get("state") == "stale"]
    due = [f"{h['slug']}(D-{h.get('remaining_days')})" if isinstance(h.get("remaining_days"), int) else str(h.get("slug")) for h in hubs if h.get("state") == "due_soon"]
    unknown = [str(h.get("state")) for h in hubs if h.get("state") not in ("fresh", "due_soon", "stale")]
    problems: list[str] = []
    if stale:
        problems.append("stale(14일 경과): " + ", ".join(str(s) for s in stale))
    if due:
        problems.append("경계 임박: " + ", ".join(due))
    if unknown:
        problems.append("알 수 없는 상태: " + ", ".join(unknown))
    if details.get("findings_error"):
        problems.append(f"error 소견 {details['findings_error']}건")
    if not problems and details.get("findings_warn"):
        problems.append(f"경고 소견 {details['findings_warn']}건")
    if problems:
        return STATUS_WARN, " · ".join(problems) + " — 배포 전 신선도 확인/갱신 권장", details, lines
    slugs = ", ".join(str(h.get("slug")) for h in hubs) or "허브 정보 없음"
    return STATUS_PASS, f"3대 허브 모두 fresh ({slugs})", details, lines


def _evaluate_seo(rc: int, payload: Any, stdout: str, stderr: str) -> tuple[str, str, dict, list[str]]:
    details: dict[str, Any] = {}
    lines: list[str] = []
    summary: dict[str, Any] = {}
    if isinstance(payload, dict):
        summary = payload.get("summary") or {}
        pages = payload.get("pages") or {}
        findings = payload.get("findings") or []
        details.update({
            "summary": {k: summary.get(k) for k in ("status", "errors", "warnings", "infos", "min_html_pages", "strict") if k in summary},
            "pages": {k: pages.get(k) for k in ("total_html", "audited", "indexable", "noindex") if k in pages},
            "warn_rules": sorted({str(f.get("rule")) for f in findings if isinstance(f, dict) and f.get("level") == "warn"}),
            "error_rules": sorted({str(f.get("rule")) for f in findings if isinstance(f, dict) and f.get("level") == "error"}),
        })
        lines.append(
            f"페이지: 색인 가능 {pages.get('indexable', '?')}/{pages.get('total_html', '?')} (감사 {pages.get('audited', '?')})"
        )
        lines.append(
            f"오류 {summary.get('errors', '?')} · 경고 {summary.get('warnings', '?')} · 정보 {summary.get('infos', '?')}"
            + (f" · 경고 규칙 {', '.join(details['warn_rules'])}" if details["warn_rules"] else "")
        )

    if rc != 0:
        parts = [f"종료 코드 {rc}"]
        if summary:
            parts.append(f"오류 {summary.get('errors', '?')}건 · 경고 {summary.get('warnings', '?')}건")
            if details.get("error_rules"):
                parts.append(f"오류 규칙 {', '.join(details['error_rules'])}")
        else:
            line = _first_line(stderr or stdout)
            if line:
                parts.append(line)
        return STATUS_FAIL, " · ".join(parts), details, lines
    if payload is None:
        details["json_parsed"] = False
        return STATUS_PASS, "종료 코드 0 (JSON 출력 없음 — 종료 코드로만 판정)", details, lines
    if not isinstance(payload, dict):
        return STATUS_PASS, "종료 코드 0 (JSON 객체 아님 — 종료 코드로만 판정)", details, lines

    errors = summary.get("errors") or 0
    warnings = summary.get("warnings") or 0
    status_raw = str(summary.get("status") or "").lower()
    if errors > 0 or status_raw in ("error", "fail", "failed"):
        return STATUS_FAIL, f"오류 {errors}건 · 경고 {warnings}건" + (f" — 오류 규칙 {', '.join(details.get('error_rules') or [])}" if details.get("error_rules") else ""), details, lines
    if warnings > 0 or status_raw == "warn":
        return STATUS_WARN, f"경고 {warnings}건 · 오류 0 — " + (f"규칙 {', '.join(details.get('warn_rules') or [])}" if details.get("warn_rules") else "경고 존재"), details, lines
    return STATUS_PASS, f"오류 0 · 경고 0 — 페이지 {details.get('pages', {}).get('indexable', '?')} 색인 가능", details, lines


def _evaluate_gacha(rc: int, payload: Any, stdout: str, stderr: str) -> tuple[str, str, dict, list[str]]:
    details: dict[str, Any] = {}
    lines: list[str] = []
    if isinstance(payload, dict):
        summary = payload.get("summary") or {}
        overall = payload.get("overall")
        details.update({
            "overall": overall,
            "summary": {k: summary.get(k) for k in ("total", "pass", "fail", "unverified", "calculators") if k in summary},
        })
        lines.append(
            f"overall {overall} · PASS {summary.get('pass', '?')} · UNVERIFIED {summary.get('unverified', '?')}"
            f" · FAIL {summary.get('fail', '?')} · 계산기 {summary.get('calculators', '?')}종"
        )
    if rc != 0:
        parts = [f"종료 코드 {rc}"]
        if isinstance(payload, dict):
            summary = payload.get("summary") or {}
            parts.append(f"FAIL {summary.get('fail', '?')}건 · PASS {summary.get('pass', '?')} · UNVERIFIED {summary.get('unverified', '?')}")
        else:
            line = _first_line(stderr or stdout)
            if line:
                parts.append(line)
        return STATUS_FAIL, " · ".join(parts), details, lines
    if payload is None:
        details["json_parsed"] = False
        return STATUS_PASS, "종료 코드 0 (JSON 출력 없음 — 종료 코드로만 판정)", details, lines
    if not isinstance(payload, dict):
        return STATUS_PASS, "종료 코드 0 (JSON 객체 아님 — 종료 코드로만 판정)", details, lines

    summary = payload.get("summary") or {}
    overall = str(payload.get("overall") or "")
    fail_n = summary.get("fail") or 0
    unv = summary.get("unverified") or 0
    if overall == "FAIL" or fail_n > 0:
        return STATUS_FAIL, f"FAIL {fail_n}건 — 불변식 위반", details, lines
    if overall == "PASS_WITH_UNVERIFIED" or unv > 0:
        return STATUS_WARN, f"PASS {summary.get('pass', '?')} · UNVERIFIED {unv} · FAIL 0 — 미검증 항목 존재(실패 아님)", details, lines
    return STATUS_PASS, f"6대 계산기 PASS {summary.get('pass', '?')} · FAIL 0", details, lines


def _evaluate_overlay(rc: int, payload: Any, stdout: str, stderr: str, root: Path) -> tuple[str, str, dict, list[str]]:
    details: dict[str, Any] = {}
    lines: list[str] = []
    games: list[dict[str, Any]] = []
    problems: list[str] = []
    root_prefix = str(root).rstrip("/") + "/"

    def _clean(text: str) -> str:
        return str(text).replace(root_prefix, "")

    if isinstance(payload, dict):
        check = payload.get("check")
        raw_problems = payload.get("problems") or []
        problems = [_clean(p) for p in raw_problems if isinstance(p, str)]
        for g in payload.get("games") or []:
            if isinstance(g, dict):
                games.append({
                    "slug": g.get("slug"),
                    "raw_bytes": g.get("raw_bytes"),
                    "gzip_bytes": g.get("gzip_bytes"),
                    "under_limit": g.get("under_limit"),
                })
        details.update({
            "check": check,
            "max_bytes": payload.get("max_bytes"),
            "games": games,
            "problems": problems[:10],
            "problems_count": len(problems),
        })
        if games:
            bits = []
            for g in games:
                bits.append(f"{g['slug']} {g.get('raw_bytes')}B/gzip {g.get('gzip_bytes')}B")
            lines.append("번들 크기: " + " · ".join(bits) + f" (한도 {payload.get('max_bytes', 51200):,}B, 전부 < 50KB)")
        if problems:
            lines.append("소견: " + _short_list(problems, 2))

    if rc != 0:
        if problems:
            reason = f"종료 코드 {rc} · 번들 불일치 {len(problems)}건 — {_short_list(problems, 2)}"
        else:
            line = _first_line(stderr or stdout)
            reason = f"종료 코드 {rc}" + (f" — {_clean(line)}" if line else "")
        return STATUS_FAIL, reason, details, lines
    if isinstance(payload, dict):
        if payload.get("check") == "mismatch" or problems:
            return STATUS_FAIL, f"번들 불일치 {len(problems)}건 — {_short_list(problems, 2)}", details, lines
        over = [str(g.get("slug")) for g in games if g.get("under_limit") is False]
        if over:
            return STATUS_FAIL, "50KB 한도 초과: " + ", ".join(over), details, lines
        if games:
            max_raw = max((g.get("raw_bytes") or 0) for g in games)
            max_gz = max((g.get("gzip_bytes") or 0) for g in games)
            return STATUS_PASS, f"번들 최신 · {len(games)}종 모두 < 50KB (최대 raw {max_raw:,}B · gzip {max_gz:,}B)", details, lines
    line = _first_line(stdout)
    if line:
        details["output"] = _clean(line)[:200]
        lines.append("출력: " + details["output"])
    return STATUS_PASS, "종료 코드 0 — 번들 검증 통과", details, lines


# --------------------------------------------------------------------------- #
# 게이트 1건 실행
# --------------------------------------------------------------------------- #
def _gate_args(spec: GateSpec, env_file: Path | None) -> list[str]:
    args = list(spec.args)
    if spec.id == "vercel_env" and env_file is not None:
        args.extend(["--actual", str(env_file)])
    return args


def run_gate(spec: GateSpec, root: Path, timeout_s: float, *, env_file: Path | None = None,
             guard: dict[str, Any] | None = None, env_source: str = "process-env") -> dict[str, Any]:
    script_rel, _, search_notes = locate_script(root, spec.candidates)
    result: dict[str, Any] = {
        "key": spec.key,
        "id": spec.id,
        "title": spec.title,
        "goal": spec.goal,
        "status": None,
        "script": script_rel,
        "candidates": list(spec.candidates),
        "cmd": None,
        "exit_code": None,
        "timed_out": False,
        "duration_s": 0.0,
        "reason": "",
        "pr_hint": spec.pr_hint,
        "details": {},
        "detail_lines": [],
        "output_tail": "",
    }
    if spec.id == "vercel_env" and guard is not None:
        result["details"]["guard"] = guard
        result["details"]["env_source"] = env_source

    if script_rel is None:
        result["status"] = STATUS_NOT_PRESENT
        result["cmd"] = [spec.candidates[0], *spec.args]
        result["reason"] = "스크립트 없음(아직 병합 전 — 가짜 통과 없이 not_present): " + " · ".join(spec.candidates)
        result["details"]["searched"] = list(spec.candidates)
        result["details"]["search_notes"] = search_notes
        if spec.id == "supabase_migration":
            migrations = list_migrations(root)
            result["details"]["migrations_on_disk"] = migrations
            result["details"]["rls_audit"] = {
                "script": None, "status": STATUS_NOT_PRESENT,
                "reason": "게이트 스크립트 없음으로 RLS 보조 감사 미실행",
            }
            result["detail_lines"] = [
                f"마이그레이션 파일(nextjs-app/supabase/migrations): {', '.join(migrations) if migrations else '없음'}",
            ]
        if spec.id == "vercel_env" and guard is not None:
            gparts = []
            for name in GUARD_FALSE_VARS:
                item = (guard.get("vars") or {}).get(name) or {}
                gparts.append(f"{name}={item.get('state', 'unknown')}")
            result["detail_lines"] = ["운영 가드: " + " · ".join(gparts) + f" (출처 {env_source})"]
        return result

    args = _gate_args(spec, env_file)
    result["cmd"] = [script_rel, *args]
    actual_cmd = [sys.executable, str(root / script_rel), *args]
    started = time.monotonic()
    try:
        proc = subprocess.run(
            actual_cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired as exc:
        result["duration_s"] = round(time.monotonic() - started, 2)
        result["timed_out"] = True
        out = _to_text(exc.stdout)
        err = _to_text(exc.stderr)
        result["status"] = STATUS_FAIL
        result["reason"] = f"타임아웃 {timeout_s:g}초 초과 — 중단(게이트 FAIL 처리)"
        result["output_tail"] = _tail(out + ("\n" + err if err else ""))
        return result
    except OSError as exc:
        result["duration_s"] = round(time.monotonic() - started, 2)
        result["status"] = STATUS_FAIL
        result["reason"] = f"실행 오류: {exc}"
        return result

    result["duration_s"] = round(time.monotonic() - started, 2)
    result["exit_code"] = proc.returncode
    stdout, stderr = proc.stdout or "", proc.stderr or ""
    result["output_tail"] = _tail(stdout + ("\n" + stderr if stderr else ""))
    payload = parse_json_output(stdout)
    rc = proc.returncode

    if spec.id == "supabase_migration":
        status, reason, details, lines = _evaluate_supabase(rc, payload, stdout, stderr, root)
        rls = _run_rls_subaudit(root, timeout_s)
        details["rls_audit"] = rls
        lines = lines + list(rls.get("detail_lines") or [])
        if rls.get("status") == STATUS_FAIL:
            status = STATUS_FAIL
            reason = f"{reason} · {rls.get('reason')}"
        elif rls.get("status") == STATUS_WARN and status == STATUS_PASS:
            status = STATUS_WARN
            reason = f"{reason} · {rls.get('reason')}"
    elif spec.id == "vercel_env":
        status, reason, details, lines = _evaluate_vercel(rc, payload, stdout, stderr, guard or evaluate_guard({}, env_source), env_source)
    elif spec.id == "stale_hubs":
        status, reason, details, lines = _evaluate_stale(rc, payload, stdout, stderr)
    elif spec.id == "seo_schema_rich":
        status, reason, details, lines = _evaluate_seo(rc, payload, stdout, stderr)
    elif spec.id == "gacha_math":
        status, reason, details, lines = _evaluate_gacha(rc, payload, stdout, stderr)
    elif spec.id == "overlay_bundle":
        status, reason, details, lines = _evaluate_overlay(rc, payload, stdout, stderr, root)
    else:  # pragma: no cover - 방어
        status = STATUS_PASS if rc == 0 else STATUS_FAIL
        reason = f"종료 코드 {rc}"
        details, lines = {}, []

    result["status"] = status
    result["reason"] = reason
    result["details"].update(details)
    result["detail_lines"] = lines
    return result


# --------------------------------------------------------------------------- #
# 리포트 조립 · 렌더링
# --------------------------------------------------------------------------- #
def build_report(root: Path, *, require_all: bool = False, timeout_s: float = DEFAULT_TIMEOUT_S,
                 env_file: Path | None = None, env_source: str = "process-env",
                 guard_values: dict[str, str] | None = None) -> dict[str, Any]:
    guard = evaluate_guard(guard_values if guard_values is not None else {}, env_source)
    gates = [
        run_gate(spec, root, timeout_s, env_file=env_file, guard=guard, env_source=env_source)
        for spec in GATES
    ]
    counts = {STATUS_PASS: 0, STATUS_WARN: 0, STATUS_FAIL: 0, STATUS_NOT_PRESENT: 0}
    for g in gates:
        counts[g["status"]] = counts.get(g["status"], 0) + 1

    blocked = counts[STATUS_FAIL] > 0 or (require_all and counts[STATUS_NOT_PRESENT] > 0)
    if blocked:
        decision, exit_code = DECISION_NO_GO, EXIT_BLOCKED
    elif counts[STATUS_NOT_PRESENT] > 0:
        decision, exit_code = DECISION_GO_PARTIAL, EXIT_OK
    else:
        decision, exit_code = DECISION_GO, EXIT_OK

    report: dict[str, Any] = {
        "schema": SCHEMA,
        "task": TASK_ID,
        "version": VERSION,
        "generated_at": _now_iso(),
        "git": _git_info(root),
        "options": {
            "require_all": bool(require_all),
            "timeout_s": timeout_s,
            "env_file": str(env_file) if env_file is not None else None,
        },
        "decision": decision,
        "exit_code": exit_code,
        "counts": {
            "total": len(gates),
            "pass": counts[STATUS_PASS],
            "warn": counts[STATUS_WARN],
            "fail": counts[STATUS_FAIL],
            "not_present": counts[STATUS_NOT_PRESENT],
        },
        "summary_line": (
            f"PASS {counts[STATUS_PASS]} · WARN {counts[STATUS_WARN]} · FAIL {counts[STATUS_FAIL]}"
            f" · NOT_PRESENT {counts[STATUS_NOT_PRESENT]} / {len(gates)} → {decision} (exit {exit_code})"
        ),
        "gates": gates,
    }
    return report


def render_text(report: dict[str, Any]) -> str:
    c = report["counts"]
    lines: list[str] = []
    lines.append(
        f"[{TASK_ID} 프로덕션 런칭 직전 프리플라이트] {report['decision']} (exit {report['exit_code']}) — "
        f"PASS {c['pass']} · WARN {c['warn']} · FAIL {c['fail']} · NOT_PRESENT {c['not_present']} / {c['total']}"
    )
    git = report.get("git") or {}
    lines.append(f"  생성 {report['generated_at']} · HEAD {git.get('head') or '-'} · branch {git.get('branch') or '-'}")
    opts = report["options"]
    lines.append(
        f"  옵션 require_all={str(opts['require_all']).lower()} · timeout {opts['timeout_s']:g}s"
        + (f" · env_file {opts['env_file']}" if opts.get("env_file") else "")
    )
    lines.append("")
    for g in report["gates"]:
        label = STATUS_LABEL.get(g["status"], str(g["status"]))
        mark = STATUS_ICON.get(g["status"], "·")
        lines.append(f"{mark} [{label:<11}] {g['key']}. {g['title']}")
        lines.append(f"    사유: {g['reason']}")
        for dl in g.get("detail_lines") or []:
            lines.append(f"    · {dl}")
        if g.get("script"):
            ec = g.get("exit_code")
            ec_txt = f"exit {ec}" if ec is not None else ("timeout" if g.get("timed_out") else "exit -")
            lines.append(f"    · script: {g['script']} ({ec_txt}, {g.get('duration_s', 0):g}s)")
    lines.append("")
    lines.append("종료 코드: 0 = GO/GO_PARTIAL · 1 = NO-GO(FAIL 1건 이상 또는 --require-all 에서 not_present) · 2 = 사용 오류")
    return "\n".join(lines)


def _md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    c = report["counts"]
    git = report.get("git") or {}
    opts = report["options"]
    lines: list[str] = []
    lines.append("# NEXA 프로덕션 런칭 직전 프리플라이트 (179-A) — 마크다운 체크리스트")
    lines.append("")
    lines.append(f"- 생성: {report['generated_at']}")
    lines.append(f"- 기준: HEAD `{git.get('head') or '-'}` · 브랜치 `{git.get('branch') or '-'}`")
    lines.append(
        f"- 판정: **{report['decision']}** (exit {report['exit_code']}) — "
        f"PASS {c['pass']} · WARN {c['warn']} · FAIL {c['fail']} · NOT_PRESENT {c['not_present']} / 총 {c['total']}"
    )
    lines.append(
        f"- 옵션: `--require-all` {'on' if opts['require_all'] else 'off'} · timeout {opts['timeout_s']:g}s"
        + (f" · env file `{opts['env_file']}`" if opts.get("env_file") else " · env 출처 process-env")
    )
    lines.append("")
    lines.append("## 체크리스트")
    lines.append("")
    for g in report["gates"]:
        label = STATUS_LABEL.get(g["status"], str(g["status"]))
        box = "x" if g["status"] == STATUS_PASS else " "
        num = "①②③④⑤⑥"[g["key"] - 1] if 1 <= g["key"] <= 6 else str(g["key"])
        lines.append(f"- [{box}] {num} **{g['title']}** — `{label}`")
        lines.append(f"  - 사유: {g['reason']}")
        for dl in g.get("detail_lines") or []:
            lines.append(f"  - {dl}")
        if g.get("script"):
            ec = g.get("exit_code")
            ec_txt = f"exit {ec}" if ec is not None else ("timeout" if g.get("timed_out") else "exit -")
            lines.append(f"  - 실행: `{' '.join(str(x) for x in (g.get('cmd') or [g['script']]))}` · {ec_txt} · {g.get('duration_s', 0):g}s")
        else:
            lines.append(f"  - 스크립트: 없음 — 병합 경로: {g['pr_hint']}")
    lines.append("")
    lines.append("## 요약표")
    lines.append("")
    lines.append("| # | 게이트 | 상태 | 스크립트 | exit | 시간(s) | 요약 |")
    lines.append("|---:|---|---|---|---:|---:|---|")
    for g in report["gates"]:
        ec = g.get("exit_code")
        ec_txt = str(ec) if ec is not None else ("timeout" if g.get("timed_out") else "-")
        lines.append(
            f"| {g['key']} | {_md_escape(g['title'])} | {STATUS_LABEL.get(g['status'], g['status'])} | "
            f"{('`' + g['script'] + '`') if g.get('script') else '—'} | {ec_txt} | {g.get('duration_s', 0):g} | "
            f"{_md_escape(g['reason'])[:160]}{'…' if len(g['reason']) > 160 else ''} |"
        )
    lines.append("")
    lines.append("## 종료 코드 규칙")
    lines.append("")
    lines.append("- `0` — GO / GO_PARTIAL: FAIL 0건이고 `--require-all` 일 때 not_present 도 0건 (WARN 은 통과)")
    lines.append("- `1` — NO-GO: FAIL 1건 이상, 또는 `--require-all` 에서 `not_present` 1건 이상")
    lines.append("- `2` — 사용 오류: 잘못된 인자 · env 파일 없음 · 출력 파일 쓰기 실패")
    lines.append("")
    lines.append("> 이 체크리스트는 `scripts/prelaunch_preflight_final.py` 가 실제 실행 결과로만 생성한 것이다. "
                 "스크립트가 없는 게이트는 `NOT_PRESENT` 로 표기되며 가짜 통과(PASS)로 바뀌지 않는다.")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _positive_seconds(text: str) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"숫자가 아닙니다: {text!r}") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("0 보다 커야 합니다")
    return value


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="prelaunch_preflight_final.py",
        description=f"[{TASK_ID}] NEXA 프로덕션 런칭 직전 원샷 프리플라이트 — 6개 핵심 게이트 오케스트레이션",
    )
    ap.add_argument("--json", action="store_true", help="요약 JSON 을 stdout 으로 출력")
    ap.add_argument("--markdown", action="store_true", help="마크다운 체크리스트를 stdout 으로 출력")
    ap.add_argument("--out", type=Path, default=None,
                    help="출력 파일 경로. --json/--markdown 하나면 같은 내용을 저장, 둘 다면 JSON=stdout · 마크다운=--out 파일")
    ap.add_argument("--require-all", action="store_true",
                    help="not_present 게이트가 1건이라도 있으면 exit 1 (런칭 직전 엄격 모드)")
    ap.add_argument("--timeout", type=_positive_seconds, default=DEFAULT_TIMEOUT_S,
                    help=f"게이트 1건당 타임아웃(초). 기본 {DEFAULT_TIMEOUT_S:g}")
    ap.add_argument("--env-file", type=Path, default=None,
                    help="check_vercel_env.py --actual 로 넘길 env 파일(예: vercel env pull 결과). 가드 2종도 이 파일에서 읽는다")
    ap.add_argument("--root", type=Path, default=None,
                    help="저장소 루트(기본: 이 스크립트의 상위 디렉터리). 격리 워크트리·테스트용")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    root = (args.root or Path(__file__).resolve().parent.parent).resolve()
    if not root.is_dir():
        print(f"[{TASK_ID}] ERROR — 저장소 루트가 없습니다: {root}", file=sys.stderr)
        return EXIT_USAGE

    if args.json and args.markdown and args.out is None:
        print(f"[{TASK_ID}] ERROR — --json 과 --markdown 을 함께 쓰려면 --out PATH 로 마크다운 파일을 지정하세요", file=sys.stderr)
        return EXIT_USAGE

    env_file: Path | None = None
    env_values: dict[str, str] = {}
    env_source = "process-env"
    if args.env_file is not None:
        env_file = args.env_file if args.env_file.is_absolute() else (Path.cwd() / args.env_file)
        env_file = env_file.resolve()
        if not env_file.is_file():
            print(f"[{TASK_ID}] ERROR — env 파일이 없습니다: {args.env_file}", file=sys.stderr)
            return EXIT_USAGE
        env_values = parse_env_file(env_file)
        env_source = str(args.env_file)
    else:
        env_values = dict(os.environ)

    # 마스킹 대상: 프로세스 환경 + env 파일의 민감 이름 값
    secrets = collect_secret_values(dict(os.environ))
    if env_file is not None:
        secrets = sorted(set(secrets) | set(collect_secret_values(env_values)), key=len, reverse=True)

    report = build_report(
        root,
        require_all=args.require_all,
        timeout_s=args.timeout,
        env_file=env_file,
        env_source=env_source,
        guard_values=env_values,
    )
    report = mask_object(report, secrets)

    json_text = json.dumps(report, ensure_ascii=False, indent=2)
    md_text = render_markdown(report)
    text_text = render_text(report)

    exit_code = int(report["exit_code"])

    # 출력 결정: --json/--markdown 없음 → 텍스트
    if args.json and args.markdown:
        stdout_text = json_text
        out_text: str | None = md_text
        out_suffix = ".md"
    elif args.json:
        stdout_text = json_text
        out_text = json_text
        out_suffix = ".json"
    elif args.markdown:
        stdout_text = md_text
        out_text = md_text
        out_suffix = ".md"
    else:
        stdout_text = text_text
        out_text = text_text
        out_suffix = ".txt"
        if args.out is not None:
            name = args.out.name.lower()
            if name.endswith(".json"):
                out_text, out_suffix = json_text, ".json"
            elif name.endswith(".md") or name.endswith(".markdown"):
                out_text, out_suffix = md_text, ".md"

    if args.out is not None:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(out_text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"[{TASK_ID}] ERROR — 출력 파일을 쓰지 못했습니다: {args.out} ({exc})", file=sys.stderr)
            return EXIT_USAGE

    sys.stdout.write(stdout_text + "\n")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
