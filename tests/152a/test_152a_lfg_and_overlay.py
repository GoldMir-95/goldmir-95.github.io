"""152-A: 실시간 LFG(Supabase Realtime)·매너 점수·pg_cron + Tauri v2 오버레이 + 웹훅 델타 스펙 회귀 테스트.

    python3 -m pytest tests/152a/ -v

검증 범위
---------
1) nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql
   - pglast(PostgreSQL 파서) 구문 파싱(SQL + PL/pgSQL) · 의존 객체(003) 참조
   - lfg_manner_votes 제약(자기 투표 CHECK · 중복 UNIQUE · vote=1) · 가드 트리거 · RPC · 집계 뷰
   - Supabase Realtime 계약(publication supabase_realtime · Broadcast from Database 트리거 ·
     realtime.messages RLS · 페이로드에서 contact_handle/report_count 제외)
   - pg_cron 멱등 등록(가드 · jobid unschedule 후 schedule · */5 * * * * · cleanup_lfg_posts)
   - 기본 거부 RLS · service_role 전용 권한 · security definer 금지
2) scripts/lfg_ops_maintenance.py — self-test · state 계산 · SQL 정적 감사 · 004 뷰와 같은 매너 점수 식
3) overlay-app/desktop/{tauri.conf.json,src-tauri/Cargo.toml,src-tauri/src/main.rs,
   src-tauri/capabilities/default.json,overlay-client-contract.json} — Tauri v2 설정·단축키·포커스 보호·예산
4) overlay-app/api/webhook-delta-spec.json — JSON Schema 2020-12 · 예시 검증 · 변조 거부 ·
   HMAC-SHA256 테스트 벡터 · 멱등 이벤트 ID · 시퀀스/스냅샷 기준 불일치 계약
5) docs/152a-lfg-realtime-and-tauri-overlay.md — 핵심 계약·값·한계 기록

네트워크를 쓰지 않는다(CI 안정). 실제 Supabase/Postgres·Rust 빌드는 실행하지 않는다.
"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SQL_004 = ROOT / "nextjs-app" / "supabase" / "migrations" / "004_lfg_realtime_and_manner.sql"
SQL_003 = ROOT / "nextjs-app" / "supabase" / "migrations" / "003_lfg_and_profiles.sql"
SCRIPT = ROOT / "scripts" / "lfg_ops_maintenance.py"
DESKTOP = ROOT / "overlay-app" / "desktop"
TAURI_CONF = DESKTOP / "tauri.conf.json"
CARGO_TOML = DESKTOP / "src-tauri" / "Cargo.toml"
MAIN_RS = DESKTOP / "src-tauri" / "src" / "main.rs"
BUILD_RS = DESKTOP / "src-tauri" / "build.rs"
CAPABILITIES = DESKTOP / "src-tauri" / "capabilities" / "default.json"
CONTRACT = DESKTOP / "overlay-client-contract.json"
WEBHOOK_SPEC = ROOT / "overlay-app" / "api" / "webhook-delta-spec.json"
DOCS = ROOT / "docs" / "152a-lfg-realtime-and-tauri-overlay.md"
PATCH_FEED_SPEC_146A = ROOT / "overlay-app" / "api" / "patch-feed-spec.json"

GAME_SLUGS = (
    "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
    "wuwa", "genshin", "starrail", "maplestory", "sts2",
)
OVERLAY_GAMES = ["tft", "lol", "silver-palace"]
ETAG_RE = re.compile(r'^"sha256-[0-9a-f]{64}"$')
CHECKSUM_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
MAX_RESPONSE_BYTES = 51200
CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300"
BINARY_MAX = 15 * 1024 * 1024
MEMORY_MAX = 80 * 1024 * 1024


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def read(path: Path) -> str:
    assert path.exists(), f"파일 없음: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def strip_sql_comments(sql: str) -> str:
    return "\n".join(re.sub(r"--.*$", "", line) for line in sql.splitlines())


def strip_rust_comments(src: str) -> str:
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return "\n".join(re.sub(r"//.*$", "", line) for line in src.splitlines())


def function_body(sql: str, name: str) -> str:
    m = re.search(
        rf"create\s+or\s+replace\s+function\s+public\.{re.escape(name)}\s*\(.*?\)(.*?)\$\$(.*?)\$\$",
        sql, re.S | re.I,
    )
    return m.group(2) if m else ""


def canonical_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _is_type(value, t: str) -> bool:
    if t == "null":
        return value is None
    if t == "boolean":
        return isinstance(value, bool)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "string":
        return isinstance(value, str)
    if t == "array":
        return isinstance(value, list)
    if t == "object":
        return isinstance(value, dict)
    raise AssertionError(f"지원하지 않는 type: {t}")


DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


def validate_schema(instance, schema, root=None, path="$") -> list[str]:
    """jsonschema 라이브러리 없이 2020-12 스펙의 제약을 그대로 검사하는 최소 검증기.

    지원: $ref(로컬 #/$defs)·type(단일/배열)·const·enum·pattern·minLength·maxLength·
          minimum·maximum·required·properties·additionalProperties(false)·items·minItems·maxItems·
          format(date-time).
    """
    if root is None:
        root = schema
    errors: list[str] = []

    if "$ref" in schema:
        ref = schema["$ref"]
        assert ref.startswith("#/"), f"로컬 $ref 만 지원: {ref}"
        target = root
        for part in ref[2:].split("/"):
            target = target[part]
        errors += validate_schema(instance, target, root, path)

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, t) for t in types):
            return errors + [f"{path}: type {types} 기대, 실제 {type(instance).__name__} ({instance!r})"]

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: const {schema['const']!r} 기대, 실제 {instance!r}")
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: enum {schema['enum']!r} 밖 — {instance!r}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: 길이 {len(instance)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: 길이 {len(instance)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], instance) is None:
            errors.append(f"{path}: pattern {schema['pattern']} 불일치 — {instance!r}")
        if schema.get("format") == "date-time" and not DATETIME_RE.match(instance):
            errors.append(f"{path}: date-time 형식 아님 — {instance!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")

    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                errors.append(f"{path}: 필수 필드 누락 {key}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in instance:
                if key not in props:
                    errors.append(f"{path}: 허용되지 않은 필드 {key}")
        for key, value in instance.items():
            if key in props:
                errors += validate_schema(value, props[key], root, f"{path}.{key}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: 항목 {len(instance)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: 항목 {len(instance)} > maxItems {schema['maxItems']}")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors += validate_schema(item, schema["items"], root, f"{path}[{i}]")

    return errors


@pytest.fixture(scope="module")
def sql_raw() -> str:
    return read(SQL_004)


@pytest.fixture(scope="module")
def sql_code(sql_raw: str) -> str:
    return strip_sql_comments(sql_raw)


@pytest.fixture(scope="module")
def sql_low(sql_code: str) -> str:
    return sql_code.lower()


@pytest.fixture(scope="module")
def contract() -> dict:
    return json.loads(read(CONTRACT))


@pytest.fixture(scope="module")
def tauri() -> dict:
    return json.loads(read(TAURI_CONF))


@pytest.fixture(scope="module")
def webhook_spec() -> dict:
    return json.loads(read(WEBHOOK_SPEC))


def load_maintenance_module():
    spec = importlib.util.spec_from_file_location("lfg_ops_maintenance_152a", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# A) 004 SQL — pglast 구문 파싱 · 의존 관계
# --------------------------------------------------------------------------- #
def test_sql_004_parses_with_pglast(sql_raw: str) -> None:
    pglast = pytest.importorskip("pglast", reason="pglast 미설치 — PostgreSQL 파서 검사 skip")
    from collections import Counter

    statements = pglast.parse_sql(sql_raw)
    kinds = Counter(type(s.stmt).__name__ for s in statements)
    assert len(statements) >= 35, f"예상보다 적은 구문: {len(statements)}"
    assert kinds["CreateStmt"] >= 1
    assert kinds["ViewStmt"] >= 1
    assert kinds["CreateFunctionStmt"] >= 3
    assert kinds["CreateTrigStmt"] >= 2
    assert kinds["CreatePolicyStmt"] >= 2
    assert kinds["DoStmt"] >= 2
    assert kinds["AlterTableStmt"] >= 3

    # PL/pgSQL 본문(트리거 함수·DO 블록)도 파서로 검사한다.
    pglast.parse_plpgsql(sql_raw)


@pytest.mark.skipif(not SQL_003.exists(), reason="144-A 003 마이그레이션이 아직 source 에 병합되지 않음")
def test_sql_004_depends_on_003_objects(sql_low: str) -> None:
    assert "create table if not exists public.lfg_posts" in read(SQL_003).lower()
    assert "references public.lfg_posts (id) on delete cascade" in sql_low
    assert "public.nexa_contains_pii(" in sql_low
    assert "public.cleanup_lfg_posts(interval ''7 days'')" in sql_low


def test_sql_004_references_003_objects_by_name(sql_low: str) -> None:
    assert "references public.lfg_posts (id) on delete cascade" in sql_low
    assert "public.nexa_contains_pii(" in sql_low
    assert "public.cleanup_lfg_posts(interval ''7 days'')" in sql_low


# --------------------------------------------------------------------------- #
# B) 매너 투표 — 제약 · 가드 트리거 · RPC · 집계 뷰
# --------------------------------------------------------------------------- #
def test_manner_votes_table_constraints(sql_low: str) -> None:
    assert re.search(r"create\s+table\s+if\s+not\s+exists\s+public\.lfg_manner_votes\b", sql_low)
    assert re.search(r"post_id\s+uuid\s+not\s+null\s+references\s+public\.lfg_posts\s*\(\s*id\s*\)\s+on\s+delete\s+cascade", sql_low)
    assert re.search(r"unique\s*\(\s*post_id\s*,\s*voter_handle\s*,\s*target_handle\s*\)", sql_low)
    assert re.search(r"check\s*\(\s*voter_handle\s*<>\s*target_handle\s*\)", sql_low)
    assert re.search(r"check\s*\(\s*vote\s*=\s*1\s*\)", sql_low)
    assert "check (voter_handle ~ '^[a-z0-9_]{3,24}$' and target_handle ~ '^[a-z0-9_]{3,24}$')" in sql_low
    # PII·실명 컬럼 없음(최소 컬럼)
    for forbidden in ("email", "phone", "real_name", "full_name", "resident", "account_number", "password", "token"):
        assert not re.search(rf"\b{forbidden}\w*\s+(text|uuid|varchar|bytea)", sql_low), forbidden


def test_manner_votes_guard_trigger(sql_code: str) -> None:
    body = function_body(sql_code, "lfg_manner_votes_guard").lower()
    assert body, "lfg_manner_votes_guard 본문 없음"
    assert "public.nexa_contains_pii(new.voter_handle)" in body
    assert "public.nexa_contains_pii(new.target_handle)" in body
    assert "if new.voter_handle = new.target_handle then" in body
    assert "self vote blocked" in body
    assert "if v_status in ('expired', 'removed') then" in body
    assert "if v_status not in ('full', 'closed') then" in body
    assert "party not completed yet" in body
    assert "new.voter_handle <> v_author and new.target_handle <> v_author" in body
    assert "one side must be the party author" in body
    assert re.search(
        r"create\s+trigger\s+lfg_manner_votes_guard_trg\s+before\s+insert\s+or\s+update\s+on\s+public\.lfg_manner_votes\s+for\s+each\s+row\s+execute\s+function\s+public\.lfg_manner_votes_guard\(\)",
        sql_code, re.I,
    )


def test_manner_vote_rpc_contract(sql_code: str) -> None:
    assert re.search(r"create\s+or\s+replace\s+function\s+public\.lfg_manner_vote\s*\(.*?\)\s*returns\s+jsonb", sql_code, re.S | re.I)
    body = function_body(sql_code, "lfg_manner_vote").lower()
    for code in ("self_vote", "duplicate_vote", "not_found", "vote_closed", "party_not_completed", "not_party_member"):
        assert f"'{code}'" in body, code
    assert "exception when unique_violation then" in body
    assert "unique_violation" in body and "'duplicate', true" in body
    assert "public.nexa_contains_pii(v_voter)" in body and "public.nexa_contains_pii(v_target)" in body


def test_manner_scores_view(sql_code: str, sql_low: str) -> None:
    assert re.search(
        r"create\s+or\s+replace\s+view\s+public\.lfg_manner_scores\s+with\s*\(\s*security_invoker\s*=\s*true\s*\)\s+as",
        sql_code, re.S | re.I,
    )
    assert "thumbs_up_received" in sql_low and "thumbs_up_given" in sql_low and "mutual_pairs" in sql_low
    assert re.search(r"join\s+public\.lfg_manner_votes\s+b\s+on\s+b\.post_id\s*=\s*a\.post_id\s+and\s+b\.voter_handle\s*=\s*a\.target_handle\s+and\s+b\.target_handle\s*=\s*a\.voter_handle", sql_low)
    assert re.search(
        r"least\(100,\s*coalesce\(r\.thumbs_up_received,\s*0\)\s*\*\s*5\s*\+\s*coalesce\(m\.mutual_pairs,\s*0\)\s*\*\s*5\)",
        sql_low,
    )


# --------------------------------------------------------------------------- #
# C) Supabase Realtime 계약
# --------------------------------------------------------------------------- #
def test_realtime_publication_registration(sql_low: str) -> None:
    assert re.search(r"alter\s+table\s+public\.lfg_posts\s+replica\s+identity\s+full", sql_low)
    assert re.search(r"from\s+pg_publication\s+where\s+pubname\s*=\s*'supabase_realtime'", sql_low)
    assert "pg_publication_tables" in sql_low
    assert "alter publication supabase_realtime add table public.lfg_posts" in sql_low
    # DO 블록 안에서 멱등하게 execute 된다
    assert re.search(r"execute\s+'alter publication supabase_realtime add table public\.lfg_posts'", sql_low)


def test_realtime_broadcast_trigger_contract(sql_code: str) -> None:
    body = function_body(sql_code, "lfg_posts_broadcast")
    low = body.lower()
    assert low, "lfg_posts_broadcast 본문 없음"
    assert re.search(
        r"if\s+to_regprocedure\('realtime\.send\(jsonb,text,text,boolean\)'\)\s+is\s+not\s+null\s+then\s+perform\s+realtime\.send\(",
        low,
    )
    assert "'lfg:feed:' || v_game_slug, true" in low
    assert "'lfg_post_' || lower(tg_op)" in low

    # 페이로드 필드 — contact_handle·report_count 는 절대 넣지 않는다
    payload_keys = set(re.findall(r"'([a-z_]+)',\s*(?:new|old)\.", body))
    assert payload_keys == {
        "id", "game_slug", "server_region", "purpose_tag", "mic_required",
        "slots_total", "slots_filled", "status", "expires_at", "created_at",
    }, payload_keys
    assert "contact_handle" not in body
    assert "report_count" not in body

    assert re.search(
        r"create\s+trigger\s+lfg_posts_broadcast_trg\s+after\s+insert\s+or\s+update\s+or\s+delete\s+on\s+public\.lfg_posts\s+for\s+each\s+row\s+execute\s+function\s+public\.lfg_posts_broadcast\(\)",
        sql_code, re.I,
    )


def test_realtime_messages_rls_policy(sql_low: str) -> None:
    assert re.search(r"alter\s+table\s+realtime\.messages\s+enable\s+row\s+level\s+security", sql_low)
    assert re.search(r"drop\s+policy\s+if\s+exists\s+nexa_lfg_feed_read\s+on\s+realtime\.messages", sql_low)
    assert re.search(
        r"create\s+policy\s+nexa_lfg_feed_read\s+on\s+realtime\.messages\s+as\s+permissive\s+for\s+select\s+to\s+anon,\s*authenticated\s+using",
        sql_low,
    )
    assert "realtime.messages.extension = 'broadcast'" in sql_low
    m = re.search(r"realtime\.topic\(\)\s*~\s*'\^lfg:feed:\(([a-z0-9|-]+)\)\$'", sql_low)
    assert m, "토픽 정규식 없음"
    assert tuple(m.group(1).split("|")) == GAME_SLUGS
    # anon/authenticated 발행(INSERT) 정책은 없다 — 서버(realtime.send)만 발행
    assert not re.search(r"create\s+policy\s+\w+\s+on\s+realtime\.messages[^;]*for\s+insert", sql_low)


def test_channel_contract_comment_matches(sql_raw: str, contract: dict) -> None:
    assert "lfg:feed:{game_slug}" in sql_raw
    assert "lfg_post_insert / _update / _delete" in sql_raw
    assert "contact_handle · report_count" in sql_raw
    assert contract["hotkeys"]["toggle_overlay"] == "Alt+X"
    assert contract["hotkeys"]["toggle_click_through"] == "Alt+C"


# --------------------------------------------------------------------------- #
# D) pg_cron · RLS · 멱등성
# --------------------------------------------------------------------------- #
def test_pg_cron_idempotent_schedule(sql_code: str) -> None:
    do_blocks = re.findall(r"do\s+\$\$(.*?)\$\$", sql_code, re.S | re.I)
    cron_body = next((b for b in do_blocks if "cron.schedule" in b.lower()), "")
    low = cron_body.lower()
    assert low, "pg_cron DO 블록 없음"
    assert re.search(r"pg_extension\s+where\s+extname\s*=\s*'pg_cron'", low)
    assert "to_regclass('cron.job') is null" in low
    assert "raise notice" in low and "return;" in low     # pg_cron 미활성 시 조용히 건너뜀
    assert "for v_job_id in" in low and "cron.unschedule(v_job_id)" in low
    assert "where j.jobname = 'nexa_lfg_expire_cleanup'" in low
    assert "'nexa_lfg_expire_cleanup'" in cron_body
    assert "'*/5 * * * *'" in cron_body
    assert "select public.cleanup_lfg_posts(interval ''7 days'')" in cron_body
    # 확장을 이 파일이 직접 만들지 않는다(주석 가이드만)
    assert "create extension" not in strip_sql_comments(sql_code).lower()


def test_default_deny_rls_and_grants(sql_low: str) -> None:
    assert re.search(r"alter\s+table\s+public\.lfg_manner_votes\s+enable\s+row\s+level\s+security", sql_low)
    assert re.search(
        r"create\s+policy\s+lfg_manner_votes_deny_public\s+on\s+public\.lfg_manner_votes\s+as\s+restrictive\s+for\s+all\s+to\s+anon,\s*authenticated\s+using\s*\(\s*false\s*\)\s+with\s+check\s*\(\s*false\s*\)",
        sql_low,
    )
    assert re.search(r"revoke\s+all\s+on\s+table\s+public\.lfg_manner_votes\s+from\s+anon,\s*authenticated", sql_low)
    assert re.search(r"revoke\s+all\s+on\s+table\s+public\.lfg_manner_scores\s+from\s+anon,\s*authenticated", sql_low)
    assert re.search(r"revoke\s+all\s+on\s+sequence\s+public\.lfg_manner_votes_id_seq\s+from\s+anon,\s*authenticated", sql_low)
    assert re.search(r"grant\s+select,\s*insert,\s*update,\s*delete\s+on\s+table\s+public\.lfg_manner_votes\s+to\s+service_role", sql_low)
    assert re.search(r"grant\s+select\s+on\s+table\s+public\.lfg_manner_scores\s+to\s+service_role", sql_low)
    assert len(re.findall(r"revoke\s+all\s+on\s+function\s+public\.\w+\([^)]*\)\s+from\s+public,\s*anon,\s*authenticated", sql_low)) >= 3
    assert re.search(r"grant\s+execute\s+on\s+function\s+public\.lfg_manner_vote\([^)]*\)\s+to\s+service_role", sql_low)


def test_no_security_definer_and_idempotent(sql_low: str) -> None:
    assert "security definer" not in sql_low
    for token in ("create table if not exists", "create or replace function", "create or replace view",
                  "drop trigger if exists", "drop policy if exists", "create index if not exists"):
        assert token in sql_low, token


# --------------------------------------------------------------------------- #
# E) scripts/lfg_ops_maintenance.py
# --------------------------------------------------------------------------- #
def test_maintenance_self_test_json() -> None:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--self-test", "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    result = json.loads(proc.stdout)
    assert result["ok"] is True
    assert result["passed"] == result["total"] >= 15
    assert result["failed"] == 0


def test_maintenance_audit_sql_json() -> None:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--audit-sql", "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    result = json.loads(proc.stdout)
    assert result["ok"] is True
    assert result["high_findings"] == 0
    assert result["checks_total"] == result["checks_passed"] >= 50
    assert Path(result["path"]).name == "004_lfg_realtime_and_manner.sql"


def test_maintenance_state_run(tmp_path: Path) -> None:
    state = {
        "now": "2026-12-26T12:00:00+09:00",
        "posts": [
            {"id": "lfg_post0000001", "contact_handle": "host_alpha", "status": "open",
             "created_at": "2026-12-26T11:30:00+09:00", "expires_at": "2026-12-26T13:30:00+09:00"},
            {"id": "lfg_post0000002", "contact_handle": "host_beta", "status": "open",
             "created_at": "2026-12-26T08:00:00+09:00", "expires_at": "2026-12-26T11:00:00+09:00"},
            {"id": "lfg_post0000003", "contact_handle": "host_gamma", "status": "removed",
             "created_at": "2026-12-26T04:00:00+09:00", "expires_at": "2026-12-26T06:00:00+09:00", "report_count": 3},
            {"id": "lfg_post0000004", "contact_handle": "host_gamma", "status": "removed",
             "created_at": "2026-12-26T09:00:00+09:00", "expires_at": "2026-12-26T11:00:00+09:00", "report_count": 3},
        ],
        "reports": [
            {"post_id": "lfg_post0000001", "reporter_handle": "user_one", "reason": "spam"},
            {"post_id": "lfg_post0000001", "reporter_handle": "user_two", "reason": "spam"},
            {"post_id": "lfg_post0000001", "reporter_handle": "user_three", "reason": "abuse"},
        ],
        "manner_votes": [
            {"post_id": "lfg_post0000001", "voter_handle": "guest_beta", "target_handle": "host_alpha", "vote": 1},
            {"post_id": "lfg_post0000001", "voter_handle": "host_alpha", "target_handle": "guest_beta", "vote": 1},
            {"post_id": "lfg_post0000001", "voter_handle": "guest_beta", "target_handle": "host_alpha", "vote": 1},
        ],
        "events": [],
    }
    state_path = tmp_path / "state.json"
    state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--state", str(state_path), "--json"],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    out = json.loads(proc.stdout)
    assert out["ok"] is True
    # 3신고 → 자동 숨김
    assert [a["post_id"] for a in out["actions"]] == ["lfg_post0000001"]
    assert out["actions"][0]["action"] == "auto_removed"
    # 24h 내 removed 2건(host_gamma) → 작성 쿨다운 24h
    cooldown = {(c["kind"], c["handle"]): c for c in out["cooldowns"]}
    assert ("post_cooldown", "host_gamma") in cooldown
    assert cooldown[("post_cooldown", "host_gamma")]["until"] == "2026-12-27T09:00:00+09:00"
    assert cooldown[("post_cooldown", "host_gamma")]["active"] is True
    # 만료 청소 — host_beta 글은 expired 로 전환(보관 기간 전이라 유지)
    assert out["cleanup"]["expired_count"] == 1
    assert out["cleanup"]["purged_count"] == 0
    # 매너 점수 — 중복 투표 1회 계산, 상호 쌍 1
    assert out["manner_scores"]["host_alpha"] == {
        "handle": "host_alpha", "thumbs_up_received": 1, "thumbs_up_given": 1,
        "mutual_pairs": 1, "manner_score": 10,
    }


def test_maintenance_logic_matches_sql_contract() -> None:
    mod = load_maintenance_module()
    assert mod.GAME_SLUGS == GAME_SLUGS
    assert mod.REPORT_REMOVE_THRESHOLD == 3
    assert mod.AUTHOR_REMOVED_LIMIT == 2
    assert mod.REPORTER_REJECTED_LIMIT == 3
    assert mod.COOLDOWN_HOURS == 24 and mod.COOLDOWN_WINDOW_HOURS == 24
    assert mod.MANNER_SCORE_STEP == 5 and mod.MANNER_SCORE_MAX == 100
    assert mod.VOTE_ELIGIBLE_STATUSES == ("full", "closed")
    assert mod.VOTE_CLOSED_STATUSES == ("expired", "removed")

    # manner_score 상한 100 (받은 30개 → 150 → 100)
    votes = [{"post_id": f"p{i}", "voter_handle": f"user_{i:02d}x", "target_handle": "host_alpha"} for i in range(30)]
    scores = mod.compute_manner_scores(votes)
    assert scores["host_alpha"]["thumbs_up_received"] == 30
    assert scores["host_alpha"]["manner_score"] == 100

    # RPC 반환 코드 집합 = SQL lfg_manner_vote 와 같다
    post = {"id": "p1", "status": "closed", "contact_handle": "host_alpha"}
    codes = {
        mod.validate_manner_vote(post, "host_alpha", "host_alpha", [])["code"],
        mod.validate_manner_vote({"id": "p1", "status": "open", "contact_handle": "host_alpha"}, "guest_beta", "host_alpha", [])["code"],
        mod.validate_manner_vote({"id": "p1", "status": "removed", "contact_handle": "host_alpha"}, "guest_beta", "host_alpha", [])["code"],
        mod.validate_manner_vote(post, "bad handle!", "host_alpha", [])["code"],
        mod.validate_manner_vote(None, "guest_beta", "host_alpha", [])["code"],
        mod.validate_manner_vote(post, "guest_beta", "guest_gamma", [])["code"],
        mod.validate_manner_vote(post, "guest_beta", "host_alpha", [])["code"],
        mod.validate_manner_vote(post, "guest_beta", "host_alpha", [{"post_id": "p1", "voter_handle": "guest_beta", "target_handle": "host_alpha"}])["code"],
    }
    assert codes == {"self_vote", "party_not_completed", "vote_closed", "invalid_handle", "not_found", "not_party_member", "voted", "duplicate_vote"}


# --------------------------------------------------------------------------- #
# F) Tauri v2 데스크톱 오버레이
# --------------------------------------------------------------------------- #
def test_tauri_conf_window_contract(tauri: dict) -> None:
    assert tauri["$schema"] == "https://schema.tauri.app/config/2"
    assert tauri["productName"] == "NEXA Overlay"
    assert tauri["mainBinaryName"] == "nexa-overlay"
    assert tauri["identifier"] == "com.nexa.overlay"
    assert tauri["version"] == "0.1.0"

    assert tauri["build"]["frontendDist"] == "../ui"   # 146-B 뮤즈 overlay-app/ui
    assert tauri["build"]["devUrl"].startswith("http://localhost:")

    windows = tauri["app"]["windows"]
    assert len(windows) == 1
    w = windows[0]
    assert w["label"] == "overlay"
    assert (w["width"], w["height"]) == (360, 520)
    assert (w["minWidth"], w["minHeight"], w["maxWidth"], w["maxHeight"]) == (360, 520, 360, 520)
    assert w["resizable"] is False
    assert w["transparent"] is True
    assert w["alwaysOnTop"] is True
    assert w["decorations"] is False
    assert w["skipTaskbar"] is True
    assert w["shadow"] is False
    assert w["focus"] is False           # 시작 시 포커스 탈취 금지
    assert w["visible"] is False         # Alt+X 로 표시할 때까지 숨김
    assert w["center"] is True
    assert w["devtools"] is False        # 릴리스 크기·메모리 예산
    assert w["zoomHotkeysEnabled"] is False

    sec = tauri["app"]["security"]
    assert "default" in sec["capabilities"]
    assert sec["freezePrototype"] is True
    assert "default-src 'self'" in sec["csp"]
    assert "https://goldmir-95.github.io" in sec["csp"]
    assert "'unsafe-eval'" not in sec["csp"]
    assert tauri["app"]["withGlobalTauri"] is False

    bundle = tauri["bundle"]
    assert bundle["active"] is True
    assert bundle["windows"]["webviewInstallMode"] == {"type": "skip"}   # WebView2 번들 제외 → 크기 예산
    assert "nsis" in bundle["targets"]
    assert isinstance(bundle["icon"], list)


def test_cargo_toml_size_budget() -> None:
    raw = read(CARGO_TOML)
    text = "\n".join(re.sub(r"#.*$", "", line) for line in raw.splitlines())
    assert 'name = "nexa-overlay"' in text
    assert 'edition = "2021"' in text
    assert re.search(r'^tauri\s*=\s*\{\s*version\s*=\s*"2"', text, re.M)
    assert re.search(r'^tauri-plugin-global-shortcut\s*=\s*"2"', text, re.M)
    assert re.search(r'^tauri-build\s*=\s*\{\s*version\s*=\s*"2"', text, re.M)
    assert "[profile.release]" in text
    rel = text.split("[profile.release]", 1)[1]
    assert re.search(r'opt-level\s*=\s*"(z|s)"', rel)
    assert re.search(r'lto\s*=\s*true', rel)
    assert re.search(r'codegen-units\s*=\s*1', rel)
    assert re.search(r'panic\s*=\s*"abort"', rel)
    assert re.search(r'strip\s*=\s*true', rel)
    # 무거운 런타임 금지(주석 제외)
    assert "electron" not in text.lower()
    assert "webview2" not in text.lower()
    for heavy in ("tokio", "reqwest", "tauri-plugin-shell", "tauri-plugin-fs"):
        assert heavy not in text, heavy


def test_main_rs_shortcuts_and_focus_protection() -> None:
    src = read(MAIN_RS)
    code = strip_rust_comments(src)

    assert 'const OVERLAY_LABEL: &str = "overlay";' in code
    assert "Shortcut::new(Some(Modifiers::ALT), Code::KeyX)" in code
    assert "Shortcut::new(Some(Modifiers::ALT), Code::KeyC)" in code
    assert "ShortcutState::Pressed" in code
    assert "app.global_shortcut().register(toggle_shortcut)?" in code
    assert "app.global_shortcut().register(click_shortcut)?" in code

    # 클릭 통과 — 기본 true(게임 입력 통과) · set_ignore_cursor_events 로 전환
    assert "AtomicBool::new(true)" in code
    assert "window.set_ignore_cursor_events(enabled)" in code
    assert "let _ = window.set_ignore_cursor_events(true);" in code

    # 토글 — show() 만 호출, set_focus 호출 없음(포커스 탈취 방지)
    assert "window.show()" in code
    assert "set_focus(" not in code and ".set_focus" not in code

    # 닫기 요청은 숨김으로(앱 종료 금지)
    assert "WindowEvent::CloseRequested" in code
    assert "api.prevent_close();" in code
    assert "window.hide()" in code
    assert "tauri::generate_context!()" in code
    assert 'windows_subsystem = "windows"' in src


def test_tauri_conf_symlink_for_cli() -> None:
    """Tauri CLI(generate_context!)는 src-tauri/tauri.conf.json 을 읽는다 — 브리프 경로의 심볼릭 링크."""
    link = DESKTOP / "src-tauri" / "tauri.conf.json"
    assert link.exists(), "src-tauri/tauri.conf.json (심볼릭 링크) 없음"
    assert link.is_symlink() and link.resolve() == TAURI_CONF.resolve()
    assert link.read_text(encoding="utf-8") == read(TAURI_CONF)
    # src-tauri/.gitignore — 빌드 산출물(target/·gen/)은 커밋하지 않는다
    gi = read(DESKTOP / "src-tauri" / ".gitignore")
    assert "target/" in gi and "gen/" in gi


def test_capabilities_and_build_rs() -> None:
    caps = json.loads(read(CAPABILITIES))
    assert caps["identifier"] == "default"
    assert caps["windows"] == ["overlay"]
    perms = set(caps["permissions"])
    assert "core:default" in perms
    assert "core:window:allow-set-ignore-cursor-events" in perms
    assert "core:window:allow-show" in perms and "core:window:allow-hide" in perms
    assert "global-shortcut:default" in perms
    for forbidden in ("shell:", "fs:", "http:", "process:"):
        assert not any(p.startswith(forbidden) for p in perms), forbidden
    assert "tauri_build::build()" in read(BUILD_RS)


def test_desktop_layout_paths() -> None:
    for path in (TAURI_CONF, DESKTOP / "src-tauri" / "tauri.conf.json", CARGO_TOML, MAIN_RS, BUILD_RS, CAPABILITIES,
                 CONTRACT, WEBHOOK_SPEC, DOCS, SQL_004, SCRIPT):
        assert path.exists(), path.relative_to(ROOT)


# --------------------------------------------------------------------------- #
# G) overlay-client-contract.json — ETag 304 폴링 · 오프라인 캐시 폴백
# --------------------------------------------------------------------------- #
def test_client_contract_endpoint_and_polling(contract: dict) -> None:
    assert contract["schema_version"] == "1.0"
    assert contract["contract"] == "nexa-overlay-client"
    ep = contract["endpoint"]
    assert ep["path_template"] == "/api/overlay/v1/{game}"
    assert ep["method"] == "GET"
    assert ep["supported_games"] == OVERLAY_GAMES
    assert ep["unsupported_game_status"] == 404
    assert ep["max_response_bytes"] == MAX_RESPONSE_BYTES

    polling = contract["polling"]
    assert polling["interval_sec"] == 60
    assert polling["active_interval_sec"] < polling["interval_sec"]
    assert polling["pause_when_hidden"] is True
    assert polling["request_headers"]["If-None-Match"] == "{cached_etag}"
    backoff = polling["backoff"]
    assert backoff["initial_sec"] == 60 and backoff["factor"] == 2 and backoff["max_sec"] == 900


def test_client_contract_etag_304_and_cache(contract: dict) -> None:
    cache = contract["etag_cache"]
    assert cache["etag_header"] == "ETag"
    assert cache["if_none_match_header"] == "If-None-Match"
    assert ETAG_RE.match('"sha256-' + "a" * 64 + '"')
    assert re.search(cache["etag_pattern"], '"sha256-' + "0" * 64 + '"')
    assert not re.search(cache["etag_pattern"], "W/" + '"sha256-' + "0" * 64 + '"')
    assert cache["strong_etag_only"] is True
    assert cache["not_modified_status"] == 304
    assert cache["not_modified_body_bytes"] == 0
    assert cache["cache_control"] == CACHE_CONTROL
    assert cache["ttl_sec"] == 60

    on = contract["on_response"]
    assert on["200"]["apply"] == "replace" and on["200"]["verify_checksum"] is True
    assert on["304"]["apply"] == "keep" and on["304"]["refresh_fetched_at"] is True
    assert on["404"]["apply"] == "stop_polling" and on["404"]["keep_cache"] is True
    assert on["429"]["backoff"] is True and on["429"]["honor_retry_after_sec"] is True
    assert on["5xx"]["backoff"] is True
    assert on["network_error"]["apply"] == "offline_fallback"
    assert on["timeout"]["apply"] == "offline_fallback"
    assert on["checksum_mismatch"]["apply"] == "discard" and on["checksum_mismatch"]["keep_last_good"] is True


def test_client_contract_offline_fallback_and_integrity(contract: dict) -> None:
    fb = contract["offline_fallback"]
    assert fb["enabled"] is True
    assert fb["order"] == ["memory_cache", "disk_cache", "empty_state"]
    assert "{game}" in fb["memory_key"] and "{game}" in fb["disk_cache_path"] and "{game}" in fb["disk_meta_path"]
    assert fb["max_stale_sec"] == 86400
    assert fb["stale_badge_after_sec"] == 300
    assert fb["empty_state"]["retry"] == "backoff"

    integ = contract["integrity"]
    assert integ["checksum_algorithm"] == "sha256"
    assert CHECKSUM_RE.match("sha256:" + "0" * 64)
    assert re.search(integ["checksum_pattern"], "sha256:" + "f" * 64)
    assert integ["etag_matches_checksum"] is True
    assert integ["verify_on"] == ["200"]
    assert "sort_keys" in integ["checksum_covers"] and "etag" in integ["checksum_covers"]


def test_client_contract_budgets_and_hotkeys(contract: dict) -> None:
    b = contract["budgets"]
    assert b["binary_bytes_max"] == BINARY_MAX == 15 * 1024 * 1024
    assert b["resident_memory_bytes_max"] == MEMORY_MAX == 80 * 1024 * 1024
    assert b["window"] == {"width": 360, "height": 520, "transparent": True, "always_on_top": True,
                           "resizable": False, "skip_taskbar": True}
    assert b["poll_response_bytes_max"] == MAX_RESPONSE_BYTES
    hk = contract["hotkeys"]
    assert hk["toggle_overlay"] == "Alt+X"
    assert hk["toggle_click_through"] == "Alt+C"
    assert hk["dismiss"] == "Escape"
    assert hk["click_through_default"] is True
    assert hk["focus_steal_on_show"] is False
    assert contract["delta_webhook"]["spec_path"] == "overlay-app/api/webhook-delta-spec.json"
    assert contract["delta_webhook"]["headers"]["signature"] == "X-Nexa-Signature"


@pytest.mark.skipif(not PATCH_FEED_SPEC_146A.exists(), reason="146-A patch-feed-spec.json 미병합 — 병합 후 대조")
def test_client_contract_matches_146a_after_merge(contract: dict) -> None:
    feed = json.loads(read(PATCH_FEED_SPEC_146A))
    assert contract["endpoint"]["supported_games"] == feed["properties"]["game_slug"]["enum"]
    assert contract["etag_cache"]["etag_pattern"] == feed["properties"]["etag"]["pattern"]
    assert contract["integrity"]["checksum_pattern"] == feed["properties"]["checksum"]["pattern"]
    assert contract["etag_cache"]["ttl_sec"] == feed["properties"]["ttl_sec"]["const"]
    assert contract["endpoint"]["max_response_bytes"] == feed["x-nexa"]["max_response_bytes"]
    assert contract["etag_cache"]["cache_control"] == feed["x-nexa"]["cache_control"]
    assert "lfg" not in json.dumps(feed).lower()


# --------------------------------------------------------------------------- #
# H) webhook-delta-spec.json — JSON Schema 2020-12 · 변조 거부 · HMAC
# --------------------------------------------------------------------------- #
def test_webhook_schema_2020_12_shape(webhook_spec: dict) -> None:
    s = webhook_spec
    assert s["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert s["$id"].startswith("https://goldmir-95.github.io/schemas/overlay/")
    assert s["type"] == "object"
    assert s["additionalProperties"] is False
    assert s["required"] == [
        "schema_version", "event_id", "event_type", "game_slug", "patch_version",
        "previous_patch_version", "sequence", "previous_snapshot_etag", "snapshot_etag",
        "occurred_at", "delta_items",
    ]
    props = s["properties"]
    assert props["schema_version"]["const"] == "1.0"
    assert props["event_type"]["enum"] == ["patch", "hotfix"]
    assert props["game_slug"]["enum"] == OVERLAY_GAMES
    assert props["sequence"]["minimum"] == 1
    assert props["previous_snapshot_etag"]["type"] == ["string", "null"]
    assert props["snapshot_etag"]["pattern"] == ETAG_RE.pattern
    assert props["delta_items"]["minItems"] == 1 and props["delta_items"]["maxItems"] == 200
    assert props["delta_items"]["items"] == {"$ref": "#/$defs/deltaItem"}

    item = s["$defs"]["deltaItem"]
    assert item["additionalProperties"] is False
    assert item["required"] == ["id", "entity", "change", "version", "summary"]
    assert item["properties"]["entity"]["enum"] == ["deck", "item", "augment", "mission", "character", "boss", "fact"]
    assert item["properties"]["change"]["enum"] == ["added", "updated", "removed"]


def test_webhook_examples_are_valid(webhook_spec: dict) -> None:
    examples = webhook_spec["examples"]
    assert len(examples) == 3
    for i, ex in enumerate(examples):
        errors = validate_schema(ex, webhook_spec)
        assert not errors, f"examples[{i}]: {errors}"
    assert examples[0]["event_type"] == "patch"
    assert examples[1]["event_type"] == "hotfix"
    assert examples[1]["patch_version"] == examples[1]["previous_patch_version"]
    assert examples[2]["previous_snapshot_etag"] is None  # 최초 발행만 null 허용


def test_webhook_tampered_payloads_are_rejected(webhook_spec: dict) -> None:
    base = json.loads(json.dumps(webhook_spec["examples"][0]))

    def broken(mutator):
        doc = json.loads(json.dumps(base))
        mutator(doc)
        return validate_schema(doc, webhook_spec)

    assert broken(lambda d: d.pop("event_id"))                              # 멱등 키 누락
    assert broken(lambda d: d.update(extra_field="x"))                      # 허용되지 않은 필드
    assert broken(lambda d: d.update(event_id="not-an-event-id"))          # event_id 형식
    assert broken(lambda d: d.update(game_slug="unknown-game"))            # 지원하지 않는 게임
    assert broken(lambda d: d.update(event_type="rumor"))                  # patch/hotfix 만
    assert broken(lambda d: d.update(sequence=0))                          # sequence >= 1
    assert broken(lambda d: d.update(sequence="42"))                       # 정수만
    assert broken(lambda d: d.update(snapshot_etag="sha256-" + "a" * 64))  # 따옴표 없는 etag
    assert broken(lambda d: d.update(previous_snapshot_etag="W/" + '"sha256-' + "a" * 64 + '"'))
    assert broken(lambda d: d.update(occurred_at="2026-12-26 15:30"))      # RFC 3339 아님
    assert broken(lambda d: d.update(delta_items=[]))                      # 빈 변경분 금지
    assert broken(lambda d: d["delta_items"][0].pop("summary"))
    assert broken(lambda d: d["delta_items"][0].update(change="changed"))
    assert broken(lambda d: d["delta_items"][0].update(entity="skin"))
    assert broken(lambda d: d["delta_items"][0].update(summary="가" * 201))
    assert broken(lambda d: d.update(delta_items=[d["delta_items"][0]] * 201))
    assert validate_schema(base, webhook_spec) == []                       # 원본은 유효


def test_webhook_hmac_signature_test_vector(webhook_spec: dict) -> None:
    x = webhook_spec["x-nexa"]
    sig = x["signature"]
    tv = x["test_vector"]

    example = webhook_spec["examples"][tv["example_index"]]
    raw_body = canonical_json(example).encode("utf-8")
    signing = tv["timestamp"].encode("ascii") + b"." + raw_body
    expected = "sha256=" + hmac.new(tv["secret"].encode("utf-8"), signing, hashlib.sha256).hexdigest()
    assert expected == tv["signature"]
    assert re.search(sig["header_format"].replace("<64 lowercase hex>", "[0-9a-f]{64}"), tv["signature"])

    # 다른 비밀·타임스탬프·본문이면 서명이 달라진다(변조 감지)
    wrong_secret = "sha256=" + hmac.new(b"wrong-secret", signing, hashlib.sha256).hexdigest()
    assert wrong_secret != tv["signature"]
    wrong_ts = "sha256=" + hmac.new(tv["secret"].encode(), b"0." + raw_body, hashlib.sha256).hexdigest()
    assert wrong_ts != tv["signature"]
    tampered = json.loads(json.dumps(example))
    tampered["sequence"] += 1
    wrong_body = "sha256=" + hmac.new(tv["secret"].encode(), tv["timestamp"].encode() + b"." + canonical_json(tampered).encode(), hashlib.sha256).hexdigest()
    assert wrong_body != tv["signature"]


def test_webhook_x_nexa_contract(webhook_spec: dict) -> None:
    x = webhook_spec["x-nexa"]
    sig = x["signature"]
    assert sig["algorithm"] == "HMAC-SHA256"
    assert sig["header"] == "X-Nexa-Signature"
    assert sig["header_format"] == "sha256=<64 lowercase hex>"
    assert sig["signing_string"] == "<X-Nexa-Timestamp>.<raw request body bytes>"
    assert sig["tolerance_sec"] == 300
    assert "constant-time" in sig["comparison"]
    assert sig["secret_env"] == "NEXA_OVERLAY_WEBHOOK_SECRET"
    assert sig["on_invalid"] == {"status": 401, "code": "invalid_signature"}
    assert sig["on_stale_timestamp"] == {"status": 401, "code": "stale_timestamp"}

    idem = x["idempotency"]
    assert idem["key_field"] == "event_id"
    assert "primary key" in idem["store"]
    assert idem["duplicate_response"]["status"] == 200
    assert idem["duplicate_response"]["body"] == {"ok": True, "duplicate": True}
    assert idem["conflict_response"]["status"] == 409

    seq = x["sequencing"]
    assert seq["field"] == "sequence" and seq["monotonic_per_game"] is True and seq["first_sequence"] == 1
    assert "sequence_gap" in seq["on_gap"]
    assert "snapshot" in seq["on_gap"].lower()

    snap = x["snapshot_baseline"]
    assert snap["previous_field"] == "previous_snapshot_etag" and snap["next_field"] == "snapshot_etag"
    assert "GET /api/overlay/v1/{game}" in snap["on_mismatch"]
    assert snap["first_publish_null_only"] is True
    assert snap["snapshot_etag_must_differ_from_previous"] is True
    assert x["responses"]["snapshot_required"]["status"] == 202
    assert x["transport"]["signature_header"] == "X-Nexa-Signature"
    assert x["transport"]["method"] == "POST"
    assert x["responses"]["invalid_signature"]["status"] == 401


@pytest.mark.skipif(not PATCH_FEED_SPEC_146A.exists(), reason="146-A patch-feed-spec.json 미병합 — 병합 후 대조")
def test_webhook_delta_item_matches_146a(webhook_spec: dict) -> None:
    feed = json.loads(read(PATCH_FEED_SPEC_146A))
    d146 = feed["$defs"]["deltaItem"]["properties"]
    d152 = webhook_spec["$defs"]["deltaItem"]["properties"]
    assert d152["entity"]["enum"] == d146["entity"]["enum"]
    assert d152["change"]["enum"] == d146["change"]["enum"]
    assert d152["summary"]["maxLength"] == d146["summary"]["maxLength"]
    assert d152["version"]["maxLength"] == d146["version"]["maxLength"]


# --------------------------------------------------------------------------- #
# I) 문서 — 핵심 계약·값 기록
# --------------------------------------------------------------------------- #
def test_docs_cover_contract_and_limits() -> None:
    doc = read(DOCS)
    for token in (
        "004_lfg_realtime_and_manner.sql",
        "scripts/lfg_ops_maintenance.py",
        "overlay-app/desktop/tauri.conf.json",
        "overlay-app/desktop/src-tauri/Cargo.toml",
        "overlay-app/desktop/overlay-client-contract.json",
        "overlay-app/api/webhook-delta-spec.json",
        "lfg_manner_votes",
        "lfg_manner_scores",
        "supabase_realtime",
        "realtime.send",
        "realtime.messages",
        "pg_cron",
        "nexa_lfg_expire_cleanup",
        "*/5 * * * *",
        "lfg:feed:",
        "Alt+X",
        "Alt+C",
        "360",
        "520",
        "15MB",
        "80MB",
        "ETag",
        "304",
        "HMAC-SHA256",
        "event_id",
        "delta_items",
    ):
        assert token in doc, f"문서에 {token!r} 누락"
    # 정직한 한계 표기 — 실제 DB·Rust 빌드 미실행
    assert "미검증" in doc or "미실행" in doc
    assert "003" in doc  # 144-A 선행 의존
