"""144-A — 목적 기반 파티(Duo/LFG)·프로필 스키마·API·안전장치 검증.

검증 범위
  · 마이그레이션 DDL(003_lfg_and_profiles.sql) 정적 감사 — 테이블·컬럼 화이트리스트(PII 컬럼 금지),
    기본 거부 RLS, anon/authenticated 직접 write 차단, service_role 전용 권한, 제약·함수 계약.
  · scripts/lfg_safety_and_cleanup.py 순수 로직 — 만료 자동 제외, 신고 자동 숨김(3명), 중복·자기 신고,
    PII·XSS 차단, 차단 양방향 필터, 동시 정원 초과 방지, 만료 청소, 악성 유저 쿨다운.
  · Next.js API 라우트 초안 계약 — 상태 코드·service_role 전용·입력 검증 연결.
  · 설계 문서 존재·핵심 절.

DB 서버는 이 저장소에 없다 — SQL 은 정적(파서) 검증이며 실제 Postgres 실행은 미검증이다.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "lfg_safety_and_cleanup.py"
MIGRATION = ROOT / "nextjs-app" / "supabase" / "migrations" / "003_lfg_and_profiles.sql"
SAFETY_TS = ROOT / "nextjs-app" / "src" / "lib" / "lfg" / "safety.ts"
SERVICE_TS = ROOT / "nextjs-app" / "src" / "lib" / "supabase" / "service.ts"
API_LFG = ROOT / "nextjs-app" / "src" / "app" / "api" / "lfg" / "route.ts"
API_REPORT = ROOT / "nextjs-app" / "src" / "app" / "api" / "lfg" / "[id]" / "report" / "route.ts"
API_PROFILE = ROOT / "nextjs-app" / "src" / "app" / "api" / "profile" / "sync" / "route.ts"
DOC = ROOT / "docs" / "144a-lfg-and-profile-design.md"


def _load_module():
    spec = importlib.util.spec_from_file_location("lfg_safety_144a", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lfg = _load_module()

NOW = lfg.parse_dt("2026-12-26T12:00:00+09:00")
BASE_POST = {
    "game_slug": "lol",
    "server_region": "kr",
    "purpose_tag": "rank-duo",
    "mic_required": True,
    "slots_total": 2,
    "slots_filled": 1,
    "ttl_minutes": 120,
}


def make_post(handle: str = "host_1", now=NOW, **overrides) -> dict:
    payload = {**BASE_POST, "contact_handle": handle, **overrides}
    result = lfg.validate_post(payload, now)
    assert result["ok"], result["errors"]
    return result["post"]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


# ===========================================================================
# 1. 마이그레이션 DDL — 정적 감사 · 테이블 · 컬럼 · 제약
# ===========================================================================
def test_migration_file_exists_and_audit_clean():
    assert MIGRATION.exists()
    result = lfg.audit_sql(MIGRATION)
    assert result["findings"] == [], result["findings"]
    assert result["ok"] is True
    assert sorted(result["tables"]) == ["gamer_profiles", "lfg_posts", "lfg_reports", "user_blocks"]


def test_lfg_posts_columns_exact_required_set():
    tables = lfg.parse_tables(read(MIGRATION))
    assert tables["lfg_posts"]["columns"] == [
        "id", "game_slug", "server_region", "purpose_tag", "mic_required",
        "slots_total", "slots_filled", "contact_handle", "expires_at",
        "status", "report_count", "created_at",
    ]
    for required in ("game_slug", "server_region", "purpose_tag", "mic_required", "slots_total",
                     "slots_filled", "contact_handle", "expires_at", "status", "report_count", "created_at"):
        assert required in tables["lfg_posts"]["columns"]


def test_gamer_profiles_minimal_columns_and_no_pii():
    tables = lfg.parse_tables(read(MIGRATION))
    cols = tables["gamer_profiles"]["columns"]
    assert cols == ["handle", "display_name", "pinned_game", "favorite_games",
                    "daily_routine", "platform_tags", "visibility", "deletion_requested_at",
                    "created_at", "updated_at"]
    for forbidden in ("real_name", "full_name", "phone", "email", "address", "account",
                      "resident_number", "password", "token", "birthday"):
        assert forbidden not in cols


def test_no_forbidden_pii_column_anywhere():
    tables = lfg.parse_tables(read(MIGRATION))
    for table, info in tables.items():
        for col in info["columns"]:
            assert col not in lfg.FORBIDDEN_COLUMN_NAMES, f"{table}.{col}"
            assert not col.endswith(lfg.FORBIDDEN_COLUMN_SUFFIXES), f"{table}.{col}"
    sql = read(MIGRATION).lower()
    for ddl in (" real_name ", " phone_number ", " password_hash ", " resident_number ", " user_agent "):
        assert ddl not in sql, ddl


def test_rls_default_deny_for_every_table():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    for table in ("lfg_posts", "gamer_profiles", "lfg_reports", "user_blocks"):
        assert f"alter table public.{table} enable row level security" in low
        assert f"revoke all on table public.{table} from anon, authenticated" in low
        assert re.search(
            rf"create policy [a-z0-9_]+ on public\.{table} as restrictive for all to anon, authenticated "
            rf"using \(false\) with check \(false\)",
            low,
        ), table
        grant = re.search(rf"grant ([a-z, ]+) on table public\.{table} to ([a-z_, ]+)", low)
        assert grant and grant.group(2).strip() == "service_role"


def test_rls_matrix_public_roles_blocked_service_role_allowed():
    matrix = lfg.rls_matrix(read(MIGRATION))
    for table, roles in matrix.items():
        for role in ("anon", "authenticated"):
            for op in ("select", "insert", "update", "delete"):
                assert roles[role][op] is False, (table, role, op)
        for op in ("select", "insert", "update", "delete"):
            assert roles["service_role"][op] is True, (table, op)


def test_no_security_definer_no_public_grants_no_top_level_dml():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    assert "security definer" not in low
    assert "bypassrls" not in low
    assert "on all tables in schema" not in low
    assert not re.search(r"grant [^;]*to (anon|authenticated|public)\b", low)
    assert "using (true)" not in low


def test_slot_constraints_and_status_enum():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    assert "slots_total between 2 and 10" in low
    assert "slots_filled >= 0 and slots_filled <= slots_total" in low
    assert "status in ('open', 'full', 'closed', 'expired', 'removed')" in low
    assert "status = 'open' and slots_filled < slots_total" in low
    assert "status = 'full' and slots_filled = slots_total" in low


def test_ttl_default_and_max_24h():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    assert "default (now() + interval '2 hours')" in low
    assert "expires_at > created_at" in low
    assert "expires_at <= created_at + interval '24 hours'" in low
    assert "expires_at := new.created_at + interval '2 hours'" in low
    assert "expires_at exceeds 24h max ttl" in low


def test_purpose_tags_present_in_check():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    for tag in ("rank-duo", "mayhem-party", "boss-coop", "early-quest", "raid-coop", "other"):
        assert f"'{tag}'" in low


def test_report_uniqueness_and_auto_remove_trigger():
    tables = lfg.parse_tables(read(MIGRATION))
    rep_constraints = " ".join(tables["lfg_reports"]["constraints"].values())
    assert "unique (post_id, reporter_handle)" in rep_constraints
    assert "check (reporter_handle ~ '^[a-z0-9_]{3,24}$')" in rep_constraints
    funcs = lfg._functions(read(MIGRATION))
    apply_body = lfg._norm(funcs["lfg_reports_apply"])
    assert "count(distinct r.reporter_handle)" in apply_body
    assert "v_count >= 3" in apply_body and "'removed'" in apply_body
    guard_body = lfg._norm(funcs["lfg_reports_guard"])
    assert "self-report blocked" in guard_body


def test_block_uniqueness_and_self_block_constraint():
    tables = lfg.parse_tables(read(MIGRATION))
    blk = " ".join(tables["user_blocks"]["constraints"].values())
    assert "unique (blocker_handle, blocked_handle)" in blk
    assert "blocker_handle <> blocked_handle" in blk


def test_cleanup_function_contract():
    funcs = lfg._functions(read(MIGRATION))
    body = lfg._norm(funcs["cleanup_lfg_posts"])
    assert "set status = 'expired'" in body
    assert "p.status in ('open', 'full')" in body
    assert "p.expires_at <= p_now" in body
    assert "delete from public.lfg_posts" in body
    assert "p_now - p_retention" in body
    assert "default interval '7 days'" in body
    assert "returns table (expired_count integer, purged_count integer)" in body


def test_visible_function_filters_expired_reports_and_blocks_both_ways():
    funcs = lfg._functions(read(MIGRATION))
    body = lfg._norm(funcs["lfg_list_visible"])
    assert "p.status in ('open', 'full')" in body
    assert "p.expires_at > p_now" in body
    assert "p.report_count < 3" in body
    assert "b.blocker_handle = coalesce(p_viewer_handle, '') and b.blocked_handle = p.contact_handle" in body
    assert "b.blocker_handle = p.contact_handle and b.blocked_handle = coalesce(p_viewer_handle, '')" in body


def test_join_slot_compare_and_set_contract():
    funcs = lfg._functions(read(MIGRATION))
    body = lfg._norm(funcs["lfg_join_slot"])
    assert "p.slots_filled = p_expected_filled" in body
    assert "slots_filled = p.slots_filled + 1" in body
    assert "p.slots_filled < p.slots_total" in body
    assert "then 'full'" in body
    assert "p.expires_at > p_now" in body


def test_report_rpc_contract():
    funcs = lfg._functions(read(MIGRATION))
    body = lfg._norm(funcs["lfg_report_post"])
    assert "self_report" in body
    assert "duplicate_report" in body
    assert "v_count >= 3" in body and "then 'removed'" in body
    assert "invalid_reason" in body
    assert "post_closed" in body


def test_function_execute_privileges_service_role_only():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    for fn in lfg.PUBLIC_RPC_FUNCTIONS:
        assert re.search(rf"revoke all on function public\.{fn}\(", low), fn
        assert re.search(rf"grant execute on function public\.{fn}\([^)]*\) to service_role", low), fn


def test_sql_parses_with_pglast_when_available():
    pglast = pytest.importorskip("pglast")
    statements = pglast.parse_sql(read(MIGRATION))
    assert len(statements) >= 50


# ===========================================================================
# 2. 모집글 검증 — TTL · 정원 · 목적 · 핸들 · PII/XSS
# ===========================================================================
def test_valid_post_defaults_ttl_120_open():
    payload = {**BASE_POST, "contact_handle": "Host_01"}
    payload.pop("ttl_minutes")
    result = lfg.validate_post(payload, NOW)
    assert result["ok"], result["errors"]
    post = result["post"]
    assert post["ttl_minutes"] == 120
    assert post["status"] == "open"
    assert post["report_count"] == 0
    assert post["contact_handle"] == "host_01"  # 소문자 정규화
    assert post["expires_at"] == lfg.to_iso(NOW + timedelta(minutes=120))
    assert post["created_at"] == lfg.to_iso(NOW)


def test_ttl_boundaries():
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "ttl_minutes": 29}, NOW)["ok"]
    assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "ttl_minutes": 30}, NOW)["ok"]
    assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "ttl_minutes": 1440}, NOW)["ok"]
    too_long = lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "ttl_minutes": 1441}, NOW)
    assert not too_long["ok"] and "ttl_too_long" in too_long["errors"]
    short = lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "ttl_minutes": 0}, NOW)
    assert not short["ok"] and "ttl_too_short" in short["errors"]


def test_slots_boundaries():
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 1}, NOW)["ok"]
    assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 2}, NOW)["ok"]
    assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 10, "slots_filled": 1}, NOW)["ok"]
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 11}, NOW)["ok"]
    overflow = lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 2, "slots_filled": 3}, NOW)
    assert not overflow["ok"] and "slots_filled_exceeds_total" in overflow["errors"]
    full = lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "slots_total": 2, "slots_filled": 2}, NOW)
    assert full["ok"] and full["post"]["status"] == "full"


def test_all_purpose_tags_accepted_and_unknown_rejected():
    for tag in lfg.PURPOSE_TAGS:
        assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "purpose_tag": tag}, NOW)["ok"], tag
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "purpose_tag": "weird-tag"}, NOW)["ok"]


def test_invalid_game_and_region_rejected():
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "game_slug": "minecraft"}, NOW)["ok"]
    assert not lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "server_region": "KR SEoul!"}, NOW)["ok"]
    assert lfg.validate_post({**BASE_POST, "contact_handle": "host_1", "server_region": "na-east"}, NOW)["ok"]


@pytest.mark.parametrize("bad_handle", [
    "user@example.com", "010-1234-5678", "01012345678", "https://evil.test",
    "discord.gg/abc123", "900101-1234567", "4111-1111-1111-1111",
    "110-123-456789", "ab", "<script>x</script>", "가나다라",
])
def test_pii_or_bad_handle_blocked(bad_handle):
    result = lfg.validate_post({**BASE_POST, "contact_handle": bad_handle}, NOW)
    assert result["ok"] is False
    assert any(e.startswith(("pii_blocked", "xss_blocked")) or e == "invalid_contact_handle"
               for e in result["errors"]), result["errors"]
    assert lfg.validate_handle(bad_handle) is None


def test_unknown_field_rejected_in_post():
    for extra in ("email", "phone_number", "real_name", "account", "note"):
        result = lfg.validate_post({**BASE_POST, "contact_handle": "host_1", extra: "x"}, NOW)
        assert not result["ok"] and f"unknown_field:{extra}" in result["errors"]


def test_handle_mismatch_between_header_and_payload():
    result = lfg.validate_post({**BASE_POST, "contact_handle": "host_1"}, NOW, author_handle="host_2")
    assert not result["ok"] and "handle_mismatch" in result["errors"]
    ok = lfg.validate_post({**BASE_POST, "contact_handle": "host_1"}, NOW, author_handle="host_1")
    assert ok["ok"]
    header_only = lfg.validate_post({**BASE_POST}, NOW, author_handle="host_9")
    assert header_only["ok"] and header_only["post"]["contact_handle"] == "host_9"


# ===========================================================================
# 3. 프로필 검증 — 최소 필드 · PII/XSS · 공개 범위
# ===========================================================================
VALID_PROFILE = {
    "handle": "nexa_demo_01",
    "display_name": "현질없는게이머",
    "pinned_game": "lol",
    "favorite_games": ["lol", "tft", "silver-palace"],
    "daily_routine": ["lol", "tft"],
    "platform_tags": ["steam", "riot"],
    "visibility": "public",
}


def test_validate_profile_ok():
    result = lfg.validate_profile(VALID_PROFILE)
    assert result["ok"], result["errors"]
    assert result["profile"]["handle"] == "nexa_demo_01"
    assert result["profile"]["daily_routine"] == ["lol", "tft"]


def test_profile_limits_rejected():
    too_many = lfg.validate_profile({**VALID_PROFILE, "favorite_games": list(lfg.GAME_SLUGS) + ["lol"]})
    assert not too_many["ok"]
    too_long_routine = lfg.validate_profile({**VALID_PROFILE, "daily_routine": list(lfg.GAME_SLUGS)[:7]})
    assert not too_long_routine["ok"] and "too_many_daily_routine" in too_long_routine["errors"]
    dup = lfg.validate_profile({**VALID_PROFILE, "favorite_games": ["lol", "lol"]})
    assert not dup["ok"] and "duplicate_favorite_games" in dup["errors"]
    bad_platform = lfg.validate_profile({**VALID_PROFILE, "platform_tags": ["myspace"]})
    assert not bad_platform["ok"]
    bad_game = lfg.validate_profile({**VALID_PROFILE, "pinned_game": "minecraft"})
    assert not bad_game["ok"]


@pytest.mark.parametrize("display", [
    "test@example.com", "010-1234-5678", "https://phish.example/login",
    "<script>alert(1)</script>", "<img src=x onerror=alert(1)>", "javascript:alert(1)",
    "110-123-456789", "4111-1111-1111-1111",
])
def test_profile_display_name_pii_xss_blocked(display):
    result = lfg.validate_profile({**VALID_PROFILE, "display_name": display})
    assert not result["ok"]
    assert any(e.startswith(("pii_blocked", "xss_blocked", "invalid_display_name")) for e in result["errors"])


def test_profile_display_name_length():
    assert not lfg.validate_profile({**VALID_PROFILE, "display_name": "   "})["ok"]
    assert not lfg.validate_profile({**VALID_PROFILE, "display_name": "가" * 33})["ok"]
    assert lfg.validate_profile({**VALID_PROFILE, "display_name": " 가" + "나" * 30 + " "})["ok"]


def test_profile_unknown_pii_fields_rejected():
    for extra in ("email", "phone", "real_name", "bank_account", "password"):
        result = lfg.validate_profile({**VALID_PROFILE, extra: "x"})
        assert not result["ok"] and f"unknown_field:{extra}" in result["errors"]


def test_profile_deletion_request_forces_private():
    result = lfg.validate_profile({**VALID_PROFILE, "visibility": "public",
                                   "deletion_requested_at": "2026-12-26T12:00:00+09:00"})
    assert result["ok"] and result["profile"]["visibility"] == "private"
    # DB 제약도 같은 규칙: deletion_requested_at is null or visibility='private'
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    assert "deletion_requested_at is null or visibility = 'private'" in low


def test_profile_visibility_enum():
    assert not lfg.validate_profile({**VALID_PROFILE, "visibility": "world"})["ok"]
    for vis in lfg.VISIBILITIES:
        assert lfg.validate_profile({**VALID_PROFILE, "visibility": vis})["ok"]


def test_validate_report_reasons():
    for reason in lfg.REPORT_REASONS:
        assert lfg.validate_report({"reason": reason})["ok"]
    assert not lfg.validate_report({"reason": "nope"})["ok"]
    assert not lfg.validate_report({"reason": "spam", "email": "a@b.com"})["ok"]


# ===========================================================================
# 4. 만료 자동 제외
# ===========================================================================
def test_effective_status_expired_boundary_inclusive():
    post = make_post("host_1", ttl_minutes=30)
    expires = lfg.parse_dt(post["expires_at"])
    assert lfg.effective_status(post, expires - timedelta(seconds=1)) == "open"
    assert lfg.effective_status(post, expires) == "expired"      # 정각 포함
    assert lfg.effective_status(post, expires + timedelta(minutes=1)) == "expired"


def test_visible_posts_excludes_expired():
    fresh = make_post("host_1", ttl_minutes=120)
    soon = make_post("host_2", ttl_minutes=30)
    later = NOW + timedelta(minutes=30)
    ids = [p["id"] for p in lfg.visible_posts([fresh, soon], "viewer_1", later)]
    assert fresh["id"] in ids and soon["id"] not in ids
    ids_before = [p["id"] for p in lfg.visible_posts([fresh, soon], "viewer_1", NOW)]
    assert soon["id"] in ids_before


def test_visible_posts_excludes_removed_and_closed_and_report3():
    open_post = make_post("host_1")
    removed = make_post("host_2"); removed["status"] = "removed"
    closed = make_post("host_3"); closed["status"] = "closed"
    reported = make_post("host_4"); reported["report_count"] = 3
    ids = [p["id"] for p in lfg.visible_posts([open_post, removed, closed, reported], "viewer_1", NOW)]
    assert ids == [open_post["id"]]


def test_visible_posts_game_filter_and_order():
    older = make_post("host_1", now=NOW - timedelta(minutes=10), game_slug="lol")
    newer = make_post("host_2", now=NOW, game_slug="tft")
    ids = [p["id"] for p in lfg.visible_posts([older, newer], "viewer_1", NOW)]
    assert ids == [newer["id"], older["id"]]
    only_tft = [p["id"] for p in lfg.visible_posts([older, newer], "viewer_1", NOW, game_slug="tft")]
    assert only_tft == [newer["id"]]


# ===========================================================================
# 5. 신고 — 3명 자동 숨김 · 중복 · 자기 신고
# ===========================================================================
def test_report_auto_removed_at_third_distinct_reporter():
    posts = [make_post("host_1", slots_total=3)]
    reports: list[dict] = []
    post_id = posts[0]["id"]

    r1 = lfg.report_post(posts, reports, post_id, "viewer_1", "spam", NOW)
    assert r1["ok"] and r1["report_count"] == 1 and r1["status"] == "open" and not r1["auto_removed"]
    r2 = lfg.report_post(posts, reports, post_id, "viewer_2", "abuse", NOW)
    assert r2["report_count"] == 2 and r2["status"] == "open" and not r2["auto_removed"]
    assert posts[0]["id"] in [p["id"] for p in lfg.visible_posts(posts, "viewer_9", NOW)]

    r3 = lfg.report_post(posts, reports, post_id, "viewer_3", "scam", NOW)
    assert r3["report_count"] == 3 and r3["status"] == "removed" and r3["auto_removed"]
    assert posts[0]["status"] == "removed" and posts[0]["report_count"] == 3
    assert post_id not in [p["id"] for p in lfg.visible_posts(posts, "viewer_9", NOW)]


def test_duplicate_reporter_counted_once():
    posts = [make_post("host_1", slots_total=3)]
    reports: list[dict] = []
    post_id = posts[0]["id"]
    lfg.report_post(posts, reports, post_id, "viewer_1", "spam", NOW)
    for _ in range(5):
        dup = lfg.report_post(posts, reports, post_id, "viewer_1", "abuse", NOW)
        assert dup["ok"] and dup["duplicate"] and dup["report_count"] == 1
    assert posts[0]["status"] == "open" and len(reports) == 1


def test_self_report_rejected():
    posts = [make_post("host_1")]
    reports: list[dict] = []
    events: list[dict] = []
    result = lfg.report_post(posts, reports, posts[0]["id"], "HOST_1", "spam", NOW, events)
    assert result["ok"] is False and result["code"] == "self_report"
    assert reports == [] and posts[0]["report_count"] == 0
    assert events and events[-1]["type"] == "rejected_report"


def test_report_invalid_reason_and_missing_post():
    posts = [make_post("host_1")]
    reports: list[dict] = []
    assert lfg.report_post(posts, reports, posts[0]["id"], "viewer_1", "bogus", NOW)["code"] == "invalid_reason"
    assert lfg.report_post(posts, reports, "lfg_missing0000", "viewer_1", "spam", NOW)["code"] == "not_found"
    assert lfg.report_post(posts, reports, posts[0]["id"], "x", "spam", NOW)["code"] == "invalid_handle"


def test_report_on_expired_or_removed_post_closed():
    posts = [make_post("host_1", ttl_minutes=30)]
    reports: list[dict] = []
    later = NOW + timedelta(minutes=30)
    result = lfg.report_post(posts, reports, posts[0]["id"], "viewer_1", "spam", later)
    assert result["ok"] is False and result["code"] == "post_closed"
    assert reports == []


# ===========================================================================
# 6. 차단 — 양방향 제외
# ===========================================================================
def test_block_bidirectional_visibility_filter():
    a_post = make_post("alice_1")
    b_post = make_post("bob_01")
    c_post = make_post("carol_1")
    posts = [a_post, b_post, c_post]
    blocks: list[dict] = []
    assert lfg.block_user(blocks, "alice_1", "bob_01", NOW)["ok"]

    # 차단한 사람(alice) → bob 글 안 보임
    assert b_post["id"] not in [p["id"] for p in lfg.visible_posts(posts, "alice_1", NOW, blocks=blocks)]
    # 차단당한 사람(bob) → alice 글도 안 보임(양방향)
    assert a_post["id"] not in [p["id"] for p in lfg.visible_posts(posts, "bob_01", NOW, blocks=blocks)]
    # 제3자(carol)·자기 자신은 그대로
    assert {a_post["id"], b_post["id"], c_post["id"]} == {p["id"] for p in lfg.visible_posts(posts, "carol_1", NOW, blocks=blocks)}
    assert a_post["id"] in [p["id"] for p in lfg.visible_posts(posts, "alice_1", NOW, blocks=blocks)]
    assert b_post["id"] in [p["id"] for p in lfg.visible_posts(posts, "bob_01", NOW, blocks=blocks)]
    # 로그인 안 한 조회자(viewer 없음)는 차단 필터 없음
    assert len(lfg.visible_posts(posts, "", NOW, blocks=blocks)) == 3


def test_block_user_self_and_duplicate():
    blocks: list[dict] = []
    assert lfg.block_user(blocks, "alice_1", "alice_1", NOW)["code"] == "self_block"
    assert lfg.block_user(blocks, "alice_1", "bad handle!", NOW)["code"] == "invalid_handle"
    assert lfg.block_user(blocks, "alice_1", "bob_01", NOW)["ok"]
    dup = lfg.block_user(blocks, "alice_1", "bob_01", NOW)
    assert dup["ok"] and dup["duplicate"] and len(blocks) == 1


# ===========================================================================
# 7. 동시 정원 초과 방지
# ===========================================================================
def test_join_slot_last_seat_concurrent_compare_and_set():
    post = make_post("host_1", slots_total=2, slots_filled=1)
    posts = [post]
    first = lfg.join_slot(posts, post["id"], 1, "viewer_1", NOW)
    second = lfg.join_slot(posts, post["id"], 1, "viewer_2", NOW)
    assert first["ok"] and first["code"] == "joined"
    assert first["post"]["slots_filled"] == 2 and first["post"]["status"] == "full"
    assert not second["ok"] and second["code"] == "full"
    assert post["slots_filled"] == 2 and post["slots_filled"] <= post["slots_total"]


def test_join_slot_stale_expected_conflict():
    post = make_post("host_1", slots_total=4, slots_filled=1)
    posts = [post]
    assert lfg.join_slot(posts, post["id"], 1, "viewer_1", NOW)["ok"]
    stale = lfg.join_slot(posts, post["id"], 1, "viewer_2", NOW)
    assert not stale["ok"] and stale["code"] == "conflict"
    assert post["slots_filled"] == 2


def test_join_slot_blocked_self_expired_closed():
    post = make_post("host_1", slots_total=3, slots_filled=1, ttl_minutes=30)
    posts = [post]
    blocks: list[dict] = []
    lfg.block_user(blocks, "viewer_1", "host_1", NOW)
    assert lfg.join_slot(posts, post["id"], 1, "viewer_1", NOW, blocks)["code"] == "blocked"
    lfg.block_user(blocks, "host_1", "viewer_2", NOW)
    assert lfg.join_slot(posts, post["id"], 1, "viewer_2", NOW, blocks)["code"] == "blocked"
    assert lfg.join_slot(posts, post["id"], 1, "host_1", NOW)["code"] == "self"
    assert lfg.join_slot(posts, post["id"], 1, "viewer_3", NOW + timedelta(minutes=30))["code"] == "expired"
    post["status"] = "closed"
    assert lfg.join_slot(posts, post["id"], 1, "viewer_3", NOW)["code"] == "closed"
    assert lfg.join_slot(posts, "lfg_missing0000", 1, "viewer_3", NOW)["code"] == "not_found"


def test_join_slot_never_exceeds_total_under_many_attempts():
    post = make_post("host_1", slots_total=3, slots_filled=1)
    posts = [post]
    expected = 1
    joined = 0
    for i in range(10):
        result = lfg.join_slot(posts, post["id"], expected, f"viewer_{i}", NOW)
        if result["ok"]:
            joined += 1
            expected = post["slots_filled"]
        assert post["slots_filled"] <= post["slots_total"]
    assert joined == 2 and post["status"] == "full" and post["slots_filled"] == 3


# ===========================================================================
# 8. 만료 자동 청소 · 보관 기간
# ===========================================================================
def test_cleanup_marks_expired_and_purges_after_retention():
    soon = make_post("host_1", ttl_minutes=30)         # 30분 뒤 만료
    long_lived = make_post("host_2", ttl_minutes=1440) # 24시간 뒤 만료
    posts = [soon, long_lived]

    remaining, stats = lfg.cleanup_expired(posts, NOW + timedelta(minutes=31))
    assert soon["id"] in stats["expired_now"]
    assert soon["status"] == "expired"
    assert long_lived["status"] == "open"
    assert stats["purged"] == [] and len(remaining) == 2

    # 보관 기간(7일) 경과 후: soon 은 삭제, long_lived(만료 24h 뒤 + 6일 남음)는 유지
    later = NOW + timedelta(days=7, hours=1)
    remaining2, stats2 = lfg.cleanup_expired(remaining, later)
    assert soon["id"] in stats2["purged"]
    assert long_lived["id"] not in stats2["purged"]
    assert [p["id"] for p in remaining2] == [long_lived["id"]]


def test_cleanup_retention_boundary_inclusive():
    post = make_post("host_1", ttl_minutes=30)
    expires = lfg.parse_dt(post["expires_at"])
    # expires_at == now - 7일 → 삭제(<=)
    remaining, stats = lfg.cleanup_expired([post], expires + timedelta(days=7))
    assert post["id"] in stats["purged"] and remaining == []
    # 1초 전 → 유지(expired 전환만)
    post2 = make_post("host_1", ttl_minutes=30)
    remaining2, stats2 = lfg.cleanup_expired([post2], expires + timedelta(days=7) - timedelta(seconds=1))
    assert post2["id"] not in stats2["purged"] and post2["id"] in stats2["expired_now"]
    assert len(remaining2) == 1


def test_cleanup_keeps_removed_within_retention_and_active_future():
    removed = make_post("host_1", ttl_minutes=120); removed["status"] = "removed"
    active = make_post("host_2", ttl_minutes=120)
    remaining, stats = lfg.cleanup_expired([removed, active], NOW + timedelta(hours=3))
    assert stats["purged"] == [] and len(remaining) == 2
    assert lfg.effective_status(active, NOW + timedelta(hours=3)) == "expired"
    assert active["status"] == "expired"


def test_cleanup_retention_out_of_range_rejected_in_sql():
    low = lfg._norm(lfg._strip_sql_comments(read(MIGRATION)))
    assert "p_retention > interval '30 days'" in low


# ===========================================================================
# 9. 악성 유저 쿨다운
# ===========================================================================
def _auto_remove(posts, reports, events, post, now, prefix):
    for i in range(3):
        lfg.report_post(posts, reports, post["id"], f"{prefix}_{i}", "abuse", now, events)


def test_author_cooldown_after_two_auto_removed_posts():
    posts: list[dict] = []
    reports: list[dict] = []
    events: list[dict] = []
    posts.append(make_post("bad_actor", ttl_minutes=60))
    posts.append(make_post("bad_actor", ttl_minutes=60))
    assert lfg.can_post(events, "bad_actor", NOW)["allowed"] is True

    _auto_remove(posts, reports, events, posts[0], NOW, "r0")
    assert lfg.can_post(events, "bad_actor", NOW)["allowed"] is True  # 1건은 아직 허용

    _auto_remove(posts, reports, events, posts[1], NOW + timedelta(minutes=5), "r1")
    cd = lfg.can_post(events, "bad_actor", NOW + timedelta(minutes=10))
    assert cd["allowed"] is False and cd["code"] == "cooldown"
    assert lfg.author_cooldown(events, "bad_actor", NOW + timedelta(minutes=10))["active"] is True
    # 다른 사용자는 영향 없음
    assert lfg.can_post(events, "good_user", NOW + timedelta(minutes=10))["allowed"] is True


def test_cooldown_window_and_expiry_24h():
    posts: list[dict] = []
    reports: list[dict] = []
    events: list[dict] = []
    for i in range(2):
        p = make_post("bad_actor", now=NOW - timedelta(hours=30), ttl_minutes=60)
        posts.append(p)
    # 24시간 창 밖의 자동 숨김은 쿨다운에 영향 없음
    lfg.report_post(posts, reports, posts[0]["id"], "r_0", "abuse", NOW - timedelta(hours=30), events)
    lfg.report_post(posts, reports, posts[1]["id"], "r_1", "abuse", NOW - timedelta(hours=30), events)
    events[:] = [{"type": "auto_removed", "handle": "bad_actor", "post_id": posts[0]["id"],
                  "at": lfg.to_iso(NOW - timedelta(hours=30))},
                 {"type": "auto_removed", "handle": "bad_actor", "post_id": posts[1]["id"],
                  "at": lfg.to_iso(NOW - timedelta(hours=30))}]
    assert lfg.can_post(events, "bad_actor", NOW)["allowed"] is True  # 창(24h) 밖

    # 최근(24h 이내) 2건 → 24h 쿨다운, 이후 해제
    events2 = [
        {"type": "auto_removed", "handle": "bad_actor", "post_id": "p1", "at": lfg.to_iso(NOW - timedelta(hours=1))},
        {"type": "auto_removed", "handle": "bad_actor", "post_id": "p2", "at": lfg.to_iso(NOW)},
    ]
    blocked = lfg.can_post(events2, "bad_actor", NOW + timedelta(hours=1))
    assert blocked["allowed"] is False
    assert blocked["until"] == lfg.to_iso(NOW + timedelta(hours=24))
    assert lfg.can_post(events2, "bad_actor", NOW + timedelta(hours=25))["allowed"] is True


def test_reporter_cooldown_after_repeated_rejected_reports():
    events = [
        {"type": "rejected_report", "handle": "spam_reporter", "code": "self_report",
         "at": lfg.to_iso(NOW - timedelta(hours=2))},
        {"type": "rejected_report", "handle": "spam_reporter", "code": "not_found",
         "at": lfg.to_iso(NOW - timedelta(hours=1))},
        {"type": "rejected_report", "handle": "spam_reporter", "code": "self_report",
         "at": lfg.to_iso(NOW)},
    ]
    assert lfg.reporter_cooldown(events, "spam_reporter", NOW)["active"] is True
    assert lfg.reporter_cooldown(events, "other_user", NOW)["active"] is False


# ===========================================================================
# 10. CLI — self-test · state · audit-sql
# ===========================================================================
def test_cli_self_test_json():
    out = subprocess.run([sys.executable, str(SCRIPT), "--self-test", "--json"],
                         capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    assert data["ok"] is True
    for check in ("expired_excluded", "report_3_auto_removed", "pii_blocked", "xss_blocked",
                  "block_bidirectional", "join_compare_and_set", "cleanup_expire_and_purge",
                  "author_cooldown", "self_report_rejected", "duplicate_report_ignored"):
        assert check in data["checks"]


def test_cli_audit_sql_json():
    out = subprocess.run([sys.executable, str(SCRIPT), "--audit-sql", "--json"],
                         capture_output=True, text=True, cwd=ROOT)
    assert out.returncode == 0, out.stdout + out.stderr
    data = json.loads(out.stdout)
    assert data["ok"] is True and data["findings"] == []
    assert sorted(data["tables"]) == ["gamer_profiles", "lfg_posts", "lfg_reports", "user_blocks"]


def test_cli_state_json_cleanup_and_visibility(tmp_path):
    soon = make_post("host_1", ttl_minutes=30)
    live = make_post("host_2", ttl_minutes=120)
    dismissed = make_post("host_3", ttl_minutes=120); dismissed["status"] = "removed"
    state = {"posts": [soon, live, dismissed], "reports": [], "blocks": []}
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps(state), encoding="utf-8")

    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--state", str(state_file),
         "--now", "2026-12-26T12:31:00+09:00", "--viewer", "viewer_1", "--json"],
        capture_output=True, text=True, cwd=ROOT,
    )
    assert out.returncode == 0, out.stderr
    data = json.loads(out.stdout)
    assert data["ok"] is True
    assert soon["id"] in data["cleanup"]["expired_now"]
    assert data["visible_ids"] == [live["id"]]
    assert data["remaining"] == 3


# ===========================================================================
# 11. Next.js API 라우트 초안 — 계약 검증
# ===========================================================================
def test_api_routes_and_libs_exist():
    for path in (API_LFG, API_REPORT, API_PROFILE, SAFETY_TS, SERVICE_TS):
        assert path.exists(), path


def test_service_client_is_service_role_only():
    service = read(SERVICE_TS)
    assert "SUPABASE_SERVICE_ROLE_KEY" in service
    assert "persistSession: false" in service
    assert "NEXT_PUBLIC_SUPABASE_ANON_KEY" not in service
    for route in (API_LFG, API_REPORT, API_PROFILE):
        text = read(route)
        assert "createServiceClient" in text
        assert "NEXT_PUBLIC_SUPABASE_ANON_KEY" not in text
        assert "SUPABASE_SERVICE_ROLE_KEY" not in text  # 키 직접 읽기는 lib/supabase/service.ts 한 곳만
        assert re.search(r"supabase\s*\.\s*(from|rpc)\(", text), route.name


def test_lfg_route_contract():
    text = read(API_LFG)
    assert 'runtime = "nodejs"' in text
    assert '"Cache-Control": "no-store"' in text
    assert 'rpc("lfg_list_visible"' in text
    assert 'rpc("lfg_join_slot"' in text
    assert "validateLfgInput" in text and "buildLfgRow" in text
    assert "AUTHOR_REMOVED_LIMIT" in text and "429" in text          # 악성 쿨다운
    assert "409" in text                                              # 동시 선점 충돌
    assert "201" in text                                              # 생성 성공
    assert "pii_blocked" in text and "xss_blocked" in text            # 400 PII/XSS
    assert "422" in text                                              # 필드 검증 실패
    assert 'eq("status", "removed")' in text
    assert "x-nexa-handle" in text


def test_report_route_contract():
    text = read(API_REPORT)
    assert 'rpc("lfg_report_post"' in text
    assert "validateReportInput" in text
    assert "UUID_RE" in text
    assert 'case "self_report"' in text and "403" in text
    assert 'case "not_found"' in text and "404" in text
    assert 'case "post_closed"' in text and "409" in text
    assert 'case "duplicate_report"' in text and "200" in text
    assert "autoRemoved" in text
    assert "201" in text
    assert "params: Promise<{ id: string }>" in text                # Next 15 async params


def test_profile_route_contract():
    text = read(API_PROFILE)
    assert "validateProfileInput" in text and "buildProfileRow" in text
    assert 'upsert(row, { onConflict: "handle" })' in text
    assert "handle_mismatch" in text and "403" in text
    assert "forbidden" in text                                         # 타인 프로필 조회 금지(초안)
    assert "pii_blocked" in text and "xss_blocked" in text
    assert "PROFILE_COLUMNS" in text
    # PII 컬럼을 select 목록에 넣지 않는다
    assert "display_name, pinned_game, favorite_games, daily_routine, platform_tags" in text
    assert "email" not in text.lower()
    assert "phone" not in text.lower()


def test_safety_ts_constants_match_python():
    ts = read(SAFETY_TS)

    def extract_array(name: str) -> list[str]:
        m = re.search(rf"export const {name} = \[(.*?)\] as const;", ts, re.S)
        assert m, name
        return re.findall(r'"([^"]+)"', m.group(1))

    assert tuple(extract_array("GAME_SLUGS")) == lfg.GAME_SLUGS
    assert tuple(extract_array("PLATFORM_TAGS")) == lfg.PLATFORM_TAGS
    assert tuple(extract_array("PURPOSE_TAGS")) == lfg.PURPOSE_TAGS
    assert tuple(extract_array("REPORT_REASONS")) == lfg.REPORT_REASONS
    assert tuple(extract_array("VISIBILITIES")) == lfg.VISIBILITIES
    for name, value in (("TTL_MIN_MINUTES", 30), ("TTL_DEFAULT_MINUTES", 120),
                        ("SLOTS_MIN", 2), ("SLOTS_MAX", 10), ("REPORT_REMOVE_THRESHOLD", 3),
                        ("AUTHOR_REMOVED_LIMIT", 2), ("COOLDOWN_WINDOW_HOURS", 24)):
        assert re.search(rf"export const {name} = {value};", ts), name
    assert re.search(r"export const TTL_MAX_MINUTES = 24 \* 60;", ts)
    assert "HANDLE_RE = /^[a-z0-9_]{3,24}$/" in ts
    assert "REGION_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/" in ts


def test_safety_ts_has_pii_and_xss_patterns():
    ts = read(SAFETY_TS)
    for token in ("email", "phone_kr", "phone_intl", "rrn", "card", "account", "url", "contact_link",
                  "html_tag", "script_close", "js_scheme", "data_html", "event_handler"):
        assert token in ts, token
    assert "export function validateLfgInput" in ts
    assert "export function validateReportInput" in ts
    assert "export function validateProfileInput" in ts
    assert "unknown_field" in ts


# ===========================================================================
# 12. 설계 문서 · 산출물 목록
# ===========================================================================
def test_design_doc_exists_with_required_sections():
    assert DOC.exists()
    text = read(DOC)
    for heading in ("## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "## 6.", "## 7.", "## 8."):
        assert heading in text, heading
    for keyword in ("lfg_posts", "gamer_profiles", "lfg_reports", "user_blocks",
                    "cleanup_lfg_posts", "lfg_list_visible", "lfg_join_slot", "lfg_report_post",
                    "RLS", "service_role", "PENDING", "미검증"):
        assert keyword in text, keyword


def test_design_doc_lists_all_deliverables():
    text = read(DOC)
    for path in ("nextjs-app/supabase/migrations/003_lfg_and_profiles.sql",
                 "scripts/lfg_safety_and_cleanup.py",
                 "nextjs-app/src/app/api/lfg/route.ts",
                 "nextjs-app/src/app/api/lfg/[id]/report/route.ts",
                 "nextjs-app/src/app/api/profile/sync/route.ts",
                 "nextjs-app/src/lib/lfg/safety.ts",
                 "tests/144a/test_144a_lfg_and_profiles.py"):
        assert path in text, path
