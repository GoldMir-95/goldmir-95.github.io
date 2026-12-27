"""160-A — `docs/160a-day1-ops-kit/analytics_day1.sql` 정적 검증 (pglast · 실제 마이그레이션 스키마 대조).

    python3 -m pytest tests/160a/test_160a_analytics_sql.py -q

검증 범위
---------
1) pglast 로 **SELECT 1문** 파싱 · 쓰기 토큰(INSERT/UPDATE/DELETE/DDL/GRANT …) 0.
2) 실제 `nextjs-app/supabase/migrations/001_init_production.sql` 의 테이블·컬럼만 참조한다
   (public.page_views · public.search_events 외 테이블 0 · 테이블 별칭의 컬럼 참조가 스키마 컬럼에 실존).
3) 5종 섹션(1_daily_uv_pv · 2_referrer_channels · 3_top_guides · 4_zero_result_queries ·
   5_research_rate_cohort)과 data jsonb 키 · 내부 기준 200명/15.0% 해석 · 14일 KST 창 경계 ·
   is_test/results<0 제외 · 모바일 비중 null(스키마에 기기 컬럼 없음) 처리가 들어 있다.
4) `$1` 바인딩 없이 Supabase SQL Editor 에서 그대로 실행 가능한 파라미터(report_date) 구조다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pglast = pytest.importorskip("pglast")

ROOT = Path(__file__).resolve().parents[2]
SQL_PATH = ROOT / "docs" / "160a-day1-ops-kit" / "analytics_day1.sql"
MIGRATION = ROOT / "nextjs-app" / "supabase" / "migrations" / "001_init_production.sql"

SECTIONS = ["1_daily_uv_pv", "2_referrer_channels", "3_top_guides", "4_zero_result_queries",
            "5_research_rate_cohort"]


def read_sql() -> str:
    return SQL_PATH.read_text(encoding="utf-8")


def strip_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def parse_tree(sql: str) -> dict:
    return json.loads(pglast.parser.parse_sql_json(sql))


def migration_columns(table: str) -> set[str]:
    """001 마이그레이션의 create table 문에서 컬럼 이름 집합을 뽑는다 (pglast AST)."""
    tree = parse_tree(MIGRATION.read_text(encoding="utf-8"))
    for item in tree["stmts"]:
        node = item["stmt"]
        if "CreateStmt" not in node:
            continue
        create = node["CreateStmt"]
        rel = create["relation"]
        if rel.get("relname") != table:
            continue
        return {el["ColumnDef"]["colname"] for el in create.get("tableElts", []) if "ColumnDef" in el}
    raise AssertionError(f"{table} create table 문을 001 마이그레이션에서 찾지 못했습니다")


def walk_nodes(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk_nodes(v)
    elif isinstance(node, list):
        for x in node:
            yield from walk_nodes(x)


def collect_column_refs(tree: dict) -> list[list[str]]:
    """ColumnRef 필드 이름 목록(예: ['e', 'browser_id'] → ['e', 'browser_id'], ['pv'] → ['pv'])."""
    out: list[list[str]] = []
    for n in walk_nodes(tree):
        if "ColumnRef" in n:
            fields = []
            for f in n["ColumnRef"].get("fields", []):
                fv = next(iter(f.values()))
                fields.append(fv.get("sval") if isinstance(fv, dict) else str(fv))
            if fields:
                out.append(fields)
    return out


@pytest.fixture(scope="module")
def sql() -> str:
    assert SQL_PATH.exists(), "docs/160a-day1-ops-kit/analytics_day1.sql 이 없습니다"
    return read_sql()


@pytest.fixture(scope="module")
def tree(sql) -> dict:
    return parse_tree(sql)


class TestAnalyticsDay1Sql:
    def test_single_select_statement(self, sql, tree):
        stmts = tree["stmts"]
        assert len(stmts) == 1, f"SELECT 1문이어야 합니다 (현재 {len(stmts)}문)"
        assert "SelectStmt" in stmts[0]["stmt"]
        assert sql.rstrip().endswith(";")

    def test_read_only_no_write_tokens(self, sql):
        body = strip_comments(sql)
        for kw in ("insert", "update", "delete", "create", "drop", "alter", "grant", "revoke", "truncate"):
            assert not re.search(rf"\b{kw}\b", body, re.I), f"쓰기 토큰 {kw} 발견 — 읽기 전용 SELECT 만"

    def test_only_real_tables_referenced(self, tree):
        real_tables = set()
        for n in walk_nodes(tree):
            if "RangeVar" in n:
                rv = n["RangeVar"]
                if rv.get("schemaname"):
                    real_tables.add((rv["schemaname"], rv["relname"]))
        assert real_tables == {("public", "page_views"), ("public", "search_events")}, real_tables

    def test_column_refs_exist_in_migration_schema(self, tree):
        pv_cols = migration_columns("page_views")
        se_cols = migration_columns("search_events")
        assert {"browser_id", "created_at", "path", "referrer_host", "utm_source", "utm_medium", "is_test"} <= pv_cols
        assert {"id", "created_at", "session_id", "query_norm", "results", "is_test"} <= se_cols
        # no PII / device columns in the real schema (the SQL must not assume them)
        for absent in ("email", "phone", "ip", "user_agent", "is_mobile", "device", "viewport"):
            assert absent not in pv_cols | se_cols

        # 별칭 → 실제 테이블(들) — 같은 별칭 e 가 두 테이블에 쓰이므로 두 테이블의 합집합을 허용
        alias_tables: dict[str, set[str]] = {}
        for n in walk_nodes(tree):
            if "RangeVar" in n:
                rv = n["RangeVar"]
                rel = rv.get("relname")
                if rv.get("schemaname") == "public" and rel in ("page_views", "search_events"):
                    alias = (rv.get("alias") or {}).get("aliasname") or rel
                    alias_tables.setdefault(alias, set()).add(rel)

        used_source_cols: set[str] = set()
        for fields in collect_column_refs(tree):
            if len(fields) < 2:
                continue
            qualifier, col = fields[-2], fields[-1]
            if qualifier in alias_tables:
                allowed = set()
                for rel in alias_tables[qualifier]:
                    allowed |= pv_cols if rel == "page_views" else se_cols
                assert col in allowed, f"{qualifier}.{col} 가 실제 스키마 컬럼이 아닙니다 ({sorted(alias_tables[qualifier])})"
                used_source_cols.add(col)

        # 실제 원천 컬럼을 충분히 쓰고 있는지 (테이블·컬럼 정합성 확인의 최소 표본)
        assert {"browser_id", "created_at", "path", "referrer_host", "utm_source", "utm_medium",
                "is_test", "session_id", "query_norm", "results"} <= used_source_cols

    def test_five_sections_and_json_keys(self, sql):
        body = strip_comments(sql)
        positions = [body.index(f"'{s}'") for s in SECTIONS]
        assert positions == sorted(positions), "section 순서가 1→5 여야 합니다"
        # 1) 일별 UV/PV · 모바일 비중
        for key in ("'kst_date'", "'pv'", "'uv'", "'mobile_share_pct'", "'mobile_note'"):
            assert key in body, key
        # 2) 유입경로 6채널 + internal/other
        for key in ("'channel'", "'page_views'", "'unique_browsers'", "'share_pct'"):
            assert key in body, key
        for ch in ("'google'", "'naver'", "'dcinside'", "'arca_live'", "'direct'", "'utm'", "'internal'", "'other'"):
            assert ch in body, ch
        assert "goldmir-95.github.io" in body
        # 3) 인기 공략 TOP 20
        for key in ("'rank'", "'guide_slug'", "'views'", "'last_view_kst'"):
            assert key in body, key
        # 4) 결과 없는 상위 검색어 TOP 20
        for key in ("'query_norm'", "'n'", "'zero_results'", "'zero_rate_pct'", "'last_kst'", "'zero_then_researched'"):
            assert key in body, key
        # 5) 14일 KST 재검색률 코호트
        for key in ("'metric'", "'value'", "'threshold'", "'verdict'", "'note'"):
            assert key in body, key

    def test_mobile_share_is_honest_null_with_note(self, sql):
        body = strip_comments(sql)
        assert re.search(r"'mobile_share_pct'\s*,\s*null", body), "모바일 비중은 null 이어야 합니다"
        assert "기기" in body and ("컬럼 없음" in body or "컬럼이 없다" in sql)
        assert "User-Agent" in sql  # 이유(UA 미저장 원칙) 주석

    def test_kpi_thresholds_200_browsers_and_15_pct(self, sql):
        body = strip_comments(sql)
        assert "200" in body and "15.0" in body
        for verdict in ("'PASS'", "'FAIL'", "'PENDING_DATA'"):
            assert verdict in body, verdict
        assert "first_search_browsers" in body and "researched_rate_pct" in body
        assert "15.0% 이상" in sql or "15.0% 이상 PASS" in sql
        assert "200명 이상" in sql or "200명 이상 PASS" in sql
        assert "199" in sql and "14.9" in sql  # 경계값 해석 주석

    def test_14day_kst_window_and_exclusion_rules(self, sql):
        body = strip_comments(sql)
        assert "generate_series(0, 13)" in body
        assert "p.report_date - 13" in body
        assert "p.report_date + 1" in body
        assert "at time zone 'Asia/Seoul'" in body
        assert "is_test = false" in body
        assert "is_test = true" in body
        assert "results >= 0" in body
        assert "results = 0" in body
        assert "first_seen <= p.report_date - 14" in body
        assert "char_length(query_safe) >= 2" in body
        assert "rank <= 20" in body

    def test_editor_runnable_params_no_bindings(self, sql):
        body = strip_comments(sql)
        assert "$1" not in sql and "$1::date" not in sql
        assert re.search(r"select\s+\(now\(\) at time zone 'Asia/Seoul'\)::date as report_date", body)

    def test_guide_path_regex_and_pii_masking_present(self, sql):
        body = strip_comments(sql)
        assert "^/(?:ko|en|zh-hant)/guides/" in body
        assert "query_norm ~*" in body  # PII 마스킹 정규식
    def test_no_pii_columns_are_selected(self, tree):
        cols = {fields[-1] for fields in collect_column_refs(tree)}
        for banned in ("email", "phone", "ip", "user_agent", "password", "token"):
            assert banned not in cols
