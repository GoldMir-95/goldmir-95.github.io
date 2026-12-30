#!/usr/bin/env python3
"""229-A 회귀 테스트 — 운영 분석 SQL 2종 현행 스키마 검증 · 가이드 신선도 TOP 10 요약.

    python3 -m pytest tests/229a/ -v

검증 층
  1) docs/229a-guide-freshness-and-ops-sql.md — ```sql 블록 정확히 2개 · pglast 단일 SelectStmt 파싱 ·
     001~007 마이그레이션에서 뽑은 public.search_events 실제 컬럼 8열(game_slug 포함)과 전수 대조 ·
     없는 컬럼 0건 · DML/DDL 0건 · is_test = false 필터 · 14일 KST 창 · limit 20 · game_filter
  2) 가이드 신선도 TOP 10 — data/guides/*.json 28편에서 lastmod = max(updated_at, sources[].verified_at)
     로 다시 계산한 TOP 10 이 문서 표(순위·slug·제목·lastmod·출처 수)와 일치 · 전체 표는
     docs/228a-guide-lastmod-priority.md 참조(복사 없음, 행 수 10)
  3) 한계 표기 — PostgreSQL 서버 없음(정적 검증까지) 문구 · 읽기 전용(DML 없음)

검증기 함수 노드 순회·컬럼 대조는 tests/194a 의 것을 같은 규칙으로 가져왔다.
"""
from __future__ import annotations

import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"
MIGRATIONS = ROOT / "nextjs-app" / "supabase" / "migrations"
GUIDES_DIR = ROOT / "data" / "guides"
DOC_228A = ROOT / "docs" / "228a-guide-lastmod-priority.md"

try:  # 선택적 — CI 에는 설치하지 않는다(tests/requirements-dev.txt)
    import pglast  # type: ignore
except Exception:  # pragma: no cover - 환경 의존
    pglast = None


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def node_type(node) -> str:
    return type(node).__name__


def iter_nodes(node):
    yield node
    if hasattr(node, "__slots__"):
        for slot in node.__slots__:
            value = getattr(node, slot, None)
            if hasattr(value, "__slots__"):
                yield from iter_nodes(value)
            elif isinstance(value, (list, tuple)):
                for item in value:
                    if hasattr(item, "__slots__"):
                        yield from iter_nodes(item)


# ============================================================================ SQL 스키마 검증기
def schema_from_migrations() -> dict[str, set[str]]:
    """001~007 마이그레이션을 pglast 로 파싱해 두 분석 테이블의 실제 컬럼을 뽑는다."""
    import pglast

    cols: dict[str, set[str]] = {"page_views": set(), "search_events": set()}
    for path in sorted(MIGRATIONS.glob("*.sql")):
        for stmt in pglast.parse_sql(read(path)):
            node = stmt.stmt
            if node_type(node) == "CreateStmt":
                rel = node.relation
                if getattr(rel, "schemaname", None) == "public" and rel.relname in cols:
                    for elt in node.tableElts:
                        if node_type(elt) == "ColumnDef":
                            cols[rel.relname].add(elt.colname)
            elif node_type(node) == "AlterTableStmt":
                rel = node.relation
                if getattr(rel, "schemaname", None) == "public" and rel.relname in cols:
                    for cmd in node.cmds:
                        if int(cmd.subtype) == 0 and cmd.def_ is not None:  # AT_AddColumn
                            cols[rel.relname].add(cmd.def_.colname)
    return cols


def cte_output_columns(cte) -> set[str]:
    if cte.aliascolnames:
        return {name.sval for name in cte.aliascolnames}
    out: set[str] = set()
    stack = [cte.ctequery]
    while stack:
        cur = stack.pop()
        if cur is None or node_type(cur) != "SelectStmt":
            continue
        if cur.op != 0:  # UNION 등 집합 연산
            stack.extend([cur.larg, cur.rarg])
            continue
        for target in cur.targetList or []:
            if target.name:
                out.add(target.name)
            elif node_type(target.val) == "ColumnRef" and target.val.fields:
                last = target.val.fields[-1]
                if hasattr(last, "sval"):
                    out.add(last.sval)
    return out


def validate_query_against_schema(sql: str, schema: dict[str, set[str]]) -> None:
    import pglast

    stmts = pglast.parse_sql(sql)
    assert len(stmts) == 1, f"SQL 블록은 정확히 1문장이어야 합니다(현재 {len(stmts)})"
    root = stmts[0].stmt
    assert node_type(root) == "SelectStmt", f"SELECT만 허용(현재 {node_type(root)})"
    nodes = list(iter_nodes(root))

    ctes: dict[str, set[str]] = {}
    for node in nodes:
        if node_type(node) == "CommonTableExpr":
            ctes[node.ctename] = cte_output_columns(node)

    alias_map: dict[str, tuple[str, str]] = {}
    for node in nodes:
        if node_type(node) != "RangeVar":
            continue
        alias = node.alias.aliasname if node.alias else node.relname
        if getattr(node, "schemaname", None) == "public":
            assert node.relname in schema, f"스키마에 없는 테이블 참조: public.{node.relname}"
            source = ("table", node.relname)
        else:
            assert node.relname in ctes, f"알 수 없는 관계 참조: {node.relname}"
            source = ("cte", node.relname)
        assert alias not in alias_map or alias_map[alias] == source, f"별칭 충돌: {alias}"
        alias_map[alias] = source

    output_aliases = {
        node.name for node in nodes if node_type(node) == "ResTarget" and getattr(node, "name", None)
    }

    qualified = 0
    for node in nodes:
        if node_type(node) != "ColumnRef":
            continue
        parts = [getattr(field, "sval", None) for field in node.fields]
        if len(parts) == 2:
            qualified += 1
            alias, col = parts
            assert alias in alias_map, f"FROM에 없는 별칭 참조: {alias}.{col}"
            kind, name = alias_map[alias]
            if kind == "table":
                assert col in schema[name], f"없는 컬럼: {alias}.{col} (public.{name} 실제 컬럼 {sorted(schema[name])})"
            else:
                cols = ctes[name]
                assert cols, f"CTE {name}의 출력 컬럼을 뽑지 못했습니다"
                assert col in cols, f"CTE에 없는 컬럼: {alias}.{col} (CTE {name}: {sorted(cols)})"
        elif len(parts) == 1:
            assert parts[0] in output_aliases, f"단독 컬럼 참조가 출력 별칭에 없음: {parts[0]}"
        else:
            raise AssertionError(f"해석하지 못한 ColumnRef: {parts}")
    assert qualified > 0


def extract_sql_blocks() -> list[str]:
    return re.findall(r"```sql\n(.*?)\n```", read(DOC), re.S)


# ============================================================================ 가이드 신선도 TOP 10
def guide_rows() -> list[dict]:
    rows = []
    for path in sorted(GUIDES_DIR.glob("*.json")):
        data = json.loads(read(path))
        sources = data.get("sources") or []
        verified = [str(s.get("verified_at") or "")[:10] for s in sources if isinstance(s, dict)]
        verified = [v for v in verified if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)]
        updated = str(data.get("updated_at") or "")[:10]
        dates = [d for d in [updated] + verified if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)]
        title = data.get("title") or {}
        ko = title.get("ko") if isinstance(title, dict) else str(title)
        rows.append({
            "slug": data.get("slug") or path.stem,
            "title_ko": ko,
            "lastmod": max(dates),
            "min_verified": min(verified) if verified else "",
            "sources": len(sources),
        })
    return rows


def top10_rows() -> list[dict]:
    """228-A 우선순위 규칙: lastmod ↑ → 출처 확인일(oldest) ↑ → 출처 수 ↓ → slug ↑."""
    return sorted(guide_rows(), key=lambda r: (r["lastmod"], r["min_verified"], -r["sources"], r["slug"]))[:10]


def doc_top10_table() -> list[list[str]]:
    text = read(DOC)
    sec = text.split("### TOP 10", 1)[1].split("\n---", 1)[0]
    rows = []
    for line in sec.splitlines():
        if re.match(r"^\|\s*\d+\s*\|", line):
            rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


# ============================================================================ 1) 문서 · SQL 2종
class Test229AOpsSql:
    @classmethod
    def setup_class(cls):
        cls.doc = read(DOC)
        cls.blocks = extract_sql_blocks()
        cls.schema = schema_from_migrations() if pglast is not None else None

    def test_doc_exists_and_required_sections(self):
        for heading in (
            "## 0. 요약",
            "## 1. 가이드 신선도 TOP 10 핵심 요약",
            "## 2. 운영 분석 SQL 2종 — 현행 스키마 100% 일치",
            "### 2.1 현행 스키마 기준선",
            "### 2.2 SQL ① — 결과 0건 검색어 TOP 20",
            "### 2.3 SQL ② — 14일 KST 재검색률",
            "## 3. 스테일 테스트 정합 메모",
        ):
            assert heading in self.doc, heading
        # 전체 표는 228-A 문서 참조(복사 금지) · 한계 표기 · 기준 커밋
        assert "docs/228a-guide-lastmod-priority.md" in self.doc
        assert "138912615cf56e06b51aa7ff2ba4c318d988ebc5" in self.doc
        assert "PostgreSQL **서버** 바이너리" in self.doc and "정적 파싱" in self.doc
        assert "`is_test = false`" in self.doc and "`game_slug`" in self.doc

    def test_two_sql_blocks_present(self):
        assert len(self.blocks) == 2, f"SQL 블록이 2개여야 합니다(현재 {len(self.blocks)})"
        assert "SQL ①" in self.doc and "SQL ②" in self.doc

    def test_schema_columns_match_current_migrations(self):
        if self.schema is None:
            pytest.skip("pglast 미설치 — PostgreSQL 파서 구문 검사 skip")
        assert self.schema["search_events"] == {
            "id", "created_at", "session_id", "query_norm", "results",
            "lang", "is_test", "game_slug",
        }
        # 006 이 추가한 game_slug 가 실제로 존재해야 한다(없는 컬럼을 지어내지 않기 위한 기준선)
        assert "game_slug" in self.schema["search_events"]
        names = sorted(p.name for p in MIGRATIONS.glob("*.sql"))
        assert "001_init_production.sql" in names and "006_analytics_dimensions.sql" in names

    def test_every_sql_block_is_single_select_and_uses_only_real_columns(self):
        if pglast is None:
            pytest.skip("pglast 미설치 — PostgreSQL 파서 구문 검사 skip")
        for i, sql in enumerate(self.blocks, 1):
            stmts = pglast.parse_sql(sql)
            assert len(stmts) == 1, f"SQL {i}: 문장 1개여야 합니다"
            assert node_type(stmts[0].stmt) == "SelectStmt", f"SQL {i}: SELECT 만 허용"
            validate_query_against_schema(sql, self.schema)

    def test_sql_has_no_dml_or_ddl(self):
        for i, sql in enumerate(self.blocks, 1):
            code = "\n".join(line.split("--", 1)[0] for line in sql.splitlines())
            for forbidden in (
                "insert ", "update ", "delete ", "drop ", "alter ", "create ", "truncate ", "grant ", "revoke ",
            ):
                assert forbidden not in code.lower(), f"SQL {i}에 금지 문이 있다: {forbidden}"

    def test_q1_zero_result_top20_contract(self):
        q1 = self.blocks[0]
        assert "public.search_events e" in q1
        assert "pr.is_test = false" in q1          # 001 is_test=false 필터(테스트 트래픽 제외)
        assert "pr.results >= 0" in q1
        assert "where w.results = 0" in q1
        assert "limit 20" in q1
        assert "char_length(query_norm) >= 2" in q1
        assert "e.game_slug" in q1                 # 006 실제 컬럼
        assert "p.game_filter is null or v.game_slug = p.game_filter" in q1
        assert "string_agg(distinct coalesce(w.game_slug, '-'), ',')" in q1
        assert "zero_then_researched" in q1 and "zero_rate_pct" in q1
        assert "(p.report_date - 13)" in q1        # 14일 KST 창
        assert "at time zone 'Asia/Seoul'" in q1
        assert "from public.page_views" not in q1

    def test_q2_research_rate_contract(self):
        q2 = self.blocks[1]
        assert "public.search_events e" in q2
        assert "e.is_test = false" in q2
        assert "r.is_test = false" in q2
        assert "r.results >= 0" in q2
        assert "w0.results = 0" in q2
        assert "session_id" in q2
        assert "p.game_filter is null or e.game_slug = p.game_filter" in q2
        assert "p.game_filter is null or r.game_slug = p.game_filter" in q2
        assert "(re.zero_date + 1)" in q2 and "(re.zero_date + 15)" in q2
        assert "p.report_date - 14" in q2          # 관찰 완료 브라우저 코호트
        for col in ("zero_result_events", "researched_events", "researched_rate_pct",
                    "excluded_incomplete_events", "incomplete_browsers",
                    "unknown_results_events", "test_events_excluded"):
            assert f"as {col}" in q2, col
        assert "results < 0" in q2
        assert "from public.page_views" not in q2

    def test_sql_uses_now_kst_not_bind_parameter(self):
        # Supabase SQL Editor 에는 $1 바인딩이 없다 → 두 SQL 모두 now() KST 날짜를 쓴다.
        for i, sql in enumerate(self.blocks, 1):
            assert "$1" not in sql, f"SQL {i}: $1 바인딩 금지"
            assert "(now() at time zone 'Asia/Seoul')::date as report_date" in sql


# ============================================================================ 2) 가이드 신선도 TOP 10
class Test229AGuideFreshness:
    def test_top10_matches_guides_data(self):
        rows = doc_top10_table()
        assert len(rows) == 10, f"TOP 10 표 행이 10개여야 합니다(현재 {len(rows)})"
        expected = top10_rows()
        assert len(guide_rows()) == 28
        for i, (cells, exp) in enumerate(zip(rows, expected), 1):
            assert len(cells) == 6, cells
            assert int(cells[0]) == i, cells
            assert cells[1] == f"`{exp['slug']}`", (cells, exp)
            assert cells[2] == exp["title_ko"], (cells, exp)
            assert cells[3] == exp["lastmod"], (cells, exp)
            assert int(cells[4]) == exp["sources"], (cells, exp)

    def test_doc_top10_is_summary_not_full_copy(self):
        # 228-A 전체 표(25편+) 복사 금지 — 이 문서 TOP 10 표는 10행만, 전체 표 문구는 228-A 문서로 안내
        text = read(DOC)
        assert "전체 우선순위표" in text and "228-A 문서" in text
        assert len(doc_top10_table()) == 10

    def test_freshness_distribution_tokens(self):
        text = read(DOC)
        # 243-A: 잔여 12-15 가이드 마지막 4편(사전예약·캐릭터 정리·실버 팰리스 속성·전투 수치)을 12-30 으로 올려
        # 분포가 0·11·3·14편(12-15 잔여 0편), #407 루트 등재로 sitemap 156 URL 이 됐다.
        for token in (
            "2026-12-15 0편", "2026-12-16 11편", "2026-12-24 3편", "2026-12-30 14편",
            "156 URL", "28편", "lastmod = max(updated_at, sources[].verified_at)",
            "날짜만 올리지 않는다",
        ):
            assert token in text, token

    def test_stale_test_notes_section(self):
        text = read(DOC)
        sec = text.split("## 3. 스테일 테스트 정합 메모", 1)[1]
        for token in ("127-A", "220-A", "099-C", "189-A", "117-A", "2026-12-30 16:00 KST", "활성 40→39"):
            assert token in sec, token


# ============================================================================ 3) 228-A 문서(있으면) 일치
def test_top10_matches_228a_doc_if_present():
    """PR #400(228-A) 이 병합된 뒤에는 228-A 문서의 상위 10행과도 일치해야 한다(미병합이면 skip)."""
    if not DOC_228A.exists():
        pytest.skip("docs/228a-guide-lastmod-priority.md 미병합(PR #400) — TOP 10 독립 계산으로 대체 검증")
    text = read(DOC_228A)
    rows = [ln for ln in text.splitlines() if re.match(r"^\|\s*\d+\s*\|\s*`", ln)]
    assert len(rows) >= 28, len(rows)
    for ln, exp in zip(rows[:10], top10_rows()):
        cells = [c.strip() for c in ln.strip("|").split("|")]
        assert cells[1].strip("`") == exp["slug"], (cells, exp)
        assert cells[3] == exp["lastmod"], (cells, exp)
        assert int(cells[5]) == exp["sources"], (cells, exp)


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))
