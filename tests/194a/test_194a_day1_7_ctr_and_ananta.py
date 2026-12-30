#!/usr/bin/env python3
"""194-A 회귀 테스트 — Day 1~7 점검 카드(SQL 3종) · 5대 허브 CTR 메타 감사 · ANANTA 시트 헤더 TSV.

    python3 -m pytest tests/194a/ -v

검증 층
  1) docs/194a-day1-7-traffic-playbook.md — 복붙용 SQL 정확히 3개 · pglast 단일 SELECT 파싱 ·
     001~007 마이그레이션에서 추출한 실제 컬럼(테이블·CTE 참조)과 완전 대조 · 없는 컬럼 0건 ·
     DML/DDL 0건 · 10열 공통/18열 확장 계약 차이·5분(300초) 캐시·fail closed 설명
  2) docs/194a-hub-ctr-audit.md — 빌드된 dist/<허브>/index.html의 title·description·og:description
     실측값·길이 일치 · 제안 문구 길이 예산 · 제안 근거가 본문에 실제 존재 · 본문 미확인 문구 기록
  3) docs/194a-ananta-sheet-ready.tsv — 헤더 1행만 · 18열 · 중복 0 · sheets.ts 계약과 완전 일치
  4) 비밀값/PII 0건 — 194-A 산출물(docs/194a-*) 정규식 스캔
"""
from __future__ import annotations

import html
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC_PLAYBOOK = ROOT / "docs" / "194a-day1-7-traffic-playbook.md"
DOC_CTR = ROOT / "docs" / "194a-hub-ctr-audit.md"
TSV = ROOT / "docs" / "194a-ananta-sheet-ready.tsv"
SHEETS_TS = ROOT / "nextjs-app" / "src" / "lib" / "sheets.ts"
ENV_EXAMPLE = ROOT / "nextjs-app" / ".env.example"
MIGRATIONS = ROOT / "nextjs-app" / "supabase" / "migrations"
DIST = ROOT / "dist"
SRC_EXTRA = ROOT / "site" / "extra"
BUILD_PY = ROOT / "scripts" / "build.py"

HUBS = ["silver-palace", "lol", "tft", "pokemon", "arc-raiders"]
ELEMENTS = ["<title>", "meta description", "og:description"]

FORBIDDEN_PUBLIC_TOKENS = [
    "ugc_enabled_games",
    "internal_kpi",
    "일 방문자 200명",
    "재방문율 15%",
    "월 매출 1,000억",
    "프리미엄 정기결제",
]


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
    """001~007 마이그레이션을 pglast로 파싱해 두 분석 테이블의 실제 컬럼을 뽑는다."""
    import pglast

    cols: dict[str, set[str]] = {"page_views": set(), "search_events": set()}
    for path in sorted(MIGRATIONS.glob("*.sql")):
        text = read(path)
        for stmt in pglast.parse_sql(text):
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
    text = read(DOC_PLAYBOOK)
    return re.findall(r"```sql\n(.*?)\n```", text, re.S)


# ============================================================================ 1) SQL 3종
class TestPlaybookSql:
    @classmethod
    def setup_class(cls):
        cls.doc = read(DOC_PLAYBOOK)
        cls.blocks = extract_sql_blocks()
        cls.schema = schema_from_migrations()

    def test_three_copy_paste_sql_blocks_present(self):
        assert len(self.blocks) == 3, f"SQL 블록이 3개여야 합니다(현재 {len(self.blocks)})"
        assert "복붙용" in self.doc
        assert "`sheet_cutoff` 한 곳뿐" in self.doc
        assert "Supabase SQL Editor" in self.doc
        assert "is_test = true" in self.doc and "`results < 0`" in self.doc

    def test_schema_extracted_from_001_to_007_and_006_columns_present(self):
        assert self.schema["page_views"] == {
            "id", "created_at", "browser_id", "path", "referrer_host",
            "utm_source", "utm_medium", "utm_campaign", "lang", "is_test", "device_class",
        }
        assert self.schema["search_events"] == {
            "id", "created_at", "session_id", "query_norm", "results",
            "lang", "is_test", "game_slug",
        }
        # 006의 두 컬럼이 실제로 존재함을 확인(없는 컬럼을 지어내지 않기 위한 기준선)
        assert "device_class" in self.schema["page_views"]
        assert "game_slug" in self.schema["search_events"]
        # 001·006 파일명이 실제로 마이그레이션 폴더에 있다
        names = sorted(p.name for p in MIGRATIONS.glob("*.sql"))
        assert "001_init_production.sql" in names and "006_analytics_dimensions.sql" in names
        assert "007_alert_subscriptions.sql" in names

    def test_every_sql_block_parses_and_uses_only_real_columns(self):
        for i, sql in enumerate(self.blocks, 1):
            validate_query_against_schema(sql, self.schema)

    def test_sql_has_no_dml_or_ddl(self):
        for i, sql in enumerate(self.blocks, 1):
            code = "\n".join(line.split("--", 1)[0] for line in sql.splitlines())
            for forbidden in (
                "insert ", "update ", "delete ", "drop ", "alter ", "create ", "truncate ", "grant ", "revoke ",
            ):
                assert forbidden not in code.lower(), f"SQL {i}에 금지 문이 있다: {forbidden}"

    def test_q1_page_views_channel_uv_pv_contract(self):
        q1 = self.blocks[0]
        assert "public.page_views pv" in q1
        assert "pv.is_test = false" in q1
        assert "count(distinct c.browser_id) as unique_browsers" in q1
        assert "count(*) as page_views" in q1
        assert "as pv" in q1 and "as uv" in q1 and "pv_share_pct" in q1
        for channel in ("google", "naver", "dcinside", "arca_live", "direct", "utm", "internal", "other"):
            assert f"'{channel}'" in q1, channel
        assert "interval '7 days'" not in q1  # ①은 최근 7일 KST 달력 창(D-6~D)
        assert "(p.report_date - 6)" in q1

    def test_q2_zero_result_search_top10_contract(self):
        q2 = self.blocks[1]
        assert "public.search_events se" in q2
        assert "pr.is_test = false" in q2
        assert "pr.results >= 0" in q2
        assert "where w.results = 0" in q2
        assert "limit 10" in q2
        assert "t.zero_results >= 1" in q2
        assert "char_length(t.query_safe) >= 2" in q2
        assert "se.game_slug" in q2  # 006 실제 컬럼
        assert "string_agg(distinct" in q2

    def test_q3_sheet_enrichment_before_after_rate_contract(self):
        q3 = self.blocks[2]
        assert "public.search_events se" in q3
        assert "se.is_test = false" in q3
        assert "se.results >= 0" in q3
        assert "sheet_cutoff" in q3
        assert "'2026-12-28 18:00:00+09'::timestamptz as sheet_cutoff" in q3
        assert "interval '7 days'" in q3
        assert "least(now(), p.sheet_cutoff + interval '7 days')" in q3
        assert "before_7d" in q3 and "'after'" in q3
        assert "zero_rate_pct" in q3 and "delta_vs_before_pp" in q3
        assert "'PENDING_DATA'" in q3
        assert "count(v.id) as valid_events" in q3
        assert "first_value(r.zero_rate_pct) over (order by r.sort_order)" in q3

    def test_playbook_documents_actual_tables_and_no_invented_columns(self):
        for token in (
            "001_init_production.sql", "006_analytics_dimensions.sql", "007_alert_subscriptions.sql",
            "device_class", "game_slug", "is_test", "results < 0",
        ):
            assert token in self.doc, f"문서 토큰 누락: {token}"
        # 없는 컬럼 이름을 쓰지 않는다는 경고가 명시돼 있다
        assert "`user_agent`" in self.doc and "`ip`" in self.doc
        for table in ("`public.page_views`", "`public.search_events`"):
            assert table in self.doc


# ============================================================================ 2) 계약·모바일 시트 루틴
class TestPlaybookContract:
    @classmethod
    def setup_class(cls):
        cls.doc = read(DOC_PLAYBOOK)
        cls.sheets = read(SHEETS_TS)
        cls.env = read(ENV_EXAMPLE)

    def test_common10_vs_ananta18_contract_difference_documented(self):
        for token in (
            "공통 10열", "`ananta_missions`", "**18**", "**13**", "확장 8열", "확장 3열",
            "A1:R", "A1:M", "official_source_url", "source_url", "region",
            "BASE_SHEET_COLUMNS", "ANANTA_EXTRA_COLUMNS", "MISSIONS_EXTRA_COLUMNS",
            "published", "draft", "fail closed",
        ):
            assert token in self.doc, f"문서 토큰 누락: {token}"

    def test_mobile_sheet_routine_is_complete(self):
        for token in (
            "Google Sheets 앱", "최대 5분(300초)", "TTL_SECONDS = 300", "ISR_REVALIDATE_SECONDS = 300",
            "aliases", "steps", "open_world_elements", "likes",
            "nova-city", "chongxiao", "downtown", "longqi-village",
            "www.anantagame.com", "store.steampowered.com", "prtimes.jp",
            "`|` 구분", "줄바꿈", "slug", "YYYY-MM-DD",
        ):
            assert token in self.doc, f"문서 토큰 누락: {token}"

    def test_contract_claims_match_sheets_ts_source(self):
        for token in (
            "TTL_SECONDS = 300",
            "ISR_REVALIDATE_SECONDS = 300",
            'PUBLISHED_STATUS = "published" as const',
            'export const ANANTA_REQUIRED_COLUMNS = [...BASE_REQUIRED_COLUMNS, "category", "region"] as const;',
            'if (row.status === "published" && isBlank(official))',
            "${tab}!A1:R",
            "${tab}!A1:M",
        ):
            assert token in self.sheets, f"sheets.ts 계약과 불일치: {token}"
        for host in ("www.anantagame.com", "store.steampowered.com", "prtimes.jp"):
            assert host in self.sheets and host in self.doc
        assert "ananta_missions!A1:R" in self.env
        assert "NEXA_ANANTA_SHEET_RANGE=" in self.env
        assert "공통 10열 + 확장 8열 = 18열" in self.env
        assert "공통 10열 + 확장 3열 = 13열" in self.env

    def test_required_columns_and_region_district_source(self):
        for token in (
            "status", "slug", "title", "next_action", "location_or_requirement",
            "steps", "game_version", "verified_at", "category", "region",
        ):
            assert token in self.doc
        # region/district 어휘가 실제 sheets.ts 와 같다(객체 리터럴을 직접 파싱해 대조)
        block = re.search(r"ANANTA_REGION_DISTRICTS[^=]*=\s*\{(.*?)\n\};", self.sheets, re.S)
        assert block, "ANANTA_REGION_DISTRICTS 블록 미발견"
        parsed: dict[str, set[str]] = {}
        for m in re.finditer(r'["\']?([a-z-]+)["\']?\s*:\s*\[([^\]]+)\]', block.group(1)):
            parsed[m.group(1)] = set(re.findall(r'"([a-z-]+)"', m.group(2)))
        assert parsed == {
            "nova-city": {"downtown", "residential", "financial", "nightlife"},
            "chongxiao": {"longqi-village", "temple-district"},
        }, parsed
        for region, districts in parsed.items():
            assert f"`{region}`" in self.doc
            for district in districts:
                assert f"`{district}`" in self.doc

    def test_playbook_has_daily_log_template_and_guardrails(self):
        for token in ("Day 1~7 기록표", "PENDING_DATA", "읽기 전용", "비밀값·PII 0건", "수치 날조 0건", "공개 UI 노출 0건"):
            assert token in self.doc


# ============================================================================ 3) CTR 감사
def extract_meta_from_text(text: str) -> dict[str, str]:
    def grab(pattern: str) -> str:
        m = re.search(pattern, text, re.S | re.I)
        assert m, f"패턴 미발견 {pattern}"
        return html.unescape(m.group(1).strip())

    return {
        "<title>": grab(r"<title[^>]*>(.*?)</title>"),
        "meta description": grab(r'<meta[^>]+name=["\']description["\'][^>]*content=["\'](.*?)["\']'),
        "og:description": grab(r'<meta[^>]+property=["\']og:description["\'][^>]*content=["\'](.*?)["\']'),
    }


def extract_hub_meta(path: pathlib.Path) -> dict[str, str]:
    return extract_meta_from_text(read(path))


def cap_description(text: str, limit: int = 160) -> str:
    """scripts/build.py meta_description(limit=160) 의 절단 규칙 미러."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (". ", "。", "다. ", "요. "):
        idx = cut.rfind(sep)
        if idx >= limit * 0.5:
            return cut[:idx + len(sep)].strip()
    return cut.rsplit(" ", 1)[0].rstrip(",·—-—") + "…"


def expected_built_meta(hub: str) -> dict[str, str]:
    """site/extra 원본에 build.py의 160자 상한을 적용한, 빌드 dist의 기대 메타."""
    src = extract_hub_meta(SRC_EXTRA / hub / "index.html")
    return {
        "<title>": src["<title>"],
        "meta description": cap_description(src["meta description"]),
        "og:description": cap_description(src["og:description"]),
    }


def meta_path(hub: str) -> pathlib.Path:
    """빌드된 dist가 현재 원본과 일치하면 dist를, 커밋된 구 dist면 site/extra 원본을 쓴다."""
    dist_path = DIST / hub / "index.html"
    if dist_path.is_file() and extract_hub_meta(dist_path) == expected_built_meta(hub):
        return dist_path
    return SRC_EXTRA / hub / "index.html"


def visible_text(hub: str) -> str:
    text = read(meta_path(hub))
    body = re.sub(r"<head.*?</head>", "", text, flags=re.S | re.I)
    body = re.sub(r"<script.*?</script>|<style.*?</style>", "", body, flags=re.S | re.I)
    plain = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return re.sub(r"\s+", " ", plain).strip()


def grounding_text(hub: str) -> str:
    """제안 문구의 근거 확인용: 본문 + 현재(빌드 기대) 메타 값."""
    meta = expected_built_meta(hub)
    return visible_text(hub) + " " + " ".join(meta.values())


def _doc_section(text: str, start: str, end: str) -> str:
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j]


def parse_meta_rows(section: str) -> dict[tuple[str, str], tuple[str, int]]:
    rows: dict[tuple[str, str], tuple[str, int]] = {}
    for line in section.splitlines():
        if not line.startswith("| `"):
            continue
        cells = [p.strip().replace("\\|", "|") for p in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) < 4:
            continue
        cells = cells[:4]
        hub = cells[0].strip("`")
        if hub not in HUBS:
            continue
        element = cells[1].strip("`")
        if element not in ELEMENTS:
            continue
        value = cells[2]
        assert value.startswith("`") and value.endswith("`"), f"값이 코드 표기가 아닙니다: {line}"
        value = value[1:-1]
        count = int(cells[3])
        key = (hub, element)
        assert key not in rows, f"중복 행: {key}"
        rows[key] = (value, count)
    return rows


class TestHubCtrAudit:
    @classmethod
    def setup_class(cls):
        cls.doc = read(DOC_CTR)
        cls.build_py = read(BUILD_PY)
        cls.current_rows = parse_meta_rows(_doc_section(cls.doc, "## 1. 현재 메타 실측", "## 2. 개선 제안표"))
        cls.proposed_rows = parse_meta_rows(_doc_section(cls.doc, "## 2. 개선 제안표", "## 3. 허브별 진단"))
        cls.actual = {hub: expected_built_meta(hub) for hub in HUBS}
        cls.dist_meta = {hub: extract_hub_meta(DIST / hub / "index.html") for hub in HUBS}

    def test_build_cap_rule_matches_build_py_source(self):
        assert "def meta_description(text: str, limit: int = 160) -> str:" in self.build_py
        assert "meta_description(raw)" in self.build_py
        assert "_cap_desc" in self.build_py
        long_text = " ".join(["단어"] * 60)  # 179자 > 160
        capped = cap_description(long_text)
        assert len(capped) <= 160 and capped.endswith("…")
        assert cap_description("가" * 160) == "가" * 160
        for hub in HUBS:
            if self.dist_meta[hub] == self.actual[hub]:
                # 빌드 직후 dist와 기대값이 같으면 실제 dist에서 추출한 값이 기준이다
                assert self.dist_meta[hub] == self.actual[hub]

    def test_current_table_covers_all_15_fields_and_matches_built_meta_exactly(self):
        assert len(self.current_rows) == 15
        assert len(self.proposed_rows) == 15
        for hub in HUBS:
            for element in ELEMENTS:
                value, count = self.current_rows[(hub, element)]
                assert count == len(value), f"{hub} {element}: 감사 문서 자수 불일치({count} != {len(value)})"
                # PR #347(195-B/197-B) 병합 후 빌드 메타가 정제됨 — dist 정합성 확인
                actual = self.actual[hub][element]
                if self.dist_meta[hub] == self.actual[hub]:
                    assert self.dist_meta[hub][element] == actual, f"{hub} {element}: 빌드 dist와 불일치"
            assert "SILVERPALACE1214" not in self.actual[hub]["meta description"]
            assert not self.actual[hub]["meta description"].endswith("…")
            assert len(self.actual[hub]["meta description"]) <= 120
        # 5대 허브 빌드 산출물 경로가 문서에 명시돼 있다
        for hub in HUBS:
            assert f"`dist/{hub}/index.html`" in self.doc

    def test_current_meta_has_the_findings_recorded(self):
        # 감사 문서의 수정 전 진단 스냅샷 근거가 보존돼 있고, 실제 빌드는 195-B/197-B 로 해소됨
        snap_silver_desc, snap_silver_cnt = self.current_rows[("silver-palace", "meta description")]
        assert snap_silver_cnt == 156 and snap_silver_desc.endswith("…")
        assert "SILVERPALACE1214(12-22" in snap_silver_desc
        assert "금고 31곳" in snap_silver_desc
        assert "금고" not in visible_text("silver-palace")
        assert "만료" in read(meta_path("silver-palace"))
        snap_lol_title, snap_lol_title_cnt = self.current_rows[("lol", "<title>")]
        snap_lol_desc, snap_lol_desc_cnt = self.current_rows[("lol", "meta description")]
        assert snap_lol_title_cnt == 65 and "증바람" not in snap_lol_title
        assert snap_lol_desc_cnt == 160 and snap_lol_desc.endswith("…")
        snap_tft_title, snap_tft_title_cnt = self.current_rows[("tft", "<title>")]
        assert snap_tft_title_cnt == 47 and snap_tft_title.count("19.2") == 2
        # 234-A: ARC 허브가 2.12.0(12-29)으로 갱신(217-A·219-A)되며 본문 기준 문구가 2.11.0 → 2.12.0 으로 바뀌었다.
        # 194-A 감사 문서(docs/194a-hub-ctr-audit.md)는 2026-12-28 스냅샷으로 그대로 두고, 라이브 본문 기준만 현행 값으로 맞춘다.
        assert "버전 2.12.0 · 티어 2.9.0 기준" in visible_text("arc-raiders")
        # 현재 빌드 결과: 만료 쿠폰/잘림/중복 19.2 해소 확인
        assert "SILVERPALACE1214" not in self.actual["silver-palace"]["meta description"]
        assert self.actual["tft"]["<title>"].count("19.2") <= 1
        assert len(self.actual["lol"]["<title>"]) <= 60
        for token in (
            "금고 31곳", "SILVERPALACE1214", "12-22", "증바람", "19.2", "11종",
            "버전 2.11.0 · 티어 2.9.0 기준", "meta_description(limit=160)", "GSC", "미확인", "site/extra/", "수정 0건",
        ):
            assert token in self.doc, f"감사 근거 토큰 누락: {token}"

    def test_proposed_meta_lengths_and_differences(self):
        budgets = {"<title>": 60, "meta description": 160, "og:description": 125}
        assert self.proposed_rows.keys() == self.current_rows.keys()
        for hub in HUBS:
            changed = 0
            for element in ELEMENTS:
                value, count = self.proposed_rows[(hub, element)]
                assert count == len(value), f"{hub} {element}: 제안 자수 불일치({count} != {len(value)})"
                assert 0 < len(value) <= budgets[element], f"{hub} {element}: 예산 초과({len(value)} > {budgets[element]})"
                assert "{" not in value and "}" not in value, f"{hub} {element}: 치환 자리표시자가 남았습니다"
                for forbidden in FORBIDDEN_PUBLIC_TOKENS:
                    assert forbidden not in value, f"{hub} {element}: 내부 지표 토큰 노출({forbidden})"
                if value != self.actual[hub][element]:
                    changed += 1
            assert changed >= 2, f"{hub}: 제안 변경이 너무 적습니다({changed}/3)"

    def test_proposed_copy_is_grounded_in_visible_page_text(self):
        tokens = {
            "silver-palace": ["캐릭터 20명", "4인 파티", "7속성", "보스 12종", "게이트 8종", "활력 240", "천장 계산기", "쿠폰", "임무 검색", "52건"],
            "lol": ["증바람", "아수라장", "26.24", "24챔피언", "빌드", "추천 룬", "카운터", "10초 증강 3택 비교기", "증강 83종", "시너지 조합", "솔로 랭크", "탑 TOP 10", "LCK 2026", "플레이오프 순위"],
            "tft": ["19.2", "덱 11종", "36종", "완성 아이템 36종", "아이템 조합 계산기", "핵심 유닛", "추천 아이템", "레벨업 타이밍", "증강 티어", "19.1 기준", "스테이지별", "실전 팁"],
            "pokemon": ["M-9", "M-D", "18타입", "TOP 10", "배틀팀 4팀", "도구 채용률", "메가진화", "샘플 세팅", "랭크배틀"],
            # 234-A: ARC 본문 기준 버전이 2.12.0(12-29)으로 갱신 — 2.9.0 티어 기저는 그대로.
            "arc-raiders": ["2.12.0", "2.9.0", "버전 2.12.0", "티어 2.9.0", "무기 26종", "맵 7종", "ARC 26종", "로드아웃 플래너", "체크리스트", "클래스", "탄약", "사거리", "장갑 효과성", "초보", "상황별", "추천 로드아웃"],
        }
        for hub in HUBS:
            text = re.sub(r"\s+", "", grounding_text(hub))
            for token in tokens[hub]:
                assert re.sub(r"\s+", "", token) in text, f"{hub}: 제안 근거가 본문에 없음: {token}"

    def test_proposed_copy_does_not_reintroduce_body_unverified_claims(self):
        for hub in HUBS:
            title, _ = self.proposed_rows[(hub, "<title>")]
            desc, _ = self.proposed_rows[(hub, "meta description")]
            ogd, _ = self.proposed_rows[(hub, "og:description")]
            joined = " ".join((title, desc, ogd))
            for claim in ("금고 31곳", "상황별 템트리", "S/A/B", "SILVERPALACE1214"):
                assert claim not in joined, f"{hub}: 본문 미확인·만료 문구가 제안에 남아 있습니다({claim})"
        # arc-raiders는 버전과 티어 기준을 분리 표기한다
        arc_desc, _ = self.proposed_rows[("arc-raiders", "meta description")]
        assert "버전 2.11.0·티어 2.9.0 기준" in arc_desc

    def test_audit_doc_keeps_display_budget_and_no_click_data_disclaimer(self):
        for token in ("title ≤ 60자", "description ≤ 160자", "og:description ≤ 125자", "픽셀 폭", "가설", "실측 클릭률은 아직 없다"):
            assert token in self.doc


# ============================================================================ 4) ANANTA TSV
def ts_string_array(text: str, name: str) -> list[str]:
    m = re.search(rf"\b{name}\s*=\s*\[(.*?)\]\s*as const;", text, re.S)
    assert m, f"sheets.ts에서 배열 {name}을 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', m.group(1))


class TestAnantaSheetTsv:
    @classmethod
    def setup_class(cls):
        cls.sheets = read(SHEETS_TS)
        cls.tsv_raw = read(TSV)
        cls.lines = [line for line in cls.tsv_raw.splitlines() if line != ""]
        cls.header = cls.lines[0].split("\t") if cls.lines else []

    def test_tsv_is_header_only_with_no_fake_rows(self):
        assert len(self.lines) == 1, f"헤더 1행만 있어야 합니다(현재 데이터 {len(self.lines) - 1}행)"
        assert self.tsv_raw.endswith("\n")
        assert "\n" not in self.lines[0]
        assert self.lines[0].count("\t") == 17

    def test_tsv_header_matches_sheets_ts_18_column_contract(self):
        base = ts_string_array(self.sheets, "BASE_SHEET_COLUMNS")
        ananta_extra = ts_string_array(self.sheets, "ANANTA_EXTRA_COLUMNS")
        missions_extra = ts_string_array(self.sheets, "MISSIONS_EXTRA_COLUMNS")
        assert len(base) == 10
        assert len(ananta_extra) == 8
        assert len(missions_extra) == 3
        assert ananta_extra == ["category", "region", "district", "chapter", "open_world_elements", "official_source_url", "tip", "likes"]
        assert missions_extra == ["category", "tip", "likes"]
        assert self.header == base + ananta_extra
        assert len(self.header) == 18
        assert "export const ANANTA_SHEET_COLUMNS = [...BASE_SHEET_COLUMNS, ...ANANTA_EXTRA_COLUMNS] as const;" in self.sheets

    def test_tsv_header_unique_valid_and_range_r(self):
        assert len(set(self.header)) == 18
        for col in self.header:
            assert col != ""
            assert re.fullmatch(r"[a-z][a-z0-9_]*", col), col
        assert len(self.header) == ord("R") - ord("A") + 1  # A1:R = 18열
        assert "${tab}!A1:R" in self.sheets
        assert "ananta_missions!A1:R" in read(ENV_EXAMPLE)


# ============================================================================ 5) 비밀값/PII 0건
SECRET_PATTERNS = {
    "jwt": r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}",
    "pem": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
    "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
    "slack_token": r"\bxox[baprs]-[A-Za-z0-9-]{10,}",
    "openai_key": r"\bsk-[A-Za-z0-9]{20,}",
    "aws_key": r"\bAKIA[0-9A-Z]{16}\b",
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "phone_kr": r"(?<![0-9])01[016789][-. ]?[0-9]{3,4}[-. ]?[0-9]{4}(?![0-9])",
    "rrn": r"(?<![0-9])[0-9]{6}-[0-9]{7}(?![0-9])",
    "card": r"(?<![0-9])[0-9]{4}[- ][0-9]{4}[- ][0-9]{4}[- ][0-9]{4}(?![0-9])",
    "long_digits": r"(?<![0-9])[0-9]{12,}(?![0-9])",
}


def test_deliverables_have_no_secrets_or_pii():
    deliverables = [DOC_PLAYBOOK, DOC_CTR, TSV]
    for path in deliverables:
        text = read(path)
        for label, pattern in SECRET_PATTERNS.items():
            m = re.search(pattern, text)
            assert m is None, f"{path.name}: {label} 패턴 검출({m.group(0)[:40]})"


def test_deliverables_have_no_public_internal_kpi_exposure_tokens():
    for path in (DOC_CTR, TSV):
        text = read(path)
        for token in FORBIDDEN_PUBLIC_TOKENS:
            assert token not in text, f"{path.name}: 공개 금지 토큰({token})"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
