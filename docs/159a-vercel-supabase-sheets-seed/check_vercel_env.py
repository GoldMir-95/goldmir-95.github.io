#!/usr/bin/env python3
"""159-A — Vercel 환경변수 사전 체커 (nextjs-app/.env.example 기반).

값은 절대 출력하지 않는다 — **키 이름과 상태(set / missing / empty / placeholder)만** 보고한다.
비밀값이 터미널·로그·PR 본문에 남지 않도록 오류 메시지에도 줄 번호만 쓰고 줄 내용은 쓰지 않는다.

    # 프로세스 환경(예: `vercel env pull .env.vercel && set -a; . ./.env.vercel; set +a`) 점검
    python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py

    # 파일 점검 (Vercel 에 붙여넣기 전 로컬 .env.local 초안 등)
    python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py --actual .env.local

    python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py --actual .env.local --json

분류 근거
  · 이름·섹션·기본값 설명: `nextjs-app/.env.example` (단일 출처 — 이 파일에 없는 이름은 미분류 경고).
  · 필수/선택 표: docs/150a-launch-runbook.md §4.2 환경변수 매트릭스(Production 기준).
      - 필수: NEXA_MISSIONS_SHEET_ID · NEXT_PUBLIC_SUPABASE_URL · NEXT_PUBLIC_SUPABASE_ANON_KEY ·
              SUPABASE_SERVICE_ROLE_KEY · Google 서비스 계정 자격(아래 택1)
      - Google 자격(택1): {GOOGLE_SERVICE_ACCOUNT_EMAIL + GOOGLE_PRIVATE_KEY} 쌍 또는
              GOOGLE_APPLICATION_CREDENTIALS 파일 경로 하나.
      - 선택: 나머지(기본값이 있거나 기능을 켤 때만 — ANANTA 시트 ID, Auth JWT, 오버레이 웹훅,
              NEXT_PUBLIC_SITE_URL, 캐시/타임아웃, 탭/범위).
  · `NEXT_PUBLIC_` 접두는 브라우저 번들에 그대로 노출된다 — `NEXT_PUBLIC_*` 이름에
    SECRET · SERVICE_ROLE · PRIVATE_KEY · PASSWORD · TOKEN 이 들어가면 오류로 차단한다.

종료 코드: 0 = 필수 충족(경고만 있으면 통과), 1 = 필수 누락·위험 키 등 오류,
           2 = 입력/사용 오류(예시·실제 파일 없음, 형식 오류).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_EXAMPLE = ROOT / "nextjs-app" / ".env.example"
PROFILE = "launch"

SECTION_RE = re.compile(r"^#\s*[─-]{2,}\s*(.*?)\s*[─-]{2,}\s*$")
ASSIGN_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$")
KEY_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PLACEHOLDER_RE = re.compile(
    r"^(<[^>]*>|\$\{[^}]*\}|\$\([^)]*\)|your[-_ ].*|changeme|change[-_ ]me|todo|tbd|xxx+|placeholder|example|비밀값|값|여기에.*)$",
    re.IGNORECASE,
)
DANGEROUS_PUBLIC_RE = re.compile(r"^NEXT_PUBLIC_.*(SECRET|SERVICE_ROLE|PRIVATE_KEY|PASSWORD|TOKEN|ANON_SERVICE)", re.IGNORECASE)

# (키 → tier, 그룹, 비고). tier: required | credential | optional
# 근거: docs/150a-launch-runbook.md §4.2 표 + nextjs-app/.env.example 주석.
KEY_CLASSIFICATION: dict[str, tuple[str, str, str]] = {
    # ── Google Sheets (서버 전용)
    "GOOGLE_SERVICE_ACCOUNT_EMAIL": ("credential", "Google Sheets", "서비스 계정 자격 쌍(EMAIL+PRIVATE_KEY) 앞부분"),
    "GOOGLE_PRIVATE_KEY": ("credential", "Google Sheets", "서비스 계정 자격 쌍 뒷부분 — Vercel 에선 \\n 이스케이프"),
    "GOOGLE_APPLICATION_CREDENTIALS": ("credential", "Google Sheets", "키 JSON 파일 경로 — 이메일·개인키 쌍 대신 하나만"),
    "NEXA_MISSIONS_SHEET_ID": ("required", "Google Sheets", "실버 팰리스 missions 시트 ID"),
    "NEXA_MISSIONS_SHEET_TAB": ("optional", "Google Sheets", "기본값 missions"),
    "NEXA_MISSIONS_SHEET_RANGE": ("optional", "Google Sheets", "기본값 missions!A1:M — 확장 3열 K:M 포함"),
    "NEXA_ANANTA_SHEET_ID": ("optional", "Google Sheets", "ANANTA 시트를 공개할 때 필수 — 기본값 없음"),
    "NEXA_ANANTA_SHEET_TAB": ("optional", "Google Sheets", "기본값 ananta_missions"),
    "NEXA_ANANTA_SHEET_RANGE": ("optional", "Google Sheets", "기본값 ananta_missions!A1:R — 확장 8열 K:R 포함"),
    "NEXA_SHEET_CACHE_TTL_SECONDS": ("optional", "Google Sheets", "기본값 300초"),
    "NEXA_SHEET_FETCH_TIMEOUT_MS": ("optional", "Google Sheets", "기본값 5000ms"),
    # ── Supabase
    "NEXT_PUBLIC_SUPABASE_URL": ("required", "Supabase", "공개 값(브라우저 노출 허용)"),
    "NEXT_PUBLIC_SUPABASE_ANON_KEY": ("required", "Supabase", "공개 값 — RLS 가 anon 차단"),
    "SUPABASE_SERVICE_ROLE_KEY": ("required", "Supabase", "서버 전용 — NEXT_PUBLIC_ 금지"),
    "SUPABASE_JWT_SECRET": ("optional", "Supabase", "Auth JWT HS256 검증 — JWKS 와 둘 중 하나"),
    "SUPABASE_AUTH_JWKS_URL": ("optional", "Supabase", "RS256/ES256 JWKS — 비우면 Supabase URL 기준 자동"),
    # ── 오버레이 웹훅
    "NEXA_OVERLAY_WEBHOOK_SECRET": ("optional", "오버레이 웹훅", "오버레이 웹훅을 켤 때만 — 서버 전용 HMAC 비밀"),
    # ── 사이트
    "NEXT_PUBLIC_SITE_URL": ("optional", "사이트", "공개 값 — 비우면 https://goldmir-95.github.io"),
}

TIER_LABEL = {"required": "필수", "credential": "자격(택1)", "optional": "선택"}


@dataclass
class ExampleKey:
    name: str
    section: str
    line: int
    comment: str = ""


@dataclass
class EnvExample:
    keys: list[ExampleKey] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def parse_env_example(text: str) -> EnvExample:
    """`.env.example` — 이름·섹션·직전 설명 주석만 읽는다(값은 비어 있다고 가정)."""
    out = EnvExample()
    section = ""
    pending_comments: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            m = SECTION_RE.match(line)
            if m:
                section = m.group(1).strip()
                pending_comments = []
            else:
                pending_comments.append(line.lstrip("#").strip())
            continue
        m = ASSIGN_RE.match(line)
        if not m:
            out.errors.append(f".env.example 줄 {lineno}: KEY=VALUE 형식이 아닙니다")
            continue
        name = m.group(1)
        if name in {k.name for k in out.keys}:
            out.errors.append(f".env.example 줄 {lineno}: 키 중복 {name}")
            continue
        out.keys.append(ExampleKey(name=name, section=section or "(공통)", line=lineno, comment=" / ".join(pending_comments[-2:])))
        pending_comments = []
    if not out.keys:
        out.errors.append(".env.example 에서 환경변수 이름을 하나도 찾지 못했습니다")
    return out


@dataclass
class ActualEnv:
    values: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source: str = ""


def _unquote(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_env_file(text: str, path_label: str) -> ActualEnv:
    """실제 env 파일 — 값은 메모리에만 두고 출력하지 않는다. 형식 오류는 줄 번호만 남긴다."""
    out = ActualEnv(source=f"env-file:{path_label}")
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = ASSIGN_RE.match(line)
        if not m:
            out.errors.append(f"줄 {lineno}: KEY=VALUE 형식이 아닙니다(줄 내용은 표시하지 않음)")
            continue
        name, raw_value = m.group(1), m.group(2)
        if not KEY_NAME_RE.match(name):
            out.errors.append(f"줄 {lineno}: 환경변수 이름 형식 오류")
            continue
        if name in seen:
            out.warnings.append(f"키 중복: {name} (줄 {lineno} — 마지막 값 사용)")
        seen.add(name)
        out.values[name] = _unquote(raw_value)
    return out


def read_actual_from_process(environ: dict[str, str] | os._Environ[str]) -> ActualEnv:
    return ActualEnv(values={k: v for k, v in environ.items() if isinstance(v, str)}, source="process-env")


def key_state(value: str | None) -> str:
    if value is None:
        return "missing"
    stripped = value.strip()
    if stripped == "":
        return "empty"
    if PLACEHOLDER_RE.match(stripped):
        return "placeholder"
    return "set"


def is_effective(state: str) -> bool:
    return state == "set"


def evaluate(example: EnvExample, actual: ActualEnv) -> dict:
    errors: list[str] = []
    warnings: list[str] = []

    example_names = [k.name for k in example.keys]
    example_set = set(example_names)

    # .env.example 과 분류표 드리프트
    for name in example_names:
        if name not in KEY_CLASSIFICATION:
            warnings.append(f"미분류 키(.env.example 에 있음 · 분류표에 없음): {name} — 선택으로 간주")
    for name in KEY_CLASSIFICATION:
        if name not in example_set:
            warnings.append(f"분류표에만 있음(.env.example 에 없음): {name}")

    # 위험한 PUBLIC 이름 — 실제 값에 있으면 차단
    for key_name in sorted(actual.values):
        if DANGEROUS_PUBLIC_RE.match(key_name):
            errors.append(
                f"위험: {key_name} — NEXT_PUBLIC_ 접두는 브라우저 번들에 노출됩니다(비밀값 이름을 NEXT_PUBLIC_* 로 두지 마세요)"
            )

    keys_report: list[dict] = []
    for ek in example.keys:
        tier, group, note = KEY_CLASSIFICATION.get(ek.name, ("optional", ek.section or "(미분류)", "미분류 — 선택으로 간주"))
        state = key_state(actual.values.get(ek.name))
        keys_report.append(
            {
                "name": ek.name,
                "tier": tier,
                "group": group,
                "state": state,
                "present": is_effective(state),
                "section": ek.section,
                "note": note,
            }
        )

    by_name = {k["name"]: k for k in keys_report}

    # Google 자격 택1: {EMAIL + PRIVATE_KEY} 쌍 또는 APPLICATION_CREDENTIALS
    cred = by_name.get("GOOGLE_SERVICE_ACCOUNT_EMAIL")
    pkey = by_name.get("GOOGLE_PRIVATE_KEY")
    cred_file = by_name.get("GOOGLE_APPLICATION_CREDENTIALS")
    pair_ok = bool(cred and pkey and cred["present"] and pkey["present"])
    file_ok = bool(cred_file and cred_file["present"])
    partial_pair = bool(cred and pkey and (cred["present"] ^ pkey["present"]))
    if pair_ok:
        credential_method = "service_account_pair"
    elif file_ok:
        credential_method = "application_credentials_file"
    else:
        credential_method = None
    if partial_pair and not file_ok:
        warnings.append("Google 서비스 계정 자격 쌍이 불완전합니다 — GOOGLE_SERVICE_ACCOUNT_EMAIL 과 GOOGLE_PRIVATE_KEY 는 함께 설정해야 합니다")
    if cred and pkey and cred["present"] and pkey["present"]:
        pass
    elif file_ok and (cred or pkey):
        warnings.append("GOOGLE_APPLICATION_CREDENTIALS 와 서비스 계정 쌍이 둘 다 있습니다 — 서비스 계정 쌍이 우선 쓰입니다")

    # 필수 체크
    required_missing: list[str] = []
    for k in keys_report:
        if k["tier"] == "required" and not k["present"]:
            required_missing.append(k["name"])
    if credential_method is None:
        required_missing.insert(0, "Google 서비스 계정 자격(GOOGLE_SERVICE_ACCOUNT_EMAIL + GOOGLE_PRIVATE_KEY 쌍 또는 GOOGLE_APPLICATION_CREDENTIALS)")
    for name in required_missing:
        errors.append(f"필수 누락/미설정: {name}")

    # 값 형식 확인(값은 출력하지 않음)
    pkey_state = key_state(actual.values.get("GOOGLE_PRIVATE_KEY"))
    if pkey_state == "set":
        raw_pk = actual.values.get("GOOGLE_PRIVATE_KEY", "")
        if "BEGIN PRIVATE KEY" not in raw_pk and "\\n" not in raw_pk:
            warnings.append("GOOGLE_PRIVATE_KEY 형식 확인 필요 — PEM(-----BEGIN PRIVATE KEY-----) 또는 Vercel 용 \\n 이스케이프 문자열이어야 합니다")
    url_state = key_state(actual.values.get("NEXT_PUBLIC_SUPABASE_URL"))
    if url_state == "set" and not str(actual.values.get("NEXT_PUBLIC_SUPABASE_URL", "")).strip().lower().startswith("https://"):
        warnings.append("NEXT_PUBLIC_SUPABASE_URL 이 https:// 로 시작하지 않습니다")

    required_total = sum(1 for k in keys_report if k["tier"] == "required") + 1  # + 자격 택1 그룹
    required_set = required_total - len(required_missing)
    optional_keys = [k for k in keys_report if k["tier"] == "optional"]
    optional_set = sum(1 for k in optional_keys if k["present"])

    ok = not errors
    return {
        "ok": ok,
        "profile": PROFILE,
        "actual_source": actual.source,
        "counts": {
            "example_keys": len(example.keys),
            "required_total": required_total,
            "required_set": required_set,
            "required_missing": len(required_missing),
            "optional_total": len(optional_keys),
            "optional_set": optional_set,
            "warnings": len(warnings) + len(actual.warnings),
            "errors": len(errors),
        },
        "credential_method": credential_method,
        "required_missing": required_missing,
        "keys": keys_report,
        "errors": errors + actual.errors,
        "warnings": warnings + actual.warnings + example.errors,
    }


def render_text(result: dict) -> str:
    lines: list[str] = []
    c = result["counts"]
    lines.append(
        f"[159-A Vercel env preflight] profile={result['profile']} · 예시 {c['example_keys']}키 · 값 출처 {result['actual_source']}"
    )
    current_group = None
    for k in result["keys"]:
        if k["group"] != current_group:
            current_group = k["group"]
            lines.append(f"  [{current_group}]")
        mark = "✓" if k["present"] else ("·" if k["tier"] == "optional" else "✗")
        lines.append(f"    {mark} {k['name']:<32} {TIER_LABEL.get(k['tier'], k['tier']):<10} {k['state']:<11} {k['note']}")
    lines.append(
        "  Google 자격(택1): "
        + {
            "service_account_pair": "서비스 계정 쌍(EMAIL+PRIVATE_KEY) 충족",
            "application_credentials_file": "GOOGLE_APPLICATION_CREDENTIALS 파일 경로 충족",
            None: "미충족 — 서비스 계정 쌍 또는 GOOGLE_APPLICATION_CREDENTIALS 중 하나가 있어야 합니다",
        }[result["credential_method"]]
    )
    for w in result["warnings"]:
        lines.append(f"  ! 경고: {w}")
    for e in result["errors"]:
        lines.append(f"  ✗ 오류: {e}")
    lines.append(
        f"요약: 필수 {c['required_set']}/{c['required_total']} 충족 · 선택 {c['optional_set']}/{c['optional_total']} 설정 · "
        f"오류 {c['errors']} · 경고 {c['warnings']} → {'PASS' if result['ok'] else 'FAIL'}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="159-A Vercel 환경변수 사전 체커(.env.example 기반 · 비밀값 미출력)")
    ap.add_argument("--example", type=Path, default=DEFAULT_EXAMPLE, help="이름 단일 출처(기본: nextjs-app/.env.example)")
    ap.add_argument("--actual", type=Path, default=None, help="점검할 env 파일(생략 시 프로세스 환경변수)")
    ap.add_argument("--json", action="store_true", help="기계 판독용 JSON 한 줄 출력")
    ap.add_argument("--strict-warnings", action="store_true", help="경고가 있으면 종료 코드 1")
    args = ap.parse_args(argv)

    if not args.example.exists() or not args.example.is_file():
        print(f"[159-A Vercel env preflight] ERROR — 예시 파일이 없습니다: {args.example}", file=sys.stderr)
        return 2
    try:
        example = parse_env_example(args.example.read_text(encoding="utf-8"))
    except OSError:
        print(f"[159-A Vercel env preflight] ERROR — 예시 파일을 읽지 못했습니다: {args.example}", file=sys.stderr)
        return 2
    if example.errors and not example.keys:
        print("[159-A Vercel env preflight] ERROR — .env.example 형식 오류로 이름을 읽지 못했습니다", file=sys.stderr)
        return 2

    if args.actual is not None:
        if not args.actual.exists() or not args.actual.is_file():
            print(f"[159-A Vercel env preflight] ERROR — 실제 env 파일이 없습니다: {args.actual}", file=sys.stderr)
            return 2
        try:
            actual = parse_env_file(args.actual.read_text(encoding="utf-8"), args.actual.name)
        except OSError:
            print(f"[159-A Vercel env preflight] ERROR — 실제 env 파일을 읽지 못했습니다: {args.actual}", file=sys.stderr)
            return 2
        if actual.errors:
            result = evaluate(example, actual)
            result["ok"] = False
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
            else:
                print(render_text(result))
            return 2
    else:
        actual = read_actual_from_process(os.environ)

    result = evaluate(example, actual)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(render_text(result))
    if not result["ok"]:
        return 1
    if args.strict_warnings and result["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
