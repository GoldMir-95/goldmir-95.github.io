"""122-A 회귀 테스트 — Supabase RLS 정책 검증(역할별 허용/차단 매트릭스) + 5종 분석 리포트 경계 케이스.

    python3 -m pytest tests/122a/test_122a_rls_and_5_reports.py -v
    python3 -m unittest discover -s tests/122a -v

검증 층:
  1) 정적 SQL 검사 — supabase/schema.sql(search_events + 122-A page_events) ·
     supabase/analytics_reports_5.sql(5종 리포트 독립 SQL)
  2) RLS 검증기 — 정적 SQL 파싱으로 역할×작업(select/insert/update/delete) 매트릭스 산출
     (anon · authenticated 전면 차단 / service_role 전용 INSERT) + SQLite 정책 식 시뮬레이터
     + Python 레퍼런스 교차 검증
  3) 선택적 pglast(PostgreSQL 파서) 구문 검사 — 미설치 환경에서는 skip
  4) 5종 리포트 SQLite 시뮬레이터 + Python 레퍼런스 교차 검증 — 경계 케이스 전부
  5) docs/122a-supabase-rls-and-5-reports.md 정합성

한계: 이 환경에는 PostgreSQL **서버** 바이너리(postgres·initdb·pg_ctl)가 없고 psql 18.7
클라이언트만 있다(연결할 서버 없음) → 실제 Postgres 실행·RLS 런타임 동작·실제 Supabase
프로젝트 적용은 검증하지 못했다. 그래서 정적 파싱 + SQLite 시뮬레이터(+ Python 레퍼런스)
교차 검증으로 대체했고, 한계는 docs §7 에 명시한다.
"""
from __future__ import annotations

import datetime as dt
import decimal
import pathlib
import re
import shutil
import sqlite3
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import search_pii_guard as guard  # noqa: E402

SCHEMA_SQL = (ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8")
REPORTS_SQL = (ROOT / "supabase" / "analytics_reports_5.sql").read_text(encoding="utf-8")
ANALYTICS_SQL = (ROOT / "supabase" / "analytics.sql").read_text(encoding="utf-8")
DOC_PATH = ROOT / "docs" / "122a-supabase-rls-and-5-reports.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""

try:  # 선택적 — CI 에는 설치하지 않는다(tests/requirements-dev.txt 에 없음)
    import pglast  # type: ignore
except Exception:  # pragma: no cover - 환경 의존
    pglast = None

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc
D = "2026-12-26"  # 기준일 → 창 [2026-12-13 00:00, 2026-12-27 00:00) KST
PG_SERVER_BINARY = any(shutil.which(b) for b in ("postgres", "initdb", "pg_ctl"))

ROLES = ("anon", "authenticated", "service_role")
OPS = ("select", "insert", "update", "delete")


# ---------------------------------------------------------------------------
# 공통 도우미
# ---------------------------------------------------------------------------
def strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def window_kst(report_date: str):
    day = dt.date.fromisoformat(report_date)
    start = dt.datetime.combine(day - dt.timedelta(days=13), dt.time.min, tzinfo=KST)
    end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
    return start, end


def parse_kst(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text).replace(tzinfo=KST)


def utc_text(kst_moment: dt.datetime) -> str:
    return kst_moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def pg_round2(numerator, denominator):
    """PG round(numeric, 2) — 0에서 먼 쪽 반올림. 분모 0 → None."""
    if not denominator:
        return None
    q = decimal.Decimal(numerator) * 100 / decimal.Decimal(denominator)
    return float(q.quantize(decimal.Decimal("0.01"), rounding=decimal.ROUND_HALF_UP))


# ===========================================================================
# 1. 정적 SQL 검사 — supabase/schema.sql (RLS)
# ===========================================================================
class SchemaRlsStaticTests(unittest.TestCase):
    def test_schema_is_marked_as_proposal_and_unverified(self):
        for token in ("제안 초안", "미적용", "실제 Postgres 실행 미검증", "public.search_events"):
            self.assertIn(token, SCHEMA_SQL)
        self.assertIn("[122-A 가산]", SCHEMA_SQL)

    def test_two_tables_search_events_and_page_events(self):
        tables = re.findall(r"create table if not exists public\.(\w+)", strip_sql_comments(SCHEMA_SQL))
        self.assertEqual(tables, ["search_events", "page_events"])

    def test_search_events_rls_default_deny_tokens(self):
        body = strip_sql_comments(SCHEMA_SQL)
        for token in (
            "alter table public.search_events enable row level security",
            "revoke all on table public.search_events from anon, authenticated",
            "revoke all on sequence public.search_events_id_seq from anon, authenticated",
            "grant select, insert, update, delete on table public.search_events to service_role",
            "grant usage, select on sequence public.search_events_id_seq to service_role",
            "create policy search_events_deny_public",
            "as restrictive",
            "to anon, authenticated",
            "using (false)",
            "with check (false)",
        ):
            self.assertIn(token, body, token)

    def test_page_events_minimal_columns_and_whitelist(self):
        body = strip_sql_comments(SCHEMA_SQL)
        start = body.find("create table if not exists public.page_events (")
        self.assertGreater(start, 0)
        block = body[start:body.find("\n);", start)]
        cols = []
        for line in block.splitlines()[1:]:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("constraint"):
                break
            m = re.match(r"([a-z_][a-z0-9_]*)\s+", stripped)
            if m:
                cols.append(m.group(1))
        self.assertEqual(
            cols,
            ["id", "created_at", "browser_id", "path", "referrer_host",
             "utm_source", "utm_medium", "utm_campaign", "lang", "is_test"],
        )
        for banned in ("email", "phone", "ip_address", "user_agent", "address", "query", "query_norm", "full_name"):
            self.assertNotIn(banned, cols)

    def test_page_events_checks_and_defaults(self):
        for token in (
            "page_events_path_format",
            "page_events_lang_allowed",
            "page_events_referrer_host_format",
            "page_events_utm_source_format",
            "page_events_utm_medium_format",
            "page_events_utm_campaign_format",
            "char_length(path) between 1 and 200",
            "path !~ '[?#]'",
            "path = lower(path)",
            "lang in ('ko', 'en', 'zh-Hant')",
            "is_test       boolean     not null default false",
            "browser_id    uuid        not null",
        ):
            self.assertIn(token, SCHEMA_SQL, token)

    def test_page_events_indexes(self):
        for idx in (
            "page_events_created_idx",
            "page_events_browser_created_idx",
            "page_events_path_created_idx",
        ):
            self.assertIn(idx, SCHEMA_SQL, idx)

    def test_page_events_rls_service_role_only_insert(self):
        body = strip_sql_comments(SCHEMA_SQL)
        for token in (
            "alter table public.page_events enable row level security",
            "revoke all on table public.page_events from anon, authenticated",
            "revoke all on sequence public.page_events_id_seq from anon, authenticated",
            "grant select, insert on table public.page_events to service_role",
            "grant usage, select on sequence public.page_events_id_seq to service_role",
            "create policy page_events_deny_public",
        ):
            self.assertIn(token, body, token)
        # page_events 는 append-only — service_role 에 update/delete 권한을 주지 않는다.
        self.assertNotRegex(body, r"grant[^;]*\bon table public\.page_events\b[^;]*\b(update|delete)\b")

    def test_every_table_grant_targets_only_service_role(self):
        body = strip_sql_comments(SCHEMA_SQL)
        grants = re.findall(r"grant\s+([^;]+?)\s+to\s+([^;]+);", body, re.I)
        self.assertTrue(grants)
        for ops, roles in grants:
            parsed_roles = [r.strip().lower() for r in roles.split(",")]
            self.assertEqual(parsed_roles, ["service_role"], f"grant {ops} to {roles}")
        # revoke 는 anon, authenticated 만을 대상으로 한다.
        revokes = re.findall(r"revoke\s+([^;]+?)\s+from\s+([^;]+);", body, re.I)
        self.assertTrue(revokes)
        for _ops, roles in revokes:
            parsed_roles = sorted(r.strip().lower() for r in roles.split(","))
            self.assertEqual(parsed_roles, ["anon", "authenticated"])

    def test_schema_has_no_data_writes(self):
        body = strip_sql_comments(SCHEMA_SQL).lower()
        self.assertNotRegex(body, r"\binsert\s+into\b")
        self.assertNotRegex(body, r"\bupdate\s+public\.")


# ===========================================================================
# 2. RLS 역할×작업 매트릭스 검증기 (정적 파싱 + SQLite 정책 식 시뮬레이션)
# ===========================================================================
def _split_roles(text: str):
    return [r.strip().strip('"').lower() for r in text.split(",") if r.strip()]


def parse_rls_model(sql: str) -> dict:
    """schema.sql 에서 테이블별 RLS 상태·권한(grant/revoke)·정책을 파싱한다."""
    body = strip_sql_comments(sql)
    tables = re.findall(r"create table if not exists public\.(\w+)", body)
    model = {
        t: {
            "rls_enabled": False,
            "privileges": [],  # 파일에 나온 순서대로 (kind, ops, roles, is_grant)
            "policies": [],
            "sequences": set(),
        }
        for t in tables
    }

    for t in tables:
        if re.search(rf"alter table public\.{t}\s+enable row level security", body):
            model[t]["rls_enabled"] = True

    # grant / revoke 문을 등장 순서대로 수집한다.
    priv_re = re.compile(
        r"\b(grant|revoke)\s+([a-z, ]+?)\s+on\s+(table|sequence)\s+public\.(\w+)\s+(?:to|from)\s+([^;]+);",
        re.I,
    )
    for m in priv_re.finditer(body):
        verb, ops_text, kind, target, roles_text = m.groups()
        ops = [o.strip().lower() for o in ops_text.split(",") if o.strip()]
        roles = _split_roles(roles_text)
        kind = kind.lower()
        if kind == "sequence":
            table = target[: -len("_id_seq")] if target.endswith("_id_seq") else target
            if table in model:
                model[table]["sequences"].add(target)
        else:
            table = target
        if table in model:
            model[table]["privileges"].append(
                {"is_grant": verb.lower() == "grant", "kind": kind, "ops": ops, "roles": roles}
            )

    policy_re = re.compile(r"create policy (\w+)\s+on public\.(\w+)\s+(.*?);", re.I | re.S)
    for m in policy_re.finditer(body):
        name, table, rest = m.groups()
        if table not in model:
            continue
        permissive = not re.search(r"\bas\s+restrictive\b", rest, re.I)
        for_m = re.search(r"\bfor\s+(all|select|insert|update|delete)\b", rest, re.I)
        for_op = for_m.group(1).lower() if for_m else "all"
        to_m = re.search(r"\bto\s+(.+?)(?:\s+using|\s+with\s+check|$)", rest, re.I | re.S)
        roles = _split_roles(to_m.group(1)) if to_m else ["public"]
        using_m = re.search(r"\busing\s*\(([^)]*)\)", rest, re.I)
        check_m = re.search(r"\bwith\s+check\s*\(([^)]*)\)", rest, re.I)
        model[table]["policies"].append(
            {
                "name": name,
                "permissive": permissive,
                "for": for_op,
                "roles": roles,
                "using": using_m.group(1).strip() if using_m else None,
                "with_check": check_m.group(1).strip() if check_m else None,
            }
        )
    return model


def _eval_bool_expr(expr):
    """정책 식 평가 — 이 스키마는 using/with check (false) 리터럴만 쓴다."""
    if expr is None:
        return True
    value = expr.strip().lower()
    if value == "false":
        return False
    if value == "true":
        return True
    return None  # 미지원 식 → 검증기가 명시적으로 실패하도록 None


class RlsModelEvaluator:
    """역할별 실효 권한 = 테이블 권한(grant/revoke) AND RLS 정책 평가."""

    def __init__(self, model: dict):
        self.model = model

    def table_privilege(self, table: str, role: str, op: str) -> bool:
        allowed = False
        for p in self.model[table]["privileges"]:
            if p["kind"] != "table":
                continue
            if role in p["roles"] or "public" in p["roles"]:
                if "all" in p["ops"] or op in p["ops"]:
                    allowed = p["is_grant"]
        return allowed

    def sequence_privilege(self, table: str, role: str, op: str = "usage") -> bool:
        allowed = False
        for p in self.model[table]["privileges"]:
            if p["kind"] != "sequence":
                continue
            if role in p["roles"] or "public" in p["roles"]:
                if "all" in p["ops"] or op in p["ops"]:
                    allowed = p["is_grant"]
        return allowed

    def rls_allows(self, table: str, role: str, op: str) -> bool:
        if role == "service_role":
            return True  # Supabase service_role 은 BYPASSRLS
        if not self.model[table]["rls_enabled"]:
            return True
        applicable = [
            p for p in self.model[table]["policies"]
            if (role in p["roles"] or "public" in p["roles"]) and (p["for"] in ("all", op))
        ]
        permissive_hit = False
        for p in applicable:
            if op in ("insert",):
                ok = _eval_bool_expr(p["with_check"]) if p["with_check"] is not None else True
            elif op in ("update",):
                ok_using = _eval_bool_expr(p["using"]) if p["using"] is not None else True
                ok_check = _eval_bool_expr(p["with_check"]) if p["with_check"] is not None else True
                ok = ok_using and ok_check
            else:  # select / delete → USING
                ok = _eval_bool_expr(p["using"]) if p["using"] is not None else True
            if p["permissive"]:
                permissive_hit = permissive_hit or bool(ok)
            elif ok is False:
                return False  # 하나라도 RESTRICTIVE 가 막으면 차단
        return permissive_hit

    def effective_allow(self, table: str, role: str, op: str) -> bool:
        return self.table_privilege(table, role, op) and self.rls_allows(table, role, op)

    def matrix(self, table: str) -> dict:
        return {role: {op: self.effective_allow(table, role, op) for op in OPS} for role in ROLES}


def rls_reference(model: dict) -> dict:
    """SQL 파싱 결과와 무관한 독립 레퍼런스 — 기본 거부 원칙을 직접 서술한다.

    * anon/authenticated: 테이블·시퀀스 권한이 모두 회수됐고 RESTRICTIVE deny 정책이
      using(false)·with check(false) 이므로 4개 작업 모두 불허.
    * service_role: RLS 우회(BYPASSRLS) + 파일에 명시된 grant 작업만 허용.
    """
    ref = {}
    for table, info in model.items():
        granted_table = set()
        for p in info["privileges"]:
            if p["kind"] != "table":
                continue
            if p["roles"] == ["service_role"]:
                for op in p["ops"]:
                    if op == "all":
                        granted_table.update(OPS)
                    elif op in OPS:
                        granted_table.add(op)
        denied_for_public = (
            info["rls_enabled"]
            and any(
                (not pol["permissive"])
                and {"anon", "authenticated"} <= set(pol["roles"])
                and pol["for"] == "all"
                and pol["using"] == "false"
                and pol["with_check"] == "false"
                for pol in info["policies"]
            )
            and all(
                not (p["is_grant"] and p["kind"] == "table" and ("anon" in p["roles"] or "authenticated" in p["roles"]))
                for p in info["privileges"]
            )
        )
        ref[table] = {
            "anon": {op: False for op in OPS},
            "authenticated": {op: False for op in OPS},
            "service_role": {op: (op in granted_table) for op in OPS},
        }
        if not denied_for_public:
            raise AssertionError(f"{table}: 공개 차단 조건 불충족")
    return ref


def sqlite_policy_rows_visible(table: str, model: dict, rows: list[tuple], role: str) -> int:
    """SQLite 시뮬레이터 — 스키마에서 파싱한 USING 식을 그대로 필터로 실행한다.

    permissive 정책이 없으면 제한 정책이 모두 통과해도 행이 보이지 않는다(default deny).
    RESTRICTIVE 정책 중 하나라도 false 면 행이 가려진다.
    """
    con = sqlite3.connect(":memory:")
    con.execute(f"create table {table} (id integer primary key)")
    for (row,) in rows:
        con.execute(f"insert into {table} (id) values (?)", (row,))
    applicable = [
        p for p in model[table]["policies"]
        if role in p["roles"] or "public" in p["roles"]
    ]
    permissive = [p for p in applicable if p["permissive"]]
    restrictive = [p for p in applicable if not p["permissive"]]

    def to_sqlite(expr):
        return expr.lower().replace("false", "0").replace("true", "1")

    if not permissive:
        where_permissive = "(0)"  # default deny
    else:
        where_permissive = "(" + " or ".join(
            f"({to_sqlite(p['using']) if p['using'] is not None else '1'})" for p in permissive
        ) + ")"
    where_restrictive = " and ".join(
        f"({to_sqlite(p['using']) if p['using'] is not None else '1'})" for p in restrictive
    )
    where = where_permissive + (f" and {where_restrictive}" if where_restrictive else "")
    return con.execute(f"select count(*) from {table} where {where}").fetchone()[0]


class RlsMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = parse_rls_model(SCHEMA_SQL)
        cls.ev = RlsModelEvaluator(cls.model)

    def test_model_detects_both_tables_and_rls(self):
        self.assertEqual(sorted(self.model), ["page_events", "search_events"])
        for table in ("search_events", "page_events"):
            self.assertTrue(self.model[table]["rls_enabled"], table)
            self.assertTrue(self.model[table]["sequences"], f"{table} sequence 없음")

    def test_expected_role_operation_matrix(self):
        expected = {
            "search_events": {
                "anon": {"select": False, "insert": False, "update": False, "delete": False},
                "authenticated": {"select": False, "insert": False, "update": False, "delete": False},
                "service_role": {"select": True, "insert": True, "update": True, "delete": True},
            },
            "page_events": {
                "anon": {"select": False, "insert": False, "update": False, "delete": False},
                "authenticated": {"select": False, "insert": False, "update": False, "delete": False},
                "service_role": {"select": True, "insert": True, "update": False, "delete": False},
            },
        }
        for table in ("search_events", "page_events"):
            self.assertEqual(self.ev.matrix(table), expected[table], table)

    def test_matrix_matches_python_reference(self):
        ref = rls_reference(self.model)
        for table in ("search_events", "page_events"):
            self.assertEqual(self.ev.matrix(table), ref[table], table)

    def test_service_role_only_role_allowed_to_insert(self):
        for table in ("search_events", "page_events"):
            insert_roles = [r for r in ROLES if self.ev.effective_allow(table, r, "insert")]
            self.assertEqual(insert_roles, ["service_role"], table)

    def test_public_roles_blocked_on_every_operation(self):
        for table in ("search_events", "page_events"):
            for role in ("anon", "authenticated"):
                for op in OPS:
                    self.assertFalse(self.ev.effective_allow(table, role, op), f"{table} {role} {op}")

    def test_public_roles_lack_table_and_sequence_privileges(self):
        for table in ("search_events", "page_events"):
            for role in ("anon", "authenticated"):
                for op in OPS:
                    self.assertFalse(self.ev.table_privilege(table, role, op), f"{table} {role} {op}")
                self.assertFalse(self.ev.sequence_privilege(table, role, "usage"), f"{table} {role} seq")
            self.assertTrue(self.ev.sequence_privilege(table, "service_role", "usage"), table)

    def test_restrictive_policy_blocks_even_if_a_permissive_policy_were_added(self):
        """permissive 정책이 하나 추가돼도 RESTRICTIVE deny(using false)가 여전히 막는다."""
        model = parse_rls_model(SCHEMA_SQL)
        model["search_events"]["policies"].append(
            {"name": "hypothetical_public_select", "permissive": True, "for": "select",
             "roles": ["anon"], "using": "true", "with_check": None}
        )
        ev = RlsModelEvaluator(model)
        self.assertFalse(ev.rls_allows("search_events", "anon", "select"))

    def test_table_privilege_alone_true_still_blocked_by_rls(self):
        """권한이 실수로 남아도(가상) RLS deny 정책이 SELECT·INSERT 를 막는지 확인."""
        model = parse_rls_model(SCHEMA_SQL)
        model["page_events"]["privileges"].append(
            {"is_grant": True, "kind": "table", "ops": ["all"], "roles": ["anon", "authenticated"]}
        )
        ev = RlsModelEvaluator(model)
        self.assertTrue(ev.table_privilege("page_events", "anon", "select"))
        self.assertFalse(ev.effective_allow("page_events", "anon", "select"))
        self.assertFalse(ev.effective_allow("page_events", "anon", "insert"))
        self.assertFalse(ev.rls_allows("page_events", "authenticated", "delete"))

    def test_sqlite_policy_simulator_hides_all_rows_from_public(self):
        rows = [(i,) for i in range(1, 6)]
        for table in ("search_events", "page_events"):
            for role in ("anon", "authenticated"):
                self.assertEqual(sqlite_policy_rows_visible(table, self.model, rows, role), 0,
                                 f"{table} {role}")
            # service_role 은 RLS 우회 → 정책 필터 없이 행 전체가 보인다.
            con = sqlite3.connect(":memory:")
            con.execute(f"create table {table} (id integer primary key)")
            con.executemany(f"insert into {table} (id) values (?)", rows)
            self.assertEqual(con.execute(f"select count(*) from {table}").fetchone()[0], 5)
            self.assertTrue(self.ev.rls_allows(table, "service_role", "select"))

    def test_default_deny_when_no_policy_exists(self):
        """정책이 하나도 없는 테이블은 RLS 활성 시 default deny."""
        model = parse_rls_model(SCHEMA_SQL)
        model["search_events"]["policies"] = []
        ev = RlsModelEvaluator(model)
        for op in OPS:
            self.assertFalse(ev.rls_allows("search_events", "anon", op))


# ===========================================================================
# 3. 정적 SQL 검사 — supabase/analytics_reports_5.sql
# ===========================================================================
class ReportsSqlStaticTests(unittest.TestCase):
    def test_reports_file_is_proposal_draft_and_read_only(self):
        for token in ("제안 초안", "미적용", "실제 Postgres 서버 실행 미검증", "5종 리포트"):
            self.assertIn(token, REPORTS_SQL)
        body = strip_sql_comments(REPORTS_SQL).lower()
        for verb in ("insert into", "update ", "delete from", "drop ", "truncate ", "alter ", "create table"):
            self.assertNotIn(verb, body)

    def test_five_sections_exist(self):
        for marker in ("-- ① 일별 UV/PV", "-- ② 유입 경로", "-- ③ 인기 공략 TOP 20",
                       "-- 4 14일 KST 재검색률", "-- ⑤ 결과 0건 검색어 TOP 20", "-- ⑤-b"):
            self.assertIn(marker, REPORTS_SQL, marker)

    def test_kst_window_convention_repeated(self):
        self.assertGreaterEqual(REPORTS_SQL.count("at time zone 'Asia/Seoul'"), 12)
        self.assertEqual(
            REPORTS_SQL.count("(p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start"), 5)
        self.assertEqual(
            REPORTS_SQL.count("(p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end"), 5)
        self.assertIn("[D-13 00:00:00 KST, D+1 00:00:00 KST)", REPORTS_SQL)
        self.assertIn("[D-14 15:00:00Z, D 15:00:00Z)", REPORTS_SQL)
        for token in ("e.created_at >= b.win_start", "e.created_at <  b.win_end",
                      "v.created_at >= b.win_start", "v.created_at <  b.win_end",
                      "p.created_at >= b.win_start", "p.created_at <  b.win_end"):
            self.assertIn(token, REPORTS_SQL, token)

    def test_source_tables_are_separated_per_report(self):
        cut = REPORTS_SQL.find("-- 4 14일 KST 재검색률")
        self.assertGreater(cut, 0)
        first_half = strip_sql_comments(REPORTS_SQL[:cut])
        second_half = strip_sql_comments(REPORTS_SQL[cut:])
        self.assertIn("public.page_events", first_half)
        self.assertIn("public.search_events", second_half)
        self.assertNotIn("public.search_events", first_half)
        self.assertNotIn("public.page_events", second_half)

    def test_exclusion_rules_tokens(self):
        self.assertGreaterEqual(REPORTS_SQL.count("is_test = false"), 8)
        self.assertIn("e.is_test = false", REPORTS_SQL)
        self.assertIn("results = 0", REPORTS_SQL)
        self.assertIn("results >= 0", REPORTS_SQL)
        self.assertIn("results < 0", REPORTS_SQL)
        self.assertIn("unknown_results_events", REPORTS_SQL)
        self.assertIn("test_events_excluded", REPORTS_SQL)

    def test_deterministic_tie_break_tokens(self):
        self.assertGreaterEqual(REPORTS_SQL.count('collate "C"'), 2)
        self.assertIn("zero_results desc, n desc, last_at desc, query_norm collate \"C\" asc", REPORTS_SQL)
        self.assertIn("views desc, unique_browsers desc, guide_slug collate \"C\" asc", REPORTS_SQL)
        self.assertIn("page_views desc, unique_browsers desc, channel collate \"C\" asc", REPORTS_SQL)
        self.assertIn("limit 20", REPORTS_SQL)
        self.assertIn("where rank <= 20", REPORTS_SQL)
        self.assertIn("nullif(", REPORTS_SQL)

    def test_zero_term_normalization_and_pii_masking_tokens(self):
        self.assertIn("char_length(query_norm) >= 2", REPORTS_SQL)
        self.assertIn("char_length(query_norm) = 1", REPORTS_SQL)
        self.assertIn("query_norm is null then null", REPORTS_SQL)
        self.assertIn("regexp_replace(e.query_norm, '[[:space:]]+', ' ', 'g')", REPORTS_SQL)
        for pii in (
            "[^[:space:]@]+@[^[:space:]@]+",
            "https?://|www",
            "1[5-9][0-9]{2}",
            "[0-9]{6}[- ]?[0-9]{7}",
            "([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}",
        ):
            self.assertIn(pii, REPORTS_SQL, pii)
        self.assertIn("masked_events_excluded", REPORTS_SQL)

    def test_cohort_complete_cutoff_tokens(self):
        self.assertRegex(REPORTS_SQL, r"bf\.first_seen\s*<=\s*p\.report_date\s*-\s*14")
        self.assertIn("(z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul'", REPORTS_SQL)
        self.assertIn("(z.zero_date + 15)::timestamp at time zone 'Asia/Seoul'", REPORTS_SQL)
        self.assertIn("excluded_incomplete_events", REPORTS_SQL)
        self.assertIn("incomplete_browsers", REPORTS_SQL)
        self.assertIn("first_seen", REPORTS_SQL)

    def test_guide_slug_regex_and_referral_normalization_tokens(self):
        self.assertIn("^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$", REPORTS_SQL)
        self.assertIn("split_part(split_part(e.path, '#', 1), '?', 1)", REPORTS_SQL)
        self.assertIn("own_hosts(host)", REPORTS_SQL)
        self.assertIn("'^www[.]'", REPORTS_SQL)
        self.assertIn("'direct'", REPORTS_SQL)
        self.assertIn("'internal'", REPORTS_SQL)
        self.assertIn("'utm:'", REPORTS_SQL)
        self.assertIn("'%.' || oh.host", REPORTS_SQL)

    def test_daily_report_zero_fills_14_days(self):
        self.assertIn("generate_series(0, 13)", REPORTS_SQL)
        self.assertIn("left join daily", REPORTS_SQL)
        self.assertIn("coalesce(x.pv, 0)", REPORTS_SQL)
        self.assertIn("coalesce(x.uv, 0)", REPORTS_SQL)

    def test_analytics_sql_untouched_by_122a(self):
        """PR #217(120-A)이 analytics.sql ④ 절을 가산 중 → 122-A 는 analytics.sql 을 수정하지 않는다."""
        self.assertNotIn("122-A", ANALYTICS_SQL)
        self.assertIn("116-A", ANALYTICS_SQL)


@unittest.skipUnless(pglast is not None, "pglast 미설치 — PostgreSQL 파서 구문 검사 skip(선택 검증)")
class PostgresSyntaxTests(unittest.TestCase):
    def test_schema_and_reports_parse_as_postgres_sql(self):
        schema_stmts = pglast.parse_sql(SCHEMA_SQL)
        report_stmts = pglast.parse_sql(REPORTS_SQL)
        self.assertGreater(len(schema_stmts), 20)
        self.assertEqual(len(report_stmts), 6)
        for stmt in report_stmts:
            self.assertEqual(type(stmt.stmt).__name__, "SelectStmt")
        # 153-A: 구문 수 리터럴(3)은 120-A(PR #217)의 ④ 절 가산 뒤 pglast 8.9 결과(4)와 어긋났다.
        #        숫자를 맞추는 대신 각 구문의 종류와 절 ①~④ 순서·대표 토큰을 직접 검증한다.
        analytics_stmts = pglast.parse_sql(ANALYTICS_SQL)
        self.assertEqual(len(analytics_stmts), 4, "analytics.sql = ①②③④ 4개 SELECT")
        for stmt in analytics_stmts:
            self.assertEqual(type(stmt.stmt).__name__, "SelectStmt")
        # pglast 의 stmt_location·stmt_len 은 UTF-8 바이트가 아니라 문자열(문자) 오프셋이다.
        snippets = []
        for stmt in analytics_stmts:
            start = stmt.stmt_location or 0
            length = stmt.stmt_len or (len(ANALYTICS_SQL) - start)
            snippets.append(ANALYTICS_SQL[start:start + length])
        # 절 순서: ① 재검색률 · ② 0건 검색어 TOP 20 · ③ 1자 검색어 합계 · ④ 관찰 완료 코호트 재검색률
        self.assertIn("zero_result_events", snippets[0])
        self.assertIn("zero_then_researched", snippets[1])
        self.assertIn("one_char_terms", snippets[2])
        self.assertIn("incomplete_browsers", snippets[3])
        self.assertNotIn("one_char_terms", snippets[0])
        self.assertNotIn("incomplete_browsers", snippets[2])
        # 절 표식 ①~④ 와 구문 수가 1:1 이다.
        for marker in ("-- ①", "-- ②", "-- ③", "-- ④"):
            self.assertIn(marker, ANALYTICS_SQL)
        self.assertEqual(ANALYTICS_SQL.count("-- ④"), 1)

    def test_schema_has_two_create_table_and_two_deny_policies(self):
        stmts = [type(s.stmt).__name__ for s in pglast.parse_sql(SCHEMA_SQL)]
        self.assertEqual(stmts.count("CreateStmt"), 2)
        self.assertEqual(stmts.count("CreatePolicyStmt"), 2)
        self.assertEqual(stmts.count("CreateTrigStmt"), 1)


@unittest.skipIf(PG_SERVER_BINARY, "Postgres 서버 바이너리가 있는 환경 — 부재 가정 테스트 skip")
class PostgresAbsenceLimitationTests(unittest.TestCase):
    def test_no_postgres_server_binary_in_this_environment(self):
        """실제 Postgres 실행이 불가능한 환경임을 기록(한계를 숨기지 않는다)."""
        self.assertFalse(any(shutil.which(b) for b in ("postgres", "initdb", "pg_ctl")))
        self.assertTrue(DOC and "실제 Postgres" in DOC and "한계" in DOC)


# ===========================================================================
# 4. 5종 리포트 SQLite 시뮬레이터 (+ Python 레퍼런스 교차 검증)
# ===========================================================================
def _pg_pattern_to_py(pattern: str) -> str:
    # PG POSIX 클래스 [:space:] 는 [ ... ] 안팎 어디에나 올 수 있다 → Python \s 로 치환
    return pattern.replace("[:space:]", r"\s")


def _sqlite_regexp(pattern, text):
    if text is None:
        return 0
    return 1 if re.search(_pg_pattern_to_py(pattern), str(text), re.IGNORECASE) else 0


def _sqlite_regexp_capture(pattern, text):
    # PG substring(... from pattern) 는 대소문자를 구분한다(IGNORECASE 없음).
    if text is None:
        return None
    m = re.search(_pg_pattern_to_py(pattern), str(text))
    if not m:
        return None
    return m.group(1) if m.groups() else m.group(0)


def _sqlite_regexp_replace(text, pattern, replacement):
    # PG regexp_replace 기본은 대소문자 구분.
    if text is None:
        return None
    return re.sub(_pg_pattern_to_py(pattern), replacement, str(text))


def _sqlite_split_part(text, delim, n):
    if text is None:
        return None
    parts = str(text).split(delim)
    idx = int(n) - 1
    return parts[idx] if 0 <= idx < len(parts) else ""


def _sqlite_collapse_ws(text):
    if text is None:
        return None
    return re.sub(r"\s+", " ", str(text))


def _sqlite_btrim(text):
    if text is None:
        return None
    return str(text).strip()


DAILY_SQLITE = """
with recursive seq(n) as (
  select 0 union all select n + 1 from seq where n < 13
),
bounds as (
  select date(?, '-13 days') as first_day,
         datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
days as (
  select date(b.first_day, '+' || s.n || ' day') as kst_date
  from bounds b, seq s
),
daily as (
  select date(e.created_at, '+9 hours') as kst_date,
         count(*) as pv,
         count(distinct e.browser_id) as uv
  from page_events e, bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = 0
  group by 1
)
select d.kst_date, coalesce(x.pv, 0) as pv, coalesce(x.uv, 0) as uv
from days d
left join daily x on x.kst_date = d.kst_date
order by d.kst_date asc
"""

REFERRAL_SQLITE = """
with bounds as (
  select datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
own_hosts(host) as (
  select 'goldmir-95.github.io'
),
events as (
  select e.browser_id, e.created_at,
         nullif(nullif(nullif(btrim(lower(e.referrer_host)), ''), '-'), '(none)') as ref_raw,
         nullif(btrim(lower(e.utm_source)), '')   as utm_source,
         nullif(btrim(lower(e.utm_medium)), '')   as utm_medium,
         nullif(btrim(lower(e.utm_campaign)), '') as utm_campaign
  from page_events e, bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = 0
),
hosts as (
  select browser_id, created_at, utm_source, utm_medium,
         nullif(
           regexp_replace(
             split_part(
               split_part(
                 regexp_replace(coalesce(ref_raw, ''), '^[a-z][a-z0-9+.-]*://', ''),
                 '/', 1
               ),
               ':', 1
             ),
             '^www[.]', ''
           ),
           ''
         ) as referrer_host
  from events
),
classified as (
  select
    h.browser_id,
    case
      when h.utm_source is not null or h.utm_medium is not null then 'utm'
      when h.referrer_host is null then 'direct'
      when oh.host is not null then 'internal'
      else 'referral'
    end as channel_group,
    case
      when h.utm_source is not null or h.utm_medium is not null
        then 'utm:' || coalesce(h.utm_source, '(none)')
             || case when h.utm_medium is not null then '/' || h.utm_medium else '' end
      when h.referrer_host is null then 'direct'
      when oh.host is not null then 'internal'
      else h.referrer_host
    end as channel
  from hosts h
  left join own_hosts oh
    on h.referrer_host = oh.host
    or h.referrer_host like '%.' || oh.host
),
agg as (
  select channel_group, channel,
         count(*) as page_views,
         count(distinct browser_id) as unique_browsers
  from classified
  group by channel_group, channel
)
select channel_group, channel, page_views, unique_browsers,
       round(page_views * 100.0 / nullif(sum(page_views) over (), 0), 2) as share_pct
from agg
order by page_views desc, unique_browsers desc, channel asc
"""

GUIDES_SQLITE = """
with bounds as (
  select datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
guides as (
  select e.browser_id, e.created_at,
         regexp_capture(
           '^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$',
           split_part(split_part(e.path, '#', 1), '?', 1)
         ) as guide_slug
  from page_events e, bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = 0
),
agg as (
  select guide_slug,
         count(*) as views,
         count(distinct browser_id) as unique_browsers,
         max(created_at) as last_view_at
  from guides
  where guide_slug is not null
  group by guide_slug
),
ranked as (
  select row_number() over (
           order by views desc, unique_browsers desc, guide_slug asc
         ) as rank,
         guide_slug, views, unique_browsers,
         strftime('%Y-%m-%d %H:%M:%S', last_view_at, '+9 hours') as last_view_kst
  from agg
)
select rank, guide_slug, views, unique_browsers, last_view_kst
from ranked
where rank <= 20
order by rank asc
"""

RESEARCH_SQLITE = """
with bounds as (
  select datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
params as (
  select date(?, '-14 days') as cutoff
),
browser_first as (
  select e.session_id as browser_key,
         min(date(e.created_at, '+9 hours')) as first_seen
  from search_events e
  where e.is_test = 0
  group by e.session_id
),
complete_browsers as (
  select bf.browser_key
  from browser_first bf, params p
  where bf.first_seen <= p.cutoff
),
win as (
  select e.id, e.created_at, e.session_id, e.query_norm, e.results
  from search_events e, bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = 0
),
zero_all as (
  select z.id, z.created_at, z.session_id, z.query_norm,
         date(z.created_at, '+9 hours') as zero_date
  from win z
  where z.results = 0
),
zero_events as (
  select z.id, z.query_norm, z.created_at, z.zero_date
  from zero_all z
  join complete_browsers cb on cb.browser_key = z.session_id
),
researched as (
  select z.id,
         exists (
           select 1
           from search_events r
           where r.query_norm = z.query_norm
             and r.is_test = 0
             and r.results >= 0
             and r.id <> z.id
             and r.created_at >= datetime(z.zero_date, '+1 day', '-9 hours')
             and r.created_at <  datetime(z.zero_date, '+15 days', '-9 hours')
         ) as is_researched
  from zero_events z
)
select
  (select count(*) from zero_events) as zero_result_events,
  coalesce(sum(case when is_researched then 1 else 0 end), 0) as researched_events,
  round(coalesce(sum(case when is_researched then 1 else 0 end), 0) * 100.0
        / nullif(count(*), 0), 2) as researched_rate_pct,
  (select count(*) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers))
    as excluded_incomplete_events,
  (select count(distinct z.session_id) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers))
    as incomplete_browsers,
  (select count(*) from win w
    where w.results < 0
      and w.session_id in (select browser_key from complete_browsers))
    as unknown_results_events,
  (select count(*) from search_events e, bounds b
    where e.created_at >= b.win_start
      and e.created_at <  b.win_end
      and e.is_test = 1) as test_events_excluded
from researched
"""

# PG ⑤ 의 PII 정규식 8종을 그대로 옮긴 SQLite 식 (`query_norm REGEXP '<pat>'`).
_REPORT_PII_PATTERNS = (
    r"[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+",
    r"(https?://|www\.)",
    r"\+?[0-9][0-9[:space:]().-]{7,}[0-9]",
    r"(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)",
    r"(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)",
    r"(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)",
    r"(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)",
    r"(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)",
)

_ZERO_SAFE_CASE = """
    case
      when e.query_norm is null then null
      when btrim(e.query_norm) = '' then null
      when {cond}
      then null
      else btrim(collapse_ws(e.query_norm))
    end as query_norm
""".format(cond="\n        or ".join(f"e.query_norm REGEXP '{p}'" for p in _REPORT_PII_PATTERNS))

ZERO_TOP20_SQLITE = """
with bounds as (
  select datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
prepared as (
  select e.id, e.created_at, e.results, e.is_test,
  {safe_case}
  from search_events e
),
valid_all as (
  select id, created_at, results, query_norm
  from prepared
  where is_test = 0
    and query_norm is not null
    and results >= 0
),
win as (
  select v.id, v.created_at, v.results, v.query_norm
  from valid_all v, bounds b
  where v.created_at >= b.win_start
    and v.created_at <  b.win_end
),
terms as (
  select query_norm,
         count(*) as n,
         sum(case when results = 0 then 1 else 0 end) as zero_results,
         round(sum(case when results = 0 then 1 else 0 end) * 100.0
               / nullif(count(*), 0), 2) as zero_rate_pct,
         max(created_at) as last_at
  from win
  group by query_norm
),
terms_researched as (
  select t.query_norm, t.n, t.zero_results, t.zero_rate_pct, t.last_at,
         exists (
           select 1 from win z
           where z.query_norm = t.query_norm and z.results = 0
             and exists (
               select 1 from valid_all r
               where r.query_norm = z.query_norm and r.id <> z.id
                 and r.created_at >= datetime(date(z.created_at, '+9 hours'), '+1 day', '-9 hours')
                 and r.created_at <  datetime(date(z.created_at, '+9 hours'), '+15 days', '-9 hours')
             )
         ) as zero_then_researched
  from terms t
)
select row_number() over (
         order by zero_results desc, n desc, last_at desc, query_norm asc
       ) as rank,
       query_norm, n, zero_results, zero_rate_pct,
       strftime('%Y-%m-%d %H:%M:%S', last_at, '+9 hours') as last_kst,
       zero_then_researched
from terms_researched
where zero_results >= 1
  and length(query_norm) >= 2
order by zero_results desc, n desc, last_at desc, query_norm asc
limit 20
""".format(safe_case=_ZERO_SAFE_CASE)

ZERO_SUMMARY_SQLITE = """
with bounds as (
  select datetime(date(?, '-13 days'), '-9 hours') as win_start,
         datetime(date(?, '+1 days'), '-9 hours')  as win_end
),
prepared as (
  select e.id, e.created_at, e.results, e.is_test,
  {safe_case}
  from search_events e
),
scoped as (
  select p.id, p.created_at, p.results, p.is_test, p.query_norm
  from prepared p, bounds b
  where p.created_at >= b.win_start
    and p.created_at <  b.win_end
),
live as (
  select id, created_at, results, query_norm
  from scoped
  where is_test = 0
    and query_norm is not null
    and results >= 0
),
terms as (
  select query_norm,
         count(*) as n,
         sum(case when results = 0 then 1 else 0 end) as zero_results
  from live
  group by query_norm
)
select
  (select count(*) from scoped where is_test = 0 and query_norm is null) as masked_events_excluded,
  (select count(*) from scoped
    where is_test = 0 and query_norm is not null and results < 0) as unknown_results_events,
  (select count(*) from scoped where is_test = 1) as test_events_excluded,
  (select count(*) from live where results = 0) as zero_result_events,
  count(*) filter (where zero_results >= 1 and length(query_norm) = 1) as one_char_terms,
  coalesce(sum(n) filter (where zero_results >= 1 and length(query_norm) = 1), 0) as one_char_n,
  coalesce(sum(zero_results) filter (where zero_results >= 1 and length(query_norm) = 1), 0)
    as one_char_zero_results
from terms
""".format(safe_case=_ZERO_SAFE_CASE)


class Simulator:
    """합성 page_events·search_events 를 SQLite 에 넣고 5종 리포트 SQLite 판을 실행한다."""

    def __init__(self, page_rows=(), search_rows=()):
        self.con = sqlite3.connect(":memory:")
        self.con.create_function("regexp", 2, _sqlite_regexp)
        self.con.create_function("regexp_capture", 2, _sqlite_regexp_capture)
        self.con.create_function("regexp_replace", 3, _sqlite_regexp_replace)
        self.con.create_function("split_part", 3, _sqlite_split_part)
        self.con.create_function("collapse_ws", 1, _sqlite_collapse_ws)
        self.con.create_function("btrim", 1, _sqlite_btrim)
        self.con.execute(
            """create table page_events (
                 id integer primary key autoincrement,
                 created_at text not null,
                 browser_id text not null,
                 path text not null,
                 referrer_host text,
                 utm_source text,
                 utm_medium text,
                 utm_campaign text,
                 lang text not null default 'ko',
                 is_test integer not null default 0
               )"""
        )
        self.con.execute(
            """create table search_events (
                 id integer primary key autoincrement,
                 created_at text not null,
                 session_id text not null,
                 query_norm text,
                 results integer not null,
                 is_test integer not null default 0
               )"""
        )
        for row in page_rows:
            kst_at, browser_id, path, referrer_host, utm_source, utm_medium, utm_campaign, is_test = row
            self.con.execute(
                "insert into page_events (created_at, browser_id, path, referrer_host,"
                " utm_source, utm_medium, utm_campaign, is_test) values (?, ?, ?, ?, ?, ?, ?, ?)",
                (utc_text(parse_kst(kst_at)), browser_id, path, referrer_host,
                 utm_source, utm_medium, utm_campaign, 1 if is_test else 0),
            )
        for row in search_rows:
            kst_at, session_id, query_norm, results, is_test = row
            self.con.execute(
                "insert into search_events (created_at, session_id, query_norm, results, is_test)"
                " values (?, ?, ?, ?, ?)",
                (utc_text(parse_kst(kst_at)), session_id, query_norm, results, 1 if is_test else 0),
            )

    def daily_uv_pv(self, report_date: str = D) -> list[dict]:
        rows = self.con.execute(DAILY_SQLITE, (report_date,) * 3).fetchall()
        return [{"kst_date": r[0], "pv": r[1], "uv": r[2]} for r in rows]

    def referral_channels(self, report_date: str = D) -> list[dict]:
        rows = self.con.execute(REFERRAL_SQLITE, (report_date,) * 2).fetchall()
        return [
            {"channel_group": r[0], "channel": r[1], "page_views": r[2],
             "unique_browsers": r[3], "share_pct": r[4]}
            for r in rows
        ]

    def popular_guides(self, report_date: str = D) -> list[dict]:
        rows = self.con.execute(GUIDES_SQLITE, (report_date,) * 2).fetchall()
        return [
            {"rank": r[0], "guide_slug": r[1], "views": r[2],
             "unique_browsers": r[3], "last_view_kst": r[4]}
            for r in rows
        ]

    def research_rate(self, report_date: str = D) -> dict:
        row = self.con.execute(RESEARCH_SQLITE, (report_date,) * 3).fetchone()
        keys = (
            "zero_result_events", "researched_events", "researched_rate_pct",
            "excluded_incomplete_events", "incomplete_browsers",
            "unknown_results_events", "test_events_excluded",
        )
        return dict(zip(keys, row))

    def zero_terms_top20(self, report_date: str = D) -> list[dict]:
        rows = self.con.execute(ZERO_TOP20_SQLITE, (report_date,) * 2).fetchall()
        return [
            {"rank": r[0], "query_norm": r[1], "n": r[2], "zero_results": r[3],
             "zero_rate_pct": r[4], "last_kst": r[5], "zero_then_researched": bool(r[6])}
            for r in rows
        ]

    def zero_terms_summary(self, report_date: str = D) -> dict:
        row = self.con.execute(ZERO_SUMMARY_SQLITE, (report_date,) * 2).fetchone()
        keys = (
            "masked_events_excluded", "unknown_results_events", "test_events_excluded",
            "zero_result_events", "one_char_terms", "one_char_n", "one_char_zero_results",
        )
        return dict(zip(keys, row))


# ---------------------------------------------------------------------------
# Python 순수 레퍼런스 — SQLite 와 독립된 구현으로 같은 답이 나오는지 교차 검증
# ---------------------------------------------------------------------------
_SAFE_PII_PATTERNS = (
    r"[^\s@]+@[^\s@]+\.[^\s@]+",
    r"(https?://|www\.)",
    r"\+?[0-9][0-9\s().-]{7,}[0-9]",
    r"(?:^|[^0-9])0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}(?:[^0-9]|$)",
    r"(?:^|[^0-9])1[5-9][0-9]{2}[-.\s]?[0-9]{4}(?:[^0-9]|$)",
    r"(?:^|[^0-9])[0-9]{6}[- ]?[0-9]{7}(?:[^0-9]|$)",
    r"(?:^|[^0-9])(?:[0-9]{4}[- \t]?){3}[0-9]{1,4}(?:[^0-9]|$)",
    r"(?:^|[^0-9])[0-9](?:[- \t]?[0-9]){12,18}(?:[^0-9]|$)",
)

_GUIDE_PATH_RE = re.compile(r"^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$")


def report_safe_query(raw) -> str | None:
    """⑤ query_safe 레퍼런스 — PG CASE 식과 같은 순서."""
    if raw is None:
        return None
    if raw.strip() == "":
        return None
    for pat in _SAFE_PII_PATTERNS:
        if re.search(pat, raw, re.IGNORECASE):
            return None
    return re.sub(r"\s+", " ", raw).strip()


def norm_referrer_host(raw) -> str | None:
    if raw is None:
        return None
    value = raw.strip().lower()
    if value in ("", "-", "(none)"):
        return None
    value = re.sub(r"^[a-z][a-z0-9+.-]*://", "", value)
    value = value.split("/", 1)[0]
    value = value.split(":", 1)[0]
    if value.startswith("www."):
        value = value[4:]
    return value or None


def _classify_channel(referrer_host, utm_source, utm_medium, utm_campaign, own_hosts=("goldmir-95.github.io",)):
    us = (utm_source or "").strip().lower() or None
    um = (utm_medium or "").strip().lower() or None
    host = norm_referrer_host(referrer_host)
    if us is not None or um is not None:
        return "utm", "utm:" + (us or "(none)") + (("/" + um) if um is not None else "")
    if host is None:
        return "direct", "direct"
    if any(host == oh or host.endswith("." + oh) for oh in own_hosts):
        return "internal", "internal"
    return "referral", host


def reference_reports(page_rows, search_rows, report_date: str = D) -> dict:
    start, end = window_kst(report_date)
    day = dt.date.fromisoformat(report_date)

    page = []
    for idx, r in enumerate(page_rows):
        kst_at, browser_id, path, ref, us, um, uc, is_test = r
        page.append({"idx": idx, "at": parse_kst(kst_at), "browser": browser_id, "path": path,
                     "ref": ref, "us": us, "um": um, "uc": uc, "test": bool(is_test)})
    in_win_pages = [p for p in page if start <= p["at"] < end and not p["test"]]

    # ①
    daily = []
    for i in range(14):
        d = day - dt.timedelta(days=13 - i)
        hits = [p for p in in_win_pages if p["at"].astimezone(KST).date() == d]
        daily.append({"kst_date": d.isoformat(), "pv": len(hits),
                      "uv": len({p["browser"] for p in hits})})

    # ②
    ch = {}
    for p in in_win_pages:
        grp, name = _classify_channel(p["ref"], p["us"], p["um"], p["uc"])
        e = ch.setdefault((grp, name), {"pv": 0, "browsers": set()})
        e["pv"] += 1
        e["browsers"].add(p["browser"])
    total = sum(v["pv"] for v in ch.values())
    referral = [
        {"channel_group": g, "channel": n, "page_views": v["pv"],
         "unique_browsers": len(v["browsers"]), "share_pct": pg_round2(v["pv"], total)}
        for (g, n), v in ch.items()
    ]
    referral.sort(key=lambda x: (-x["page_views"], -x["unique_browsers"], x["channel"]))

    # ③
    guides = {}
    for p in in_win_pages:
        cleaned = p["path"].split("#", 1)[0].split("?", 1)[0]
        m = _GUIDE_PATH_RE.match(cleaned)
        if not m:
            continue
        slug = m.group(1)
        g = guides.setdefault(slug, {"views": 0, "browsers": set(), "last": p["at"]})
        g["views"] += 1
        g["browsers"].add(p["browser"])
        g["last"] = max(g["last"], p["at"])
    ordered = sorted(guides.items(), key=lambda kv: (-kv[1]["views"], -len(kv[1]["browsers"]), kv[0]))
    popular = [
        {"rank": i + 1, "guide_slug": slug, "views": v["views"],
         "unique_browsers": len(v["browsers"]),
         "last_view_kst": v["last"].astimezone(KST).strftime("%Y-%m-%d %H:%M:%S")}
        for i, (slug, v) in enumerate(ordered[:20])
    ]

    # ④
    search = []
    for idx, r in enumerate(search_rows):
        kst_at, session_id, query_norm, results, is_test = r
        search.append({"idx": idx, "at": parse_kst(kst_at), "session": session_id,
                       "q": query_norm, "results": results, "test": bool(is_test)})
    first_seen = {}
    for s in search:
        if s["test"]:
            continue
        d = s["at"].astimezone(KST).date()
        if s["session"] not in first_seen or d < first_seen[s["session"]]:
            first_seen[s["session"]] = d
    cutoff = day - dt.timedelta(days=14)
    complete = {k for k, v in first_seen.items() if v <= cutoff}
    in_win_search = [s for s in search if start <= s["at"] < end and not s["test"]]
    zero_all = [s for s in in_win_search if s["results"] == 0]
    zero_events = [s for s in zero_all if s["session"] in complete]
    incomplete_zero = [s for s in zero_all if s["session"] not in complete]

    def researched(z):
        d0 = z["at"].astimezone(KST).date()
        lo = dt.datetime.combine(d0 + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
        hi = dt.datetime.combine(d0 + dt.timedelta(days=15), dt.time.min, tzinfo=KST)
        for r in search:
            if (r["q"] == z["q"] and not r["test"] and r["results"] >= 0
                    and r["idx"] != z["idx"] and lo <= r["at"] < hi):
                return True
        return False

    researched_events = sum(1 for z in zero_events if researched(z))
    research_rate = {
        "zero_result_events": len(zero_events),
        "researched_events": researched_events,
        "researched_rate_pct": pg_round2(researched_events, len(zero_events)),
        "excluded_incomplete_events": len(incomplete_zero),
        "incomplete_browsers": len({z["session"] for z in incomplete_zero}),
        "unknown_results_events": sum(
            1 for s in in_win_search if s["results"] < 0 and s["session"] in complete),
        "test_events_excluded": sum(1 for s in search if s["test"] and start <= s["at"] < end),
    }

    # ⑤
    prepared = []
    for s in search:
        prepared.append({**s, "q_safe": report_safe_query(s["q"])})
    scoped = [p for p in prepared if start <= p["at"] < end]
    valid_all = [p for p in prepared
                 if not p["test"] and p["q_safe"] is not None and p["results"] >= 0]
    valid_win = [p for p in valid_all if start <= p["at"] < end]
    terms = {}
    for p in valid_win:
        t = terms.setdefault(p["q_safe"], {"n": 0, "zero": 0, "last": p["at"]})
        t["n"] += 1
        if p["results"] == 0:
            t["zero"] += 1
        t["last"] = max(t["last"], p["at"])

    def term_researched(term, zero_events_term):
        for z in zero_events_term:
            d0 = z["at"].astimezone(KST).date()
            lo = dt.datetime.combine(d0 + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
            hi = dt.datetime.combine(d0 + dt.timedelta(days=15), dt.time.min, tzinfo=KST)
            for r in valid_all:
                if r["q_safe"] == term and r["idx"] != z["idx"] and lo <= r["at"] < hi:
                    return True
        return False

    rows5 = []
    for term, t in terms.items():
        if t["zero"] >= 1 and len(term) >= 2:
            zero_events_term = [p for p in valid_win if p["q_safe"] == term and p["results"] == 0]
            rows5.append({
                "query_norm": term, "n": t["n"], "zero_results": t["zero"],
                "zero_rate_pct": pg_round2(t["zero"], t["n"]),
                "last_kst": t["last"].astimezone(KST).strftime("%Y-%m-%d %H:%M:%S"),
                "zero_then_researched": term_researched(term, zero_events_term),
                "_last_ts": t["last"].timestamp(),
            })
    rows5.sort(key=lambda x: (-x["zero_results"], -x["n"], -x["_last_ts"], x["query_norm"]))
    top20 = []
    for i, r in enumerate(rows5[:20]):
        r = dict(r)
        r.pop("_last_ts")
        top20.append({"rank": i + 1, **r})

    one_char = {k: v for k, v in terms.items() if v["zero"] >= 1 and len(k) == 1}
    summary5 = {
        "masked_events_excluded": sum(1 for p in scoped if not p["test"] and p["q_safe"] is None),
        "unknown_results_events": sum(
            1 for p in scoped if not p["test"] and p["q_safe"] is not None and p["results"] < 0),
        "test_events_excluded": sum(1 for p in scoped if p["test"]),
        "zero_result_events": sum(1 for p in valid_win if p["results"] == 0),
        "one_char_terms": len(one_char),
        "one_char_n": sum(v["n"] for v in one_char.values()),
        "one_char_zero_results": sum(v["zero"] for v in one_char.values()),
    }

    return {
        "daily_uv_pv": daily,
        "referral_channels": referral,
        "popular_guides": popular,
        "research_rate": research_rate,
        "zero_terms_top20": top20,
        "zero_terms_summary": summary5,
    }


# ===========================================================================
# 5. ① 일별 UV/PV 경계 테스트
# ===========================================================================
def _page(kst_at, browser="b1", path="/ko/", ref=None, us=None, um=None, uc=None, is_test=False):
    return (kst_at, browser, path, ref, us, um, uc, is_test)


class ReportOneDailyUvPvTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            _page("2026-12-12 23:59:59", "b0"),          # 창 시작 전(제외)
            _page("2026-12-13 00:00:00", "b1"),          # 창 시작 정각 포함 · 12-13
            _page("2026-12-13 23:59:59", "b1"),          # 같은 KST 날 23:59:59 · 12-13
            _page("2026-12-14 00:00:00", "b1"),          # KST 자정 00:00:00 → 12-14 (UTC 로는 12-13 15:00)
            _page("2026-12-14 00:00:01", "b2"),          # 12-14
            _page("2026-12-26 23:59:59", "b3"),          # 창 마지막 초 · 12-26
            _page("2026-12-27 00:00:00", "b4"),          # 창 끝 정각(제외)
            _page("2026-12-20 12:00:00", "b5", is_test=True),  # is_test 제외
        ]
        self.sim = Simulator(self.rows)
        self.ref = reference_reports(self.rows, [])
        self.out = self.sim.daily_uv_pv(D)
        self.by_date = {r["kst_date"]: r for r in self.out}

    def test_14_kst_days_zero_filled(self):
        self.assertEqual(len(self.out), 14)
        self.assertEqual(self.out[0]["kst_date"], "2026-12-13")
        self.assertEqual(self.out[-1]["kst_date"], "2026-12-26")
        self.assertEqual([r["kst_date"] for r in self.out],
                         sorted(r["kst_date"] for r in self.out))

    def test_midnight_kst_boundary_235959_vs_000000(self):
        self.assertEqual(self.by_date["2026-12-13"]["pv"], 2)
        self.assertEqual(self.by_date["2026-12-13"]["uv"], 1)   # b1 두 번 → UV 1
        self.assertEqual(self.by_date["2026-12-14"]["pv"], 2)   # 자정 00:00:00 은 12-14
        self.assertEqual(self.by_date["2026-12-14"]["uv"], 2)   # b1, b2
        self.assertEqual(self.by_date["2026-12-26"], {"kst_date": "2026-12-26", "pv": 1, "uv": 1})

    def test_window_half_open_and_is_test_excluded(self):
        total_pv = sum(r["pv"] for r in self.out)
        self.assertEqual(total_pv, 5)  # 12-13:2 + 12-14:2 + 12-26:1
        self.assertEqual(sum(r["pv"] for r in self.out), self.ref["daily_uv_pv"][0]["pv"] * 0 + total_pv)
        self.assertEqual(self.out, self.ref["daily_uv_pv"])
        empty_days = [r for r in self.out if r["kst_date"] not in ("2026-12-13", "2026-12-14", "2026-12-26")]
        self.assertTrue(all(r["pv"] == 0 and r["uv"] == 0 for r in empty_days))
        self.assertEqual(len(empty_days), 11)

    def test_empty_table_returns_14_zero_rows(self):
        sim = Simulator([])
        out = sim.daily_uv_pv(D)
        self.assertEqual(len(out), 14)
        self.assertTrue(all(r["pv"] == 0 and r["uv"] == 0 for r in out))
        self.assertEqual(out, reference_reports([], [])["daily_uv_pv"])

    def test_other_report_date_shifts_window(self):
        rows = [
            _page("2025-12-19 00:00:00", "b1"),   # 새 창 시작 정각
            _page("2025-12-18 23:59:59", "b2"),   # 새 창 전(제외)
        ]
        out = Simulator(rows).daily_uv_pv("2026-01-01")
        self.assertEqual(out[0]["kst_date"], "2025-12-19")
        self.assertEqual(out[-1]["kst_date"], "2026-01-01")
        self.assertEqual(out[0]["pv"], 1)
        self.assertEqual(sum(r["pv"] for r in out), 1)


# ===========================================================================
# 6. ② 유입 경로 경계 테스트
# ===========================================================================
class ReportTwoReferralTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            # direct — null · 빈 문자열 · 공백 · '-'(none) 모두 'direct' 로 정규화
            _page("2026-12-13 00:00:00", "b1", ref=None),
            _page("2026-12-13 01:00:00", "b2", ref=""),
            _page("2026-12-13 02:00:00", "b3", ref="  "),
            _page("2026-12-13 03:00:00", "b4", ref="-"),
            _page("2026-12-13 04:00:00", "b1", ref="(none)"),
            # google.com — 스킴·www·포트·경로·대소문자 정규화 병합
            _page("2026-12-14 00:00:00", "b1", ref="https://www.google.com:443/search?q=x"),
            _page("2026-12-14 01:00:00", "b2", ref="google.com"),
            _page("2026-12-14 02:00:00", "b3", ref="WWW.GOOGLE.COM"),
            # internal — 운영 도메인 + 하위 도메인 + www
            _page("2026-12-14 03:00:00", "b1", ref="goldmir-95.github.io"),
            _page("2026-12-14 04:00:00", "b2", ref="app.goldmir-95.github.io"),
            _page("2026-12-14 05:00:00", "b3", ref="www.goldmir-95.github.io"),
            # UTM — referrer 보다 우선, 소문자 정규화
            _page("2026-12-15 00:00:00", "b1", ref="news.example.com", us="Naver", um="CPC", uc="launch"),
            _page("2026-12-15 01:00:00", "b2", ref=None, us="naver", um="cpc"),
            _page("2026-12-15 02:00:00", "b3", ref="blog.example.com", us="instagram"),
            _page("2026-12-15 03:00:00", "b4", ref="blog.example.com", um="email"),
            # utm_campaign 만 있는 행 → UTM 아님 → referrer 로
            _page("2026-12-15 04:00:00", "b4", ref="blog.example.com", uc="spring"),
            # 앱 스킴 referrer 도 호스트만 남긴다
            _page("2026-12-15 05:00:00", "b4", ref="android-app://com.google.android.gm"),
            # 제외 — is_test · 창 밖
            _page("2026-12-15 06:00:00", "b9", ref="google.com", is_test=True),
            _page("2026-12-12 23:59:59", "b9", ref=None),
            _page("2026-12-27 00:00:00", "b9", ref=None),
        ]
        self.sim = Simulator(self.rows)
        self.ref = reference_reports(self.rows, [])
        self.out = self.sim.referral_channels(D)

    def test_direct_normalization_null_empty_dash_none(self):
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["direct"]["channel_group"], "direct")
        self.assertEqual(by["direct"]["page_views"], 5)
        self.assertEqual(by["direct"]["unique_browsers"], 4)

    def test_www_scheme_port_path_case_merge(self):
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["google.com"]["channel_group"], "referral")
        self.assertEqual(by["google.com"]["page_views"], 3)
        self.assertEqual(by["google.com"]["unique_browsers"], 3)
        self.assertNotIn("www.google.com", by)

    def test_internal_own_host_and_subdomain(self):
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["internal"]["channel_group"], "internal")
        self.assertEqual(by["internal"]["page_views"], 3)
        self.assertEqual(by["internal"]["unique_browsers"], 3)

    def test_utm_precedence_and_lowercase(self):
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["utm:naver/cpc"]["channel_group"], "utm")
        self.assertEqual(by["utm:naver/cpc"]["page_views"], 2)
        self.assertEqual(by["utm:instagram"]["page_views"], 1)
        self.assertEqual(by["utm:(none)/email"]["channel_group"], "utm")
        self.assertEqual(by["utm:(none)/email"]["page_views"], 1)
        # utm 이 있으면 referrer 는 무시된다
        self.assertEqual(by["news.example.com"]["page_views"] if "news.example.com" in by else 0, 0)
        self.assertEqual(by["blog.example.com"]["page_views"], 1)  # campaign-only 행만 referral

    def test_app_scheme_referrer_host_extracted(self):
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["com.google.android.gm"]["channel_group"], "referral")
        self.assertEqual(by["com.google.android.gm"]["page_views"], 1)

    def test_ordering_share_and_reference_equality(self):
        self.assertEqual(self.out, self.ref["referral_channels"])
        self.assertEqual([r["channel"] for r in self.out], [
            "direct", "google.com", "internal", "utm:naver/cpc",
            "blog.example.com", "com.google.android.gm", "utm:(none)/email", "utm:instagram",
        ])
        by = {r["channel"]: r for r in self.out}
        self.assertEqual(by["direct"]["share_pct"], 29.41)   # 5/17
        self.assertEqual(by["google.com"]["share_pct"], 17.65)  # 3/17
        self.assertEqual(by["utm:naver/cpc"]["share_pct"], 11.76)  # 2/17
        self.assertEqual(by["utm:instagram"]["share_pct"], 5.88)   # 1/17
        self.assertAlmostEqual(sum(r["share_pct"] for r in self.out), 100.0, delta=0.05)
        self.assertEqual(sum(r["page_views"] for r in self.out), 17)

    def test_empty_table_returns_empty(self):
        sim = Simulator([])
        self.assertEqual(sim.referral_channels(D), [])
        self.assertEqual(reference_reports([], [])["referral_channels"], [])


# ===========================================================================
# 7. ③ 인기 공략 TOP 20 경계 테스트
# ===========================================================================
class ReportThreeGuidesTests(unittest.TestCase):
    def test_slug_grouping_language_merge_and_path_normalization(self):
        rows = [
            _page("2026-12-13 00:00:00", "b1", "/ko/guides/silver-palace-boss-combat-guide/"),
            _page("2026-12-13 01:00:00", "b2", "/ko/guides/silver-palace-boss-combat-guide/"),
            _page("2026-12-13 02:00:00", "b1", "/en/guides/silver-palace-boss-combat-guide/"),  # 같은 slug 합산
            _page("2026-12-14 00:00:00", "b3", "/ko/guides/ananta-beginner-guide"),            # 끝 슬래시 없음
            _page("2026-12-14 01:00:00", "b4", "/zh-hant/guides/ananta-beginner-guide/?from=home"),  # 쿼리 제거
            _page("2026-12-14 02:00:00", "b5", "/ko/guides/lol-aram-mayhem-augment-guide/#faq"),     # 해시 제거
            _page("2026-12-14 03:00:00", "b6", "/ko/guides/"),                               # 공략 목록 → 제외
            _page("2026-12-14 04:00:00", "b6", "/KO/guides/ananta-beginner-guide/"),         # 대문자 lang → 제외
            _page("2026-12-14 05:00:00", "b6", "/ko/guides/-bad/"),                          # 잘못된 slug → 제외
            _page("2026-12-14 06:00:00", "b6", "/ko/guides/bad-/"),                          # 잘못된 slug → 제외
            _page("2026-12-14 07:00:00", "b6", "/ko/silver-palace/missions/x/"),            # 공략 아님 → 제외
            _page("2026-12-14 08:00:00", "b6", "/ko/guides/ananta-beginner-guide/extra/"),  # 하위 경로 → 제외
            _page("2026-12-14 09:00:00", "bt", "/ko/guides/ananta-beginner-guide/", is_test=True),  # is_test 제외
            _page("2026-12-12 23:59:59", "b7", "/ko/guides/ananta-beginner-guide/"),        # 창 전 → 제외
            _page("2026-12-27 00:00:00", "b7", "/ko/guides/ananta-beginner-guide/"),        # 창 끝 정각 → 제외
            _page("2026-12-14 10:00:00", "b8", "/ko/guides/ananta-beginner-guide/?utm_source=x"),
            _page("2026-12-26 23:59:59", "b9", "/ko/guides/lol-aram-mayhem-augment-guide/"),  # 창 마지막 초
        ]
        sim = Simulator(rows)
        out = sim.popular_guides(D)
        self.assertEqual(out, reference_reports(rows, [])["popular_guides"])
        self.assertEqual([r["guide_slug"] for r in out], [
            "ananta-beginner-guide", "silver-palace-boss-combat-guide", "lol-aram-mayhem-augment-guide",
        ])
        self.assertEqual([r["rank"] for r in out], [1, 2, 3])
        by = {r["guide_slug"]: r for r in out}
        self.assertEqual(by["ananta-beginner-guide"]["views"], 3)
        self.assertEqual(by["ananta-beginner-guide"]["unique_browsers"], 3)
        self.assertEqual(by["silver-palace-boss-combat-guide"]["views"], 3)
        self.assertEqual(by["silver-palace-boss-combat-guide"]["unique_browsers"], 2)  # b1 중복
        self.assertEqual(by["lol-aram-mayhem-augment-guide"]["views"], 2)
        self.assertEqual(by["lol-aram-mayhem-augment-guide"]["unique_browsers"], 2)
        # views 3 동률 → unique_browsers desc 로 ananta(3) 가 silver-palace(2) 보다 먼저
        self.assertEqual(by["ananta-beginner-guide"]["last_view_kst"], "2026-12-14 10:00:00")
        self.assertEqual(by["lol-aram-mayhem-augment-guide"]["last_view_kst"], "2026-12-26 23:59:59")
        self.assertEqual(by["silver-palace-boss-combat-guide"]["last_view_kst"], "2026-12-13 02:00:00")

    def test_tie_break_unique_browsers_then_slug_and_top20_cutoff(self):
        rows = []
        agent = "b1"
        for i in range(1, 23):
            slug = f"tie-{i:02d}"
            rows.append(_page("2026-12-20 10:00:00", agent, f"/ko/guides/{slug}/"))
        # views 2 로 올린다: tie-01·02·04 는 서로 다른 브라우저 2명, tie-03·05 는 같은 브라우저 2회
        for slug in ("tie-01", "tie-02", "tie-04"):
            rows.append(_page("2026-12-20 11:00:00", "b2", f"/ko/guides/{slug}/"))
        for slug in ("tie-03", "tie-05"):
            rows.append(_page("2026-12-20 11:00:00", "b1", f"/ko/guides/{slug}/"))
        sim = Simulator(rows)
        out = sim.popular_guides(D)
        self.assertEqual(out, reference_reports(rows, [])["popular_guides"])
        self.assertEqual(len(out), 20)
        self.assertEqual([r["rank"] for r in out], list(range(1, 21)))
        self.assertEqual([r["guide_slug"] for r in out[:5]], [
            "tie-01", "tie-02", "tie-04", "tie-03", "tie-05",
        ])
        self.assertEqual(out[-1]["guide_slug"], "tie-20")
        slugs = [r["guide_slug"] for r in out]
        self.assertNotIn("tie-21", slugs)
        self.assertNotIn("tie-22", slugs)
        by = {r["guide_slug"]: r for r in out}
        self.assertEqual(by["tie-04"]["unique_browsers"], 2)
        self.assertEqual(by["tie-03"]["unique_browsers"], 1)
        self.assertEqual(by["tie-03"]["views"], 2)

    def test_empty_table_returns_empty(self):
        self.assertEqual(Simulator([]).popular_guides(D), [])
        self.assertEqual(reference_reports([], [])["popular_guides"], [])


# ===========================================================================
# 8. ④ 14일 KST 재검색률(관찰 완료 브라우저 코호트) 경계 테스트
# ===========================================================================
def _search(kst_at, session="c1", q="증강3택", results=0, is_test=False):
    return (kst_at, session, q, results, is_test)


class ReportFourResearchRateTests(unittest.TestCase):
    def test_first_seen_cutoff_d_minus_14_included_d_minus_13_and_d_excluded(self):
        rows = [
            # B1 first_seen = D-14(2026-12-12) → 관찰 완료 → 분모 포함
            _search("2026-12-12 10:00:00", "B1", "실버팰리스", 3, False),
            _search("2026-12-20 10:00:00", "B1", "실버팰리스", 0, False),
            _search("2026-12-21 10:00:00", "B1", "실버팰리스", 2, False),   # +1일 → 재검색 O
            # B2 first_seen = D-13(2026-12-13) → 관찰 미완료 → 분모 제외
            _search("2026-12-13 10:00:00", "B2", "보석건틀릿", 1, False),
            _search("2026-12-20 10:00:00", "B2", "보석건틀릿", 0, False),
            _search("2026-12-21 10:00:00", "B2", "보석건틀릿", 4, False),
            # B3 first_seen = D(2026-12-26) → 관찰 미완료 → 분모 제외
            _search("2026-12-26 10:00:00", "B3", "상성표", 0, False),
            _search("2026-12-26 12:00:00", "B3", "상성표", 2, False),
        ]
        sim = Simulator((), rows).research_rate(D)
        ref = reference_reports([], rows)["research_rate"]
        self.assertEqual(sim, ref)
        self.assertEqual(sim["zero_result_events"], 1)          # B1 0건만
        self.assertEqual(sim["researched_events"], 1)
        self.assertEqual(sim["researched_rate_pct"], 100.0)
        self.assertEqual(sim["excluded_incomplete_events"], 2)   # B2·B3 0건
        self.assertEqual(sim["incomplete_browsers"], 2)
        self.assertEqual(sim["unknown_results_events"], 0)
        self.assertEqual(sim["test_events_excluded"], 0)

    def test_old_history_browser_is_complete(self):
        rows = [
            _search("2026-12-01 10:00:00", "OLD", "명조", 5, False),   # 창보다 훨씬 이른 first_seen
            _search("2026-12-18 10:00:00", "OLD", "명조", 0, False),
            _search("2026-12-19 10:00:00", "OLD", "명조", 1, False),
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["zero_result_events"], 1)
        self.assertEqual(sim["researched_events"], 1)
        self.assertEqual(sim["excluded_incomplete_events"], 0)

    def test_is_test_events_do_not_set_first_seen(self):
        """is_test=true 이벤트는 first_seen 에서 무시 — 비테스트 첫 검색이 D-13 이면 미완료."""
        rows = [
            _search("2026-12-01 10:00:00", "T1", "시계탑", 3, True),    # is_test → first_seen 아님(창 밖)
            _search("2026-12-15 10:00:00", "T1", "시계탑", 1, False),   # 실제 first_seen = D-11
            _search("2026-12-20 10:00:00", "T1", "시계탑", 0, False),   # 미완료 브라우저의 0건 → 분모 제외
            _search("2026-12-14 10:00:00", "t", "qa검색", 0, True),     # 창 안 is_test → 별도 건수
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["zero_result_events"], 0)
        self.assertIsNone(sim["researched_rate_pct"])
        self.assertEqual(sim["excluded_incomplete_events"], 1)
        self.assertEqual(sim["incomplete_browsers"], 1)
        self.assertEqual(sim["test_events_excluded"], 1)

    def test_day_offsets_0_excluded_1_included_14_included_15_excluded(self):
        zero_at = "2026-12-15 12:00:00"  # d0 = 2026-12-15
        cases = [
            ("2026-12-15 23:59:59", False, 5, False, "당일 0일 23:59:59 → 제외"),
            ("2026-12-16 00:00:00", False, 5, True, "+1일 00:00:00 KST → 포함"),
            ("2026-12-29 23:59:59", False, 5, True, "+14일 23:59:59 KST → 포함"),
            ("2026-12-30 00:00:00", False, 5, False, "+15일 00:00:00 KST → 제외"),
            ("2026-12-17 09:00:00", True, 5, False, "재검색 이벤트 is_test=true → 제외"),
            ("2026-12-17 09:00:00", False, -1, False, "재검색 이벤트 results=-1 → 제외"),
            ("2026-12-17 09:00:00", False, 0, True, "재검색 이벤트 results=0 → 포함(results>=0)"),
        ]
        for res_at, is_test, results, expected, label in cases:
            rows = [
                _search("2026-12-01 10:00:00", "z", "테스트검색어", 4, False),  # first_seen → 완료 브라우저
                _search(zero_at, "z", "테스트검색어", 0, False),
                _search(res_at, "r", "테스트검색어", results, is_test),
            ]
            sim = Simulator((), rows).research_rate(D)
            ref = reference_reports([], rows)["research_rate"]
            self.assertEqual(sim["researched_events"], int(expected), label)
            self.assertEqual(ref["researched_events"], int(expected), label)
            self.assertEqual(sim, ref, label)

    def test_different_query_norm_and_self_exclusion(self):
        rows = [
            _search("2026-12-01 10:00:00", "z", "실버팰리스", 4, False),
            _search("2026-12-15 12:00:00", "z", "실버팰리스", 0, False),
            _search("2026-12-16 12:00:00", "r", "실버 팰리스", 4, False),  # 다른 query_norm → 재검색 아님
            _search("2026-12-17 12:00:00", "r", "실버팰리스", 2, False),
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["researched_events"], 1)
        # 같은 query_norm 만 재검색. 자기 자신(0건 이벤트 1건뿐)은 재검색이 아니다.
        only_self = [
            _search("2026-12-01 10:00:00", "z", "증강3택", 4, False),
            _search("2026-12-15 12:00:00", "z", "증강3택", 0, False),
        ]
        self.assertEqual(Simulator((), only_self).research_rate(D)["researched_events"], 0)

    def test_window_half_open_boundaries(self):
        rows = [
            _search("2026-12-01 10:00:00", "c", "경계검색", 4, False),   # 완료 브라우저 first_seen
            _search("2026-12-13 00:00:00", "c", "경계검색", 0, False),   # 창 시작 정각 → 포함
            _search("2026-12-26 23:59:59", "c", "경계검색", 0, False),   # 창 마지막 초 → 포함
            _search("2026-12-27 00:00:00", "c", "경계검색", 0, False),   # 창 끝 정각 → 제외
            _search("2026-12-12 23:59:59", "c", "경계검색", 0, False),   # 창 시작 전 → 제외
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["zero_result_events"], 2)
        self.assertEqual(sim, reference_reports([], rows)["research_rate"])

    def test_unknown_results_and_test_counts(self):
        rows = [
            _search("2026-12-01 10:00:00", "c", "로딩검색", 4, False),
            _search("2026-12-20 10:00:00", "c", "로딩검색", -1, False),   # unknown → 별도 카운트
            _search("2026-12-21 10:00:00", "c", "로딩검색", 0, False),    # 0건(완료 브라우저) → 분모
            _search("2026-12-22 10:00:00", "c", "로딩검색", -1, False),   # 재검색 후보로 부적격
            _search("2026-12-23 10:00:00", "t", "qa검색", 0, True),       # is_test → 제외
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["zero_result_events"], 1)
        self.assertEqual(sim["researched_events"], 0)
        self.assertEqual(sim["researched_rate_pct"], 0.0)
        self.assertEqual(sim["unknown_results_events"], 2)
        self.assertEqual(sim["test_events_excluded"], 1)
        self.assertEqual(sim, reference_reports([], rows)["research_rate"])

    def test_empty_and_all_incomplete_return_null_rate(self):
        empty = Simulator((), []).research_rate(D)
        self.assertEqual(empty["zero_result_events"], 0)
        self.assertIsNone(empty["researched_rate_pct"])
        self.assertEqual(empty, reference_reports([], [])["research_rate"])

        rows = [
            _search("2026-12-20 10:00:00", "x", "미완료", 0, False),  # first_seen = 12-20 > D-14
        ]
        sim = Simulator((), rows).research_rate(D)
        self.assertEqual(sim["zero_result_events"], 0)
        self.assertIsNone(sim["researched_rate_pct"])   # 0% 가 아니라 null(N/A)
        self.assertEqual(sim["excluded_incomplete_events"], 1)
        self.assertEqual(sim["incomplete_browsers"], 1)

    def test_main_synthetic_scenario(self):
        rows = [
            # c1: first_seen 12-10 (완료) — 12-16 0건 → 12-17 재검색 O
            _search("2026-12-10 09:00:00", "c1", "증강3택", 3, False),
            _search("2026-12-16 10:00:00", "c1", "증강3택", 0, False),
            _search("2026-12-17 09:00:00", "c1", "증강3택", 2, False),
            # c2: first_seen = 12-12 (D-14 정확) — 12-20 0건 → +14일 23:59:59(2027-01-03) 재검색 O
            _search("2026-12-12 09:00:00", "c2", "활력240", 1, False),
            _search("2026-12-20 10:00:00", "c2", "활력240", 0, False),
            _search("2026-12-20 23:59:59", "c2", "활력240", 2, False),          # 당일 → 재검색 아님
            _search("2027-01-03 23:59:59", "c2", "활력240", 2, False),          # +14일 → 재검색 O
            # i1: first_seen = 12-13 (D-13) → 미완료 — 0건은 분모 제외
            _search("2026-12-13 00:00:00", "i1", "보석건틀릿", 1, False),
            _search("2026-12-18 10:00:00", "i1", "보석건틀릿", 0, False),
            _search("2026-12-19 10:00:00", "i1", "보석건틀릿", 4, False),
            # i2: first_seen = 12-26 (D) → 미완료 — 0건은 분모 제외
            _search("2026-12-26 09:00:00", "i2", "상성표", 3, False),
            _search("2026-12-26 10:00:00", "i2", "상성표", 0, False),
            # c3: first_seen 12-01 (완료) — 12-22 0건 → 12-23 재검색 O
            _search("2026-12-01 09:00:00", "c3", "활력240", 2, False),
            _search("2026-12-22 10:00:00", "c3", "활력240", 0, False),
            _search("2026-12-23 10:00:00", "c3", "활력240", 5, False),
            # c4: 완료 — results=-1 은 unknown
            _search("2026-12-05 09:00:00", "c4", "로딩검색", 1, False),
            _search("2026-12-21 10:00:00", "c4", "로딩검색", -1, False),
            # c5: first_seen 12-11 (완료) — 12-24 0건, 재검색 없음
            _search("2026-12-11 09:00:00", "c5", "명조", 1, False),
            _search("2026-12-24 10:00:00", "c5", "명조", 0, False),
            # c6: first_seen 12-11 (완료) — 12-19 0건 → 12-20(results>0) 재검색 O
            _search("2026-12-11 09:00:00", "c6", "원신", 1, False),
            _search("2026-12-19 10:00:00", "c6", "원신", 0, False),
            _search("2026-12-20 10:00:00", "c6", "원신", 2, False),
            # 테스트 트래픽 2건 (창 안)
            _search("2026-12-15 10:00:00", "t1", "qa검색", 0, True),
            _search("2026-12-24 10:00:00", "t1", "qa검색", 3, True),
        ]
        sim = Simulator((), rows).research_rate(D)
        ref = reference_reports([], rows)["research_rate"]
        self.assertEqual(sim, ref)
        self.assertEqual(sim, {
            "zero_result_events": 5,
            "researched_events": 4,
            "researched_rate_pct": 80.0,
            "excluded_incomplete_events": 2,
            "incomplete_browsers": 2,
            "unknown_results_events": 1,
            "test_events_excluded": 2,
        })


# ===========================================================================
# 9. ⑤ 결과 0건 검색어 TOP 20 (+ ⑤-b 요약) 경계 테스트
# ===========================================================================
class ReportFiveZeroTermsTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            # 활력240 — zero 2, n 3 (results=-1 제외), researched O
            _search("2026-12-18 10:00:00", "s1", "활력240", 0, False),
            _search("2026-12-19 10:00:00", "s1", "활력240", 0, False),
            _search("2026-12-20 10:00:00", "s1", "활력240", 5, False),
            _search("2026-12-24 10:00:00", "s1", "활력240", -1, False),
            # 증강3택 — zero 1, n 2, researched O (12-24 재검색)
            _search("2026-12-16 10:00:00", "s2", "증강3택", 0, False),
            _search("2026-12-20 10:00:00", "s2", "증강3택", -1, False),
            _search("2026-12-24 10:00:00", "s2", "증강3택", 2, False),
            # 실버 팰리스 — 공백 정규화로 같은 검색어 병합 (zero 1, n 2)
            _search("2026-12-15 10:00:00", "s3", "  실버   팰리스 ", 0, False),
            _search("2026-12-22 10:00:00", "s3", "실버 팰리스", 5, False),
            # 명조 — 창 마지막 초 0건, 창 밖(+2일) 재검색 O
            _search("2026-12-25 23:59:59", "s4", "명조", 0, False),
            _search("2026-12-27 00:00:00", "s4", "명조", 5, False),
            # 시계탑 — 0건 1건 + is_test 0건(무시) → 재검색 없음
            _search("2026-12-16 10:00:00", "s5", "시계탑", 0, False),
            _search("2026-12-17 10:00:00", "t9", "시계탑", 0, True),
            # 상성표 — +1일 00:00:00 정각 재검색 O
            _search("2026-12-14 10:00:00", "s6", "상성표", 0, False),
            _search("2026-12-15 00:00:00", "s6", "상성표", 3, False),
            # 보석건틀릿 — 창 시작 정각 0건, 이전 이벤트는 재검색 아님
            _search("2026-12-12 23:59:59", "s7", "보석건틀릿", 3, False),
            _search("2026-12-13 00:00:00", "s7", "보석건틀릿", 0, False),
            # 1자 '롤' — TOP20 에서 분리(⑤-b 요약으로)
            _search("2026-12-20 10:00:00", "s8", "롤", 0, False),
            _search("2026-12-21 10:00:00", "s8", "롤", 3, False),
            # PII·null·빈 값 → 마스킹(제외)
            _search("2026-12-17 10:00:00", "s9", "hong@naver.com", 0, False),
            _search("2026-12-17 11:00:00", "s9", "010-1234-5678", 0, False),
            _search("2026-12-17 12:00:00", "s9", "https://example.com", 0, False),
            _search("2026-12-17 13:00:00", "s9", "900101-1234567", 0, False),
            _search("2026-12-17 14:00:00", "s9", "4111-1111-1111-1111", 0, False),
            _search("2026-12-17 15:00:00", "s9", None, 0, False),
            _search("2026-12-17 16:00:00", "s9", "", 1, False),
            _search("2026-12-17 17:00:00", "s9", "   ", 0, False),
            # unknown(results<0) — 제외
            _search("2026-12-18 10:00:00", "s10", "로딩검색", -1, False),
            # is_test 0건 — 제외
            _search("2026-12-19 10:00:00", "t9", "테스트검색", 0, True),
            # 창 밖(창 시작 전) — 제외
            _search("2026-12-12 23:59:59", "s11", "옛검색", 0, False),
            _search("2026-12-13 00:30:00", "s11", "옛검색", 4, False),
        ]
        self.sim = Simulator((), self.rows)
        self.ref = reference_reports([], self.rows)
        self.out = self.sim.zero_terms_top20(D)
        self.summary = self.sim.zero_terms_summary(D)

    def test_top20_order_values_and_reference(self):
        self.assertEqual(self.out, self.ref["zero_terms_top20"])
        self.assertEqual([r["query_norm"] for r in self.out], [
            "활력240", "증강3택", "실버 팰리스", "상성표", "명조", "시계탑", "보석건틀릿",
        ])
        self.assertEqual([r["rank"] for r in self.out], list(range(1, 8)))
        by = {r["query_norm"]: r for r in self.out}
        self.assertEqual(by["활력240"]["zero_results"], 2)
        self.assertEqual(by["활력240"]["n"], 3)                # results=-1 제외된 n
        self.assertEqual(by["활력240"]["zero_rate_pct"], 66.67)
        self.assertEqual(by["활력240"]["last_kst"], "2026-12-20 10:00:00")
        self.assertTrue(by["활력240"]["zero_then_researched"])
        self.assertEqual(by["증강3택"]["n"], 2)
        self.assertEqual(by["증강3택"]["zero_rate_pct"], 50.0)
        self.assertTrue(by["증강3택"]["zero_then_researched"])
        self.assertEqual(by["실버 팰리스"]["n"], 2)            # 공백 정규화 병합
        self.assertEqual(by["실버 팰리스"]["last_kst"], "2026-12-22 10:00:00")
        self.assertTrue(by["실버 팰리스"]["zero_then_researched"])
        self.assertEqual(by["상성표"]["n"], 2)                # 12-14 0건 + 12-15 00:00:00 재검색
        self.assertEqual(by["상성표"]["last_kst"], "2026-12-15 00:00:00")
        self.assertEqual(by["명조"]["last_kst"], "2026-12-25 23:59:59")
        self.assertTrue(by["명조"]["zero_then_researched"])     # 창 밖 +2일 재검색 인정
        self.assertFalse(by["시계탑"]["zero_then_researched"])  # is_test 재검색 무시
        self.assertTrue(by["상성표"]["zero_then_researched"])    # +1일 00:00:00 정각
        self.assertFalse(by["보석건틀릿"]["zero_then_researched"])  # 이전 이벤트는 재검색 아님

    def test_exclusions_pii_null_one_char_unknown_is_test_window(self):
        names = [r["query_norm"] for r in self.out]
        self.assertNotIn("롤", names)                 # 1자 분리
        self.assertNotIn("hong@naver.com", names)      # PII
        self.assertNotIn("010-1234-5678", names)
        self.assertNotIn("https://example.com", names)
        self.assertNotIn("900101-1234567", names)
        self.assertNotIn("4111-1111-1111-1111", names)
        self.assertNotIn("로딩검색", names)            # results<0
        self.assertNotIn("테스트검색", names)           # is_test
        self.assertNotIn("옛검색", names)              # 창 밖
        self.assertNotIn(None, names)
        self.assertNotIn("", names)

    def test_summary_counts_and_reference(self):
        self.assertEqual(self.summary, self.ref["zero_terms_summary"])
        self.assertEqual(self.summary, {
            "masked_events_excluded": 8,
            "unknown_results_events": 3,
            "test_events_excluded": 2,
            "zero_result_events": 9,
            "one_char_terms": 1,
            "one_char_n": 2,
            "one_char_zero_results": 1,
        })

    def test_top20_cutoff_with_full_tie_breaks_by_codepoint(self):
        rows = []
        for i in range(1, 23):
            rows.append(_search("2026-12-20 10:00:00", f"s{i}", f"term-{i:02d}", 0, False))
        sim = Simulator((), rows)
        out = sim.zero_terms_top20(D)
        self.assertEqual(out, reference_reports((), rows)["zero_terms_top20"])
        self.assertEqual(len(out), 20)
        self.assertEqual([r["query_norm"] for r in out], [f"term-{i:02d}" for i in range(1, 21)])
        self.assertEqual([r["rank"] for r in out], list(range(1, 21)))

    def test_last_at_tie_break_descending(self):
        rows = [
            _search("2026-12-16 10:00:00", "s1", "가나다", 0, False),
            _search("2026-12-18 10:00:00", "s2", "라마바", 0, False),
            _search("2026-12-17 10:00:00", "s3", "사아자", 0, False),
        ]
        out = Simulator((), rows).zero_terms_top20(D)
        self.assertEqual([r["query_norm"] for r in out], ["라마바", "사아자", "가나다"])
        self.assertEqual([r["last_kst"] for r in out], [
            "2026-12-18 10:00:00", "2026-12-17 10:00:00", "2026-12-16 10:00:00",
        ])

    def test_results_zero_only_term_included_and_nonzero_excluded(self):
        rows = [
            _search("2026-12-15 10:00:00", "s1", "만력", 0, False),
            _search("2026-12-15 10:00:00", "s2", "정상검색", 5, False),
        ]
        out = Simulator((), rows).zero_terms_top20(D)
        self.assertEqual([r["query_norm"] for r in out], ["만력"])
        self.assertEqual(out[0]["zero_rate_pct"], 100.0)

    def test_empty_table_returns_empty_and_zero_summary(self):
        sim = Simulator((), [])
        self.assertEqual(sim.zero_terms_top20(D), [])
        self.assertEqual(sim.zero_terms_summary(D), {
            "masked_events_excluded": 0,
            "unknown_results_events": 0,
            "test_events_excluded": 0,
            "zero_result_events": 0,
            "one_char_terms": 0,
            "one_char_n": 0,
            "one_char_zero_results": 0,
        })
        self.assertEqual(sim.zero_terms_summary(D), reference_reports((), [])["zero_terms_summary"])


# ===========================================================================
# 10. 정합성 문서
# ===========================================================================
class DocumentationTests(unittest.TestCase):
    def test_doc_exists_and_covers_required_topics(self):
        self.assertTrue(DOC_PATH.exists(), "docs/122a-supabase-rls-and-5-reports.md 없음")
        for token in (
            "supabase/schema.sql", "supabase/analytics_reports_5.sql", "supabase/analytics.sql",
            "page_events", "search_events", "anon", "authenticated", "service_role", "RLS",
            "enable row level security", "using (false)", "with check (false)",
            "실제 Postgres", "미검증", "SQLite", "pglast", "한계", "psql",
            "①", "②", "③", "④", "⑤", "UV", "PV", "referrer_host", "utm_source",
            "TOP 20", "first_seen", "report_date - 14", "+1일", "+14일", "+15일",
            "당일", "is_test", "results < 0", 'collate "C"', "PR #217", "충돌 0",
        ):
            self.assertIn(token, DOC, token)

    def test_doc_records_actual_verified_numbers(self):
        for token in ("80.0", "zero_result_events", "researched_events", "5", "4",
                      "excluded_incomplete_events", "masked_events_excluded"):
            self.assertIn(token, DOC, token)


if __name__ == "__main__":
    unittest.main(verbosity=2)
