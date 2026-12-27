"""174-A: `docs/174a-supabase-backup-and-rollback.md` — Supabase 백업 · 001~006 롤백 · Google Sheets 장애 복구 런북 검증.

    python3 -m pytest tests/174a/test_174a_rollback_runbook.py -q

검증 범위
  · 실제 저장소 SQL 파일(001·003·004·005, `supabase/migrations/143a_ugc_tips.sql`)에서 뽑은 객체 이름
    (테이블·뷰·함수·트리거·정책)이 런북의 롤백 SQL 에 빠짐없이 `drop ... if exists` 로 적혀 있는지.
  · 006 은 기준 source 에 없고 PR #316(173-A) 전용임을 문서가 사실대로 밝히는지(브랜치가 있을 때만 객체 대조).
  · 002 는 결번임을 밝히는지.
  · 백업 절차(pg_dump·pg_restore --list·sha256sum) 와 적용 순서·사후 검증 SQL 이 있는지.
  · Google Sheets 장애 복구: 실제 코드의 상태값(`stale_cache_fallback`·`cold_start_upstream_failure`·
    `not_connected_mock_contract_only`·`upstream_timeout`·`upstream_5xx`·`upstream_invalid_payload`·
    `upstream_error`·`127a-ops-log-v1`)과 `/api/health`·`cms_cache_sim.py` 이 문서에 있는지.
  · 문서가 "실행하지 않았다"를 정직하게 밝히고 비밀값 패턴(긴 토큰·키)을 담지 않는지.

외부 네트워크 0.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "174a-supabase-backup-and-rollback.md"
MIG_DIR = ROOT / "nextjs-app" / "supabase" / "migrations"
UGC_TIPS = ROOT / "supabase" / "migrations" / "143a_ugc_tips.sql"


@pytest.fixture(scope="module")
def doc() -> str:
    assert DOC.is_file(), f"런북이 없습니다: {DOC}"
    return DOC.read_text(encoding="utf-8")


def _sql_without_comments(path: Path) -> str:
    return "\n".join(line for line in path.read_text(encoding="utf-8").splitlines()
                     if not line.strip().startswith("--"))


def _objects(sql: str) -> dict[str, set[str]]:
    """SQL 에서 만든 public 객체 이름을 추출한다(주석 제거본 기준)."""
    tables = set(re.findall(r"create table if not exists\s+(?:public\.)?(\w+)", sql, re.I))
    views = set(re.findall(r"create or replace view\s+(?:public\.)?(\w+)", sql, re.I))
    funcs = set(re.findall(r"create or replace function\s+(?:public\.)?(\w+)\s*\(", sql, re.I))
    triggers = set(re.findall(r"create trigger\s+(\w+)", sql, re.I))
    policies = set(re.findall(r"create policy\s+(\w+)", sql, re.I))
    return {"tables": tables, "views": views, "functions": funcs,
            "triggers": triggers, "policies": policies}


BASE_MIGRATIONS = [
    MIG_DIR / "001_init_production.sql",
    MIG_DIR / "003_lfg_and_profiles.sql",
    MIG_DIR / "004_lfg_realtime_and_manner.sql",
    MIG_DIR / "005_gamer_identity_cards.sql",
]


def test_base_migration_files_exist_and_002_is_absent():
    for p in BASE_MIGRATIONS:
        assert p.is_file(), p
    assert not list(MIG_DIR.glob("002*")), "002 마이그레이션이 생겼다면 런북·테스트를 갱신해야 한다"
    assert UGC_TIPS.is_file()


@pytest.mark.parametrize("path", BASE_MIGRATIONS + [UGC_TIPS], ids=lambda p: p.name)
def test_every_created_object_has_a_drop_in_the_runbook(doc: str, path: Path):
    objs = _objects(_sql_without_comments(path))
    missing: list[str] = []
    for name in sorted(objs["tables"]):
        if f"drop table if exists public.{name}" not in doc and f"drop table if exists {name}" not in doc:
            missing.append(f"table {name}")
    for name in sorted(objs["views"]):
        if f"drop view if exists public.{name}" not in doc:
            missing.append(f"view {name}")
    for name in sorted(objs["functions"]):
        if not re.search(rf"drop function if exists public\.{re.escape(name)}\s*\(", doc):
            missing.append(f"function {name}")
    for name in sorted(objs["triggers"]):
        if not re.search(rf"drop trigger if exists {re.escape(name)}\b", doc):
            missing.append(f"trigger {name}")
    for name in sorted(objs["policies"]):
        if not re.search(rf"drop policy if exists {re.escape(name)}\b", doc):
            missing.append(f"policy {name}")
    assert not missing, f"{path.name} 객체가 롤백 SQL 에 없음: {missing}"


def test_runbook_names_every_base_table_view_function_in_inventory(doc: str):
    for path in BASE_MIGRATIONS:
        objs = _objects(_sql_without_comments(path))
        for kind in ("tables", "views", "functions", "triggers", "policies"):
            for name in objs[kind]:
                assert name in doc, f"{path.name} 의 {kind} {name} 이 런북 어디에도 없다"


def test_006_is_documented_as_pr316_only(doc: str):
    assert "006_analytics_dimensions.sql" in doc
    assert "173-A" in doc and "PR #316" in doc
    assert "d6fb7c82" in doc
    # 기준 source 에 006 파일이 없다는 사실과 일치해야 한다(있으면 문서를 다시 봐야 함)
    assert not (MIG_DIR / "006_analytics_dimensions.sql").exists() or "PR #316" in doc
    for token in ("page_views_device_class_allowed", "search_events_game_slug_format",
                  "search_events_game_slug_created_idx", "device_class", "game_slug"):
        assert token in doc, f"006 객체/컬럼 {token} 누락"


def test_006_objects_match_pr316_branch_when_available(doc: str):
    try:
        proc = subprocess.run(
            ["git", "show", "origin/feat/173a-analytics-dimensions-006:nextjs-app/supabase/migrations/006_analytics_dimensions.sql"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=20)
    except Exception:  # pragma: no cover
        pytest.skip("git 사용 불가")
    if proc.returncode != 0 or not proc.stdout.strip():
        pytest.skip("PR #316 브랜치를 볼 수 없는 환경(얕은 클론 등)")
    sql = "\n".join(l for l in proc.stdout.splitlines() if not l.strip().startswith("--"))
    for col in re.findall(r"add column if not exists\s+(\w+)", sql, re.I):
        assert col in doc, f"006 컬럼 {col} 이 런북에 없음"
    for con in re.findall(r"add constraint\s+(\w+)", sql, re.I):
        assert con in doc, f"006 제약 {con} 이 런북에 없음"
    for idx in re.findall(r"create index if not exists\s+(\w+)", sql, re.I):
        assert f"drop index if exists public.{idx}" in doc, f"006 인덱스 {idx} 롤백 drop 누락"


def test_002_gap_is_stated(doc: str):
    assert "002" in doc
    assert "결번" in doc or "없음" in doc


def test_backup_procedure_present(doc: str):
    assert "pg_dump" in doc
    assert "--schema=public" in doc
    assert "--format=custom" in doc
    assert "pg_restore --list" in doc
    assert "sha256sum" in doc
    assert "backups/" in doc
    assert "PITR" in doc
    assert "커밋하지 않는다" in doc or "커밋 금지" in doc


def test_apply_order_and_post_verification(doc: str):
    for name in ("001_init_production.sql", "003_lfg_and_profiles.sql",
                 "004_lfg_realtime_and_manner.sql", "005_gamer_identity_cards.sql"):
        assert name in doc
    assert "information_schema.columns" in doc
    assert "pg_policies" in doc
    assert "pg_trigger" in doc
    assert "relrowsecurity" in doc
    assert "[검증 SQL]" in doc


def test_rollback_order_is_reverse_and_mentions_cron_and_publication(doc: str):
    assert "역순" in doc
    assert "cron.unschedule" in doc and "nexa_lfg_expire_cleanup" in doc
    assert "alter publication supabase_realtime drop table public.lfg_posts" in doc
    assert "drop policy if exists nexa_lfg_feed_read on realtime.messages" in doc
    assert "drop function if exists public.lfg_manner_vote(uuid, text, text, timestamptz)" in doc
    assert "drop function if exists public.nexa_contains_pii(text)" in doc
    # 앱 롤백 순서(006 은 앱을 먼저 되돌린다)
    assert "game_slug" in doc and "device_class" in doc
    assert "앱" in doc and "롤백" in doc


def test_sheets_failure_recovery_uses_real_code_values(doc: str):
    for token in ("stale_cache_fallback", "cold_start_upstream_failure", "not_connected_mock_contract_only",
                  "upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error",
                  "cache_hit_fresh", "upstream_refresh_ok", "127a-ops-log-v1",
                  "/api/health", "cms_cache_sim.py", "validate_missions_sheet.py",
                  "validate_ananta_missions_sheet.py", "ananta_sheet_connector_check.py",
                  "nextjs-app/src/lib/sheets.ts"):
        assert token in doc, f"Sheets 장애 복구 항목 {token} 누락"
    # 실제 코드 상수와 대조 (문서가 코드와 어긋나지 않는지)
    sheets_ts = (ROOT / "nextjs-app" / "src" / "lib" / "sheets.ts").read_text(encoding="utf-8")
    types_ts = (ROOT / "nextjs-app" / "src" / "lib" / "types.ts").read_text(encoding="utf-8")
    for value in ("stale_cache_fallback", "cold_start_upstream_failure"):
        assert f'"{value}"' in sheets_ts
    for value in ("upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error"):
        assert f'"{value}"' in types_ts
    assert "127a-ops-log-v1" in types_ts


def test_doc_declares_unverified_and_has_no_secrets(doc: str):
    assert "미검증" in doc
    assert "실행하지 않았다" in doc
    # 비밀값 패턴(긴 base64/JWT/ postgres 비밀번호 하드코딩)이 없어야 한다
    assert not re.search(r"eyJ[A-Za-z0-9_-]{20,}", doc)          # JWT
    assert not re.search(r"postgresql://postgres:[^<\s'\"]+@", doc)  # 비밀번호 하드코딩
    assert "<DB_PASSWORD>" in doc and "<project-ref>" in doc      # 자리표시자만
