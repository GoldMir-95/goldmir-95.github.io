#!/usr/bin/env python3
"""172-A 회귀 테스트 (2/2) — 운영자 주간 원페이지 종합 리포트 SQL.

    python3 -m pytest tests/172a/ -q

대상: `nextjs-app/supabase/analytics_weekly_executive.sql` (읽기 전용 SELECT 6종)

검증 층:
  1) pglast 구문 파싱 — SELECT 6개 · DML/DDL 0 · `select *` 없음(미설치 환경은 skip)
  2) 스키마 정합 — 실제 마이그레이션 DDL(001·003·004·005·143a)에서 테이블·컬럼을 파싱해
     `public.<table>` 와 `별칭.컬럼` 참조가 전부 실재하는지 확인 · PII 컬럼 참조 0
  3) 창 규칙 — ①~④·⑤-b = 주간 창 W7(7일) · ⑤-a = KPI 창 W14(14일) · 반열린 구간 · is_test=false
  4) 리포트별 계약 — ① UV/PV + 모바일 비중 NULL · ② 유입경로 6채널 · ③ 공략 TOP 20 ·
     ④ 0건 검색어 TOP 20(+PII 마스킹) · ⑤-a 전체 KPI 달성률(200 / 15.0%) ·
     ⑤-b 게임별 KPI NULL + 2단계(UGC/LFG) 오픈 판정
  5) 151-A analytics_daily_ops.sql 과의 규칙 일치(공략 정규식 · PII 패턴) · 143-A 임계치 상수 일치
  6) 문서 필수 기록
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SQL_PATH = ROOT / "nextjs-app" / "supabase" / "analytics_weekly_executive.sql"
DAILY_OPS = ROOT / "nextjs-app" / "supabase" / "analytics_daily_ops.sql"
DOC = ROOT / "docs" / "172a-game-scaffolder-and-weekly-executive-sql.md"

# 이 리포트가 읽는 원천 스키마 파일 (저장소 실물)
DDL_FILES = [
    ROOT / "nextjs-app" / "supabase" / "migrations" / "001_init_production.sql",
    ROOT / "nextjs-app" / "supabase" / "migrations" / "003_lfg_and_profiles.sql",
    ROOT / "nextjs-app" / "supabase" / "migrations" / "004_lfg_realtime_and_manner.sql",
    ROOT / "nextjs-app" / "supabase" / "migrations" / "005_gamer_identity_cards.sql",
    ROOT / "supabase" / "migrations" / "143a_ugc_tips.sql",
]

SQL = SQL_PATH.read_text(encoding="utf-8") if SQL_PATH.exists() else ""
SQL_CODE = "\n".join(line.split("--", 1)[0] for line in SQL.splitlines())
# 주석을 걷어낸 코드에서 세미콜론으로 나눈 결과 세트 6개
SQL_STMTS = [part.strip() for part in re.split(r";\s*\n", SQL_CODE) if part.strip()]
COMMENT_LINES = "\n".join(line.split("--", 1)[1] if "--" in line else "" for line in SQL.splitlines())


def _stmt(i: int) -> str:
    assert len(SQL_STMTS) == 6, f"SQL 결과 세트가 6개가 아니다: {len(SQL_STMTS)}"
    return SQL_STMTS[i]


# --------------------------------------------------------------------------- pglast 도우미
def _walk(node, out: list):
    if hasattr(node, "__slots__"):
        out.append(node)
        for attr in node.__slots__:
            try:
                value = getattr(node, attr)
            except Exception:  # pragma: no cover - 방어
                continue
            _walk(value, out)
    elif isinstance(node, (tuple, list)):
        for item in node:
            _walk(item, out)


def _ddl_tables(pglast) -> dict[str, set[str]]:
    """마이그레이션 DDL 의 `create table public.<t>` 컬럼 집합."""
    tables: dict[str, set[str]] = {}
    for path in DDL_FILES:
        assert path.is_file(), f"스키마 파일 없음: {path.relative_to(ROOT)}"
        for raw in pglast.parse_sql(path.read_text(encoding="utf-8")):
            stmt = raw.stmt
            if type(stmt).__name__ == "CreateStmt":
                rel = stmt.relation
                cols = {
                    elt.colname for elt in stmt.tableElts
                    if type(elt).__name__ == "ColumnDef"
                }
                tables[rel.relname] = cols
    return tables


# ============================================================================ 1. 존재 · 헤더 계약
def test_sql_and_doc_exist():
    assert SQL_PATH.is_file(), "nextjs-app/supabase/analytics_weekly_executive.sql 이 없다"
    assert DOC.is_file(), f"문서가 없다: {DOC.relative_to(ROOT)}"


def test_header_contract_tokens():
    head = SQL[: SQL.index("\nwith params as (")]
    for token in (
        "[172-A]", "읽기 전용", "$1::date", "달력일",
        "주간 창 W7", "KPI 창 W14", "200", "15.0",
        "public.page_views", "public.search_events", "public.game_tip_features",
        "public.game_tips", "public.lfg_posts",
        "mobile_pv", "mobile_share_pct", "NULL", "game_slug",
    ):
        assert token in head, f"헤더 주석에 {token!r} 누락"
    # 스키마 파일 경로를 실제 파일명으로 적는다
    for rel in ("001_init_production.sql", "143a_ugc_tips.sql", "003_lfg_and_profiles.sql"):
        assert rel in head


def test_report_numbering_six_sets():
    for marker in ("① 주간", "② 유입경로", "③ 인기 공략", "④ 실측 0건", "⑤-a", "⑤-b"):
        assert marker in SQL, f"리포트 표제 {marker!r} 누락"
    assert len(SQL_STMTS) == 6


# ============================================================================ 2. pglast · 읽기 전용 · 스키마 정합
def test_pglast_parses_six_select_statements():
    pglast = pytest.importorskip("pglast")
    stmts = pglast.parse_sql(SQL)
    assert len(stmts) == 6
    assert all(type(raw.stmt).__name__ == "SelectStmt" for raw in stmts)


def test_read_only_no_dml_ddl_and_no_select_star():
    pglast = pytest.importorskip("pglast")
    for kw in ("insert", "update", "delete", "drop", "alter", "truncate", "grant", "revoke", "create"):
        assert not re.search(rf"\b{kw}\b", SQL_CODE, re.I), f"읽기 전용 위반 키워드: {kw}"
    for raw in pglast.parse_sql(SQL):
        nodes: list = []
        _walk(raw.stmt, nodes)
        stars = [n for n in nodes if type(n).__name__ == "A_Star"]
        assert stars == [], "select * 는 쓰지 않는다(컬럼 화이트리스트)"


def test_tables_and_columns_exist_in_real_migrations():
    pglast = pytest.importorskip("pglast")
    tables = _ddl_tables(pglast)
    # 이 리포트가 기대는 테이블 5종이 실제 DDL 에 있다
    for name in ("page_views", "search_events", "game_tip_features", "game_tips", "lfg_posts"):
        assert name in tables, f"마이그레이션 DDL 에 public.{name} 이 없다"
    # 실제 컬럼명 대조(스키마와 어긋나면 즉시 실패)
    assert {"created_at", "browser_id", "path", "referrer_host", "utm_source", "utm_medium", "is_test"} <= tables["page_views"]
    assert {"id", "created_at", "session_id", "query_norm", "results", "is_test"} <= tables["search_events"]
    assert {"game_slug", "feature_enabled", "kpi_decision"} <= tables["game_tip_features"]
    assert {"game_slug", "status"} <= tables["game_tips"]
    assert {"game_slug", "status", "expires_at", "created_at"} <= tables["lfg_posts"]

    problems: list[str] = []
    for si, raw in enumerate(pglast.parse_sql(SQL)):
        nodes: list = []
        _walk(raw.stmt, nodes)
        cte_names = {n.ctename for n in nodes if type(n).__name__ == "CommonTableExpr"}
        alias_map: dict[str, set[str]] = {}
        cte_alias: set[str] = set()
        for n in nodes:
            if type(n).__name__ != "RangeVar":
                continue
            if n.schemaname == "public":
                if n.relname not in tables:
                    problems.append(f"stmt{si}: 알 수 없는 테이블 public.{n.relname}")
                if n.alias:
                    alias_map.setdefault(n.alias.aliasname, set()).add(n.relname)
            elif n.relname in cte_names and n.alias:
                cte_alias.add(n.alias.aliasname)
        for n in nodes:
            if type(n).__name__ != "ColumnRef":
                continue
            names = [getattr(f, "sval", getattr(f, "name", "?")) for f in n.fields]
            if len(names) == 2:
                al, col = names
                if al in cte_alias or al not in alias_map:
                    continue
                if not any(col in tables[t] for t in alias_map[al]):
                    problems.append(f"stmt{si}: {al}.{col} 이 {sorted(alias_map[al])} 컬럼에 없다")
    assert problems == [], "\n".join(problems)


def test_no_pii_or_missing_columns_referenced_as_identifiers():
    pglast = pytest.importorskip("pglast")
    forbidden = {
        "email", "e_mail", "phone", "phone_number", "real_name", "full_name", "name",
        "address", "home_address", "resident_number", "rrn", "birthday", "ip", "ip_address",
        "user_agent", "device", "device_type", "viewport", "password", "token",
    }
    used: set[str] = set()
    for raw in pglast.parse_sql(SQL):
        nodes: list = []
        _walk(raw.stmt, nodes)
        for n in nodes:
            if type(n).__name__ == "ColumnRef":
                for f in n.fields:
                    if hasattr(f, "sval"):
                        used.add(f.sval)
                    elif hasattr(f, "name"):
                        used.add(f.name)
    assert not (used & forbidden), f"금지·미존재 컬럼 참조: {sorted(used & forbidden)}"


def test_referenced_public_tables_per_report():
    pglast = pytest.importorskip("pglast")
    expected = [
        {"page_views"},
        {"page_views"},
        {"page_views"},
        {"search_events"},
        {"search_events"},
        {"page_views", "game_tip_features", "game_tips", "lfg_posts"},
    ]
    for si, raw in enumerate(pglast.parse_sql(SQL)):
        nodes: list = []
        _walk(raw.stmt, nodes)
        tabs = {n.relname for n in nodes if type(n).__name__ == "RangeVar" and n.schemaname == "public"}
        assert tabs == expected[si], f"결과 세트 {si} 테이블 {sorted(tabs)} != {sorted(expected[si])}"


# ============================================================================ 3. 창 규칙
def test_weekly_window_w7_and_kpi_window_w14():
    for i in (0, 1, 2, 3, 5):  # ①~④ · ⑤-b = 주간 창 W7
        stmt = _stmt(i)
        assert "(p.report_date - 6)::" in stmt, f"stmt {i} 주간 창 시작식 누락"
        assert "(p.report_date + 1)::" in stmt, f"stmt {i} 끝 경계 누락"
    kpi = _stmt(4)  # ⑤-a = KPI 창 W14
    assert "(p.report_date - 13)::" in kpi
    assert "(p.report_date + 1)::" in kpi
    for i in range(6):
        stmt = _stmt(i)
        assert "at time zone 'Asia/Seoul'" in stmt, f"stmt {i} KST 해석 누락"
        assert re.search(r">=\s*b\.win_start", stmt), f"stmt {i} 시작 정각 포함 누락"
        assert re.search(r"<\s+b\.win_end", stmt), f"stmt {i} 끝 정각 미포함 누락"


def test_is_test_excluded_everywhere():
    for i in range(6):
        assert re.search(r"is_test\s*=\s*false", _stmt(i)), f"stmt {i} is_test=false 제외 누락"
    # ① 은 제외된 테스트 건수도 센다
    assert "is_test = true" in _stmt(0)
    assert "test_pv_excluded" in _stmt(0)


# ============================================================================ 4. 리포트별 계약
def test_report1_weekly_uv_pv_and_mobile_null():
    s0 = _stmt(0)
    assert "count(distinct e.browser_id)" in s0
    assert "count(*)                   as pv" in s0 or "as pv" in s0
    assert "as uv" in s0
    # 모바일 비중 — 컬럼 없음 → NULL (지어낸 수치 금지)
    assert re.search(r"null::bigint\s+as mobile_pv", s0)
    assert re.search(r"null::numeric\s+as mobile_share_pct", s0)
    assert "avg_daily_pv" in s0 and "pv_per_uv" in s0
    assert "week_start_kst" in s0 and "week_end_kst" in s0
    # 헤더·주석이 NULL 이유(기기 컬럼 없음)를 적는다
    assert "mobile_share_pct" in SQL and "기기" in SQL and "NULL" in SQL
    assert re.search(r"device", SQL)
    # 코드에는 device/user_agent 식별자가 없다(주석으로만 언급)
    assert "device" not in SQL_CODE.lower() and "user_agent" not in SQL_CODE.lower()


def test_report2_traffic_channel_top6():
    s1 = _stmt(1)
    channels = re.findall(r"\('([a-z_]+)',\s*(\d+)\)", s1)
    assert [c for c, _ in channels] == ["google", "naver", "dcinside", "arca_live", "direct", "utm"]
    assert "row_number() over (order by t.page_views desc, t.sort_order asc) as rank" in s1
    assert "share_pct" in s1 and "nullif(tot.total_pv, 0)" in s1
    for host in ("'google'", "'naver'", "'dcinside'", "'arca.live'", "'utm'", "'direct'"):
        assert host in s1, host
    # UTM 우선 · 빈 referrer = direct (151-A 와 같은 순서)
    assert s1.index("utm_source is not null or ev.utm_medium is not null then 'utm'") < s1.index("then 'direct'")
    assert "goldmir-95.github.io" in s1  # 운영 도메인 internal 제외 목록


def test_report3_guides_top20_matches_151a_rule():
    s2 = _stmt(2)
    pattern = r"'^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$'"
    assert pattern in s2
    assert pattern in DAILY_OPS.read_text(encoding="utf-8"), "151-A 와 공략 경로 정규식이 달라졌다"
    assert "where rank <= 20" in s2
    assert "order by rank asc" in s2
    assert 'collate "C" asc' in s2
    assert "count(distinct browser_id) as unique_browsers" in s2
    assert "as last_view_kst" in s2


def test_report4_zero_result_top20_with_pii_masking():
    s3 = _stmt(3)
    assert "results = 0" in s3
    assert "p.results >= 0" in s3
    assert "char_length(query_norm) >= 2" in s3
    assert "limit 20" in s3
    assert "zero_rate_pct" in s3
    assert "order by zero_results desc, n desc, last_at desc, query_norm collate \"C\" asc" in s3
    # 151-A 와 같은 PII 마스킹 패턴을 그대로 쓴다
    daily = DAILY_OPS.read_text(encoding="utf-8")
    for pat in (
        r"[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+",
        r"(https?://|www\.)",
        r"\+?[0-9][0-9[:space:]().-]{7,}[0-9]",
        r"[0-9]{6}[- ]?[0-9]{7}",
        r"[0-9]([-[:space:]]?[0-9]){12,18}",
    ):
        assert pat in s3, f"PII 마스킹 패턴 누락: {pat}"
        assert pat in daily, f"151-A PII 패턴과 어긋남: {pat}"
    assert "btrim(regexp_replace(e.query_norm, '[[:space:]]+', ' ', 'g'))" in s3


def test_report5a_site_kpi_attainment_matches_143a_thresholds():
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import evaluate_kpi_gate as gate  # noqa: E402

    assert gate.TARGET_FIRST_SEARCH_BROWSERS == 200
    assert gate.TARGET_RESEARCH_RATE_14D_PCT == 15.0

    s4 = _stmt(4)
    # 임계치 · 달성률(%)
    assert "200" in s4 and "15.0" in s4
    assert re.search(r"/ 200,\s*1\)", s4), "첫 검색 브라우저 달성률 = 값 ÷ 200 × 100 (소수 1자리)"
    assert re.search(r"\* 100 / 15\.0,\s*1\)", s4), "재검색률 달성률 = 비율 ÷ 15.0 × 100"
    assert "first_search_attainment_pct" in s4 and "research_rate_attainment_pct" in s4
    # 판정 3값
    for token in ("'PASS'", "'FAIL'", "'PENDING_DATA'"):
        assert token in s4, token
    assert "overall_kpi_decision" in s4
    # 14일 KST 코호트 규칙(151-A ⑤ · 125-A 와 동일)
    assert "where bf.first_seen <= p.report_date - 14" in s4
    assert "(z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul'" in s4
    assert "(z.zero_date + 15)::timestamp at time zone 'Asia/Seoul'" in s4
    assert "r.results >= 0" in s4 and "r.id <> z.id" in s4 and "r.is_test = false" in s4
    assert re.search(r"nullif\(count\(\*\), 0\), 2", s4)
    assert "count(distinct w.session_id) as first_search_browsers" in s4
    # 이벤트가 0건이면 미측정(PENDING_DATA) — 0을 FAIL 로 단정하지 않는다
    assert "search_events_in_window = 0 then 'PENDING_DATA'" in s4


def test_report5b_game_list_matches_live_ssot():
    import json

    apps = json.loads((ROOT / "data" / "apps.json").read_text(encoding="utf-8"))["apps"]
    registry = json.loads((ROOT / "data" / "registry.json").read_text(encoding="utf-8"))["games"]
    tools = {"codes", "calendar", "my", "feed"}
    expected = sorted([s for s in apps if s not in tools] + [g["slug"] for g in registry])
    s5 = _stmt(5)
    block = s5[s5.index("games(game_slug, sort_order) as ("): s5.index("hub_views as (")]
    listed = re.findall(r"\('([a-z0-9-]+)',\s*\d+\)", block)
    assert sorted(listed) == expected, f"게임 목록 불일치: {sorted(listed)} != {expected}"
    assert len(listed) == 14
    app_games = [s for s in apps if s not in tools]
    assert listed[: len(app_games)] == app_games, "앱(독립 허브) 게임 10종 순서"
    assert listed[len(app_games):] == [g["slug"] for g in registry], "registry 게임 4종 순서"
    assert len(set(listed)) == 14, "게임 slug 중복"


def test_report5b_game_kpi_null_and_stage2_verdict():
    s5 = _stmt(5)
    # 게임별 KPI — game_slug 컬럼 없음 → NULL + PENDING_DATA
    assert re.search(r"null::bigint\s+as first_search_browsers", s5)
    assert re.search(r"null::numeric\s+as first_search_attainment_pct", s5)
    assert re.search(r"null::numeric\s+as research_rate_14d_pct", s5)
    assert re.search(r"null::numeric\s+as research_rate_attainment_pct", s5)
    assert "'PENDING_DATA'::text" in s5 and "as computed_kpi_decision" in s5
    # 2단계(UGC/LFG) 오픈 판정 — 150-A feature-flags.ts 와 같은 식(flag AND kpi PASS · fail closed)
    for token in ("HOLD_NO_FLAG_ROW", "HOLD_KPI_FAIL", "HOLD_PENDING_DATA", "OPEN", "READY_NOT_ENABLED"):
        assert token in s5, token
    assert "public.game_tip_features" in s5
    assert "coalesce(f.feature_enabled, false)" in s5
    assert "coalesce(f.kpi_decision, 'PENDING_DATA') = 'PASS'" in s5
    assert "as ugc_open" in s5 and "as lfg_open" in s5 and "as stage2_decision" in s5
    assert "left join public.game_tip_features" in s5 or "left join flags f on f.game_slug = g.game_slug" in s5
    # 활동량 (주간 W7): 허브 조회 · 팁 · LFG
    assert "as hub_pv" in s5 and "as hub_uv" in s5
    assert "as tips_published_total" in s5 and "as tips_pending_total" in s5
    assert "as lfg_posts_week" in s5 and "as lfg_active_posts" in s5
    assert "l.expires_at > now()" in s5
    assert "l.status in ('open', 'full')" in s5
    # 허브 경로 정규식: /{lang}/{slug}(/…)
    assert r"'^/(?:ko|en|zh-hant)/([a-z0-9]+(?:-[a-z0-9]+)*)(?:/|$)'" in s5


def test_report5b_lfg_allowed_list_matches_003_check_constraint():
    ddl = (ROOT / "nextjs-app" / "supabase" / "migrations" / "003_lfg_and_profiles.sql").read_text(encoding="utf-8")
    m = re.search(r"lfg_posts_game_slug_allowed\s+check \(game_slug in \(([^)]*)\)\)", ddl)
    assert m, "003 의 lfg_posts_game_slug_allowed CHECK 를 찾지 못했다"
    allowed = re.findall(r"'([a-z0-9-]+)'", m.group(1))
    assert len(allowed) == 10
    s5 = _stmt(5)
    block = re.search(r"\(g\.game_slug in \(([^)]*)\)\)\s+as lfg_post_allowed", s5, flags=re.S)
    assert block, "lfg_post_allowed 목록 블록을 찾지 못했다"
    listed = re.findall(r"'([a-z0-9-]+)'", block.group(1))
    assert listed == allowed, f"lfg_post_allowed 가 003 CHECK 와 다르다: {listed} != {allowed}"


# ============================================================================ 5. 문서
def test_doc_records_required_points():
    doc = DOC.read_text(encoding="utf-8")
    for token in (
        "172-A", "scaffold_new_game_hub.py", "analytics_weekly_executive.sql",
        "--slug", "--ko", "--en", "--zh", "--out-dir", "--dry-run", "--force",
        "^[a-z0-9-]+$", "10열", "TSV", "i18n", "무결성 테스트",
        "W7", "W14", "Asia/Seoul", "200", "15.0",
        "google", "naver", "dcinside", "arca_live", "direct", "utm",
        "TOP 20", "0건 검색어", "game_tip_features", "HOLD_PENDING_DATA",
        "mobile_share_pct", "NULL", "pglast",
    ):
        assert token in doc, f"문서에 {token!r} 누락"
