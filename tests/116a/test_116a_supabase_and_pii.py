"""116-A 회귀 테스트 — Supabase search_events 제안 스키마 · 14일 KST 재검색률 경계 · 결과 0건 PII 차단.

    python3 -m pytest tests/116a/test_116a_supabase_and_pii.py -v
    python3 -m unittest discover -s tests/116a -v

검증 층:
  1) 정적 SQL 검사 — supabase/schema.sql · supabase/analytics.sql 의 필수 조건 토큰
  2) SQLite 시뮬레이터(+ Python 레퍼런스) — synthetic 검색 로그로 14일 KST 창·재검색 경계·TOP20
  3) scripts/search_pii_guard.py — PII 차단·공백 정규화·80자 절단 정책
  4) docs/116a-supabase-search-events-and-pii.md — 정합성 문서 필수 항목
실제 Postgres/Supabase 에는 연결하지 않는다(로컬 검증만).
"""
from __future__ import annotations

import datetime as dt
import pathlib
import re
import sqlite3
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import search_pii_guard as guard  # noqa: E402

SCHEMA_SQL = (ROOT / "supabase" / "schema.sql").read_text(encoding="utf-8")
ANALYTICS_SQL = (ROOT / "supabase" / "analytics.sql").read_text(encoding="utf-8")
GUARD_PY = (ROOT / "scripts" / "search_pii_guard.py").read_text(encoding="utf-8")
DOC_PATH = ROOT / "docs" / "116a-supabase-search-events-and-pii.md"
DOC = DOC_PATH.read_text(encoding="utf-8") if DOC_PATH.exists() else ""

KST = dt.timezone(dt.timedelta(hours=9))
UTC = dt.timezone.utc
D = "2026-12-25"


# ---------------------------------------------------------------------------
# 공통 도우미
# ---------------------------------------------------------------------------
def strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def kst_to_utc_str(kst_text: str) -> str:
    """'2026-12-15 10:00:00'(KST) → SQLite 저장용 UTC 문자열."""
    moment = dt.datetime.fromisoformat(kst_text).replace(tzinfo=KST).astimezone(UTC)
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def window_bounds_utc(report_date: str):
    """반열린 창 [D-13 00:00 KST, D+1 00:00 KST) → UTC 문자열 경계."""
    day = dt.date.fromisoformat(report_date)
    start = dt.datetime.combine(day - dt.timedelta(days=13), dt.time.min, tzinfo=KST)
    end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
    fmt = "%Y-%m-%d %H:%M:%S"
    return start.astimezone(UTC).strftime(fmt), end.astimezone(UTC).strftime(fmt)


# SQLite 판 — supabase/analytics.sql ①·②·③ 의 로직을 SQLite 날짜 함수로 옮긴 시뮬레이터.
#   PG:    (ts at time zone 'Asia/Seoul')::date / (date::timestamp at time zone 'Asia/Seoul')
#   SQLite: date(created_at, '+9 hours')        / datetime(kst_date, '+N day', '-9 hours')
RATE_SQLITE = """
with bounds as (select ? as win_start, ? as win_end),
win as (
  select e.id, e.created_at, e.query_norm, e.results
  from search_events e, bounds b
  where e.created_at >= b.win_start and e.created_at < b.win_end
    and e.is_test = 0
),
zero_events as (
  select z.id, z.query_norm, z.created_at,
         date(z.created_at, '+9 hours') as zero_date
  from win z
  where z.results = 0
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
  sum(case when is_researched then 1 else 0 end) as researched_events,
  round(sum(case when is_researched then 1 else 0 end) * 100.0
        / nullif(count(*), 0), 2) as researched_rate_pct,
  (select count(*) from win where results < 0) as unknown_results_events,
  (select count(*) from search_events e, bounds b
    where e.created_at >= b.win_start and e.created_at < b.win_end
      and e.is_test = 1) as test_events_excluded
from researched
"""

TOP20_SQLITE = """
with bounds as (select ? as win_start, ? as win_end),
win as (
  select e.id, e.created_at, e.query_norm, e.results
  from search_events e, bounds b
  where e.created_at >= b.win_start and e.created_at < b.win_end
    and e.is_test = 0
    and e.results >= 0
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
               select 1 from search_events r
               where r.query_norm = z.query_norm
                 and r.is_test = 0
                 and r.results >= 0
                 and r.id <> z.id
                 and r.created_at >= datetime(date(z.created_at, '+9 hours'), '+1 day', '-9 hours')
                 and r.created_at <  datetime(date(z.created_at, '+9 hours'), '+15 days', '-9 hours')
             )
         ) as zero_then_researched
  from terms t
)
select query_norm, n, zero_results, zero_rate_pct,
       strftime('%Y-%m-%d %H:%M:%S', last_at, '+9 hours') as last_kst,
       zero_then_researched
from terms_researched
where zero_results >= 1 and length(query_norm) >= 2
order by zero_results desc, n desc, last_at desc, query_norm asc
limit 20
"""

ONECHAR_SQLITE = """
with bounds as (select ? as win_start, ? as win_end),
win as (
  select e.query_norm, e.results
  from search_events e, bounds b
  where e.created_at >= b.win_start and e.created_at < b.win_end
    and e.is_test = 0
    and e.results >= 0
),
terms as (
  select query_norm, count(*) as n,
         sum(case when results = 0 then 1 else 0 end) as zero_results
  from win group by query_norm
)
select count(*) as one_char_terms,
       coalesce(sum(n), 0) as one_char_n,
       coalesce(sum(zero_results), 0) as one_char_zero_results
from terms
where zero_results >= 1 and length(query_norm) = 1
"""


class Simulator:
    """합성 검색 로그를 SQLite 에 넣고 supabase/analytics.sql 로직을 실행한다."""

    def __init__(self, rows):
        self.rows = list(rows)
        self.con = sqlite3.connect(":memory:")
        self.con.execute(
            """create table search_events (
                 id integer primary key autoincrement,
                 created_at text not null,
                 session_id text not null,
                 query_norm text not null,
                 results integer not null,
                 is_test integer not null default 0
               )"""
        )
        for kst_at, session_id, query_norm, results, is_test in self.rows:
            self.con.execute(
                "insert into search_events (created_at, session_id, query_norm, results, is_test)"
                " values (?, ?, ?, ?, ?)",
                (kst_to_utc_str(kst_at), session_id, query_norm, results, 1 if is_test else 0),
            )

    def rate(self, report_date: str = D) -> tuple:
        start, end = window_bounds_utc(report_date)
        row = self.con.execute(RATE_SQLITE, (start, end)).fetchone()
        return {
            "zero_result_events": row[0],
            "researched_events": row[1],
            "researched_rate_pct": row[2],
            "unknown_results_events": row[3],
            "test_events_excluded": row[4],
        }

    def top20(self, report_date: str = D) -> list[dict]:
        start, end = window_bounds_utc(report_date)
        rows = self.con.execute(TOP20_SQLITE, (start, end)).fetchall()
        return [
            {
                "query_norm": r[0], "n": r[1], "zero_results": r[2],
                "zero_rate_pct": r[3], "last_kst": r[4], "zero_then_researched": bool(r[5]),
            }
            for r in rows
        ]

    def one_char(self, report_date: str = D) -> dict:
        start, end = window_bounds_utc(report_date)
        row = self.con.execute(ONECHAR_SQLITE, (start, end)).fetchone()
        return {"one_char_terms": row[0], "one_char_n": row[1], "one_char_zero_results": row[2]}


# Python 순수 레퍼런스 — SQLite 와 독립된 구현으로 같은 답이 나오는지 교차 검증.
def reference_analysis(rows, report_date: str = D):
    day = dt.date.fromisoformat(report_date)
    win_start = dt.datetime.combine(day - dt.timedelta(days=13), dt.time.min, tzinfo=KST)
    win_end = dt.datetime.combine(day + dt.timedelta(days=1), dt.time.min, tzinfo=KST)

    def moment(kst_text: str) -> dt.datetime:
        return dt.datetime.fromisoformat(kst_text).replace(tzinfo=KST)

    # (행 번호, KST 시각, 검색어, results, is_test) — 행 번호로 자기 자신을 구분한다(SQL r.id <> z.id).
    parsed = [(idx, moment(r[0]), r[2], r[3], bool(r[4])) for idx, r in enumerate(rows)]
    win = [p for p in parsed if win_start <= p[1] < win_end and not p[4]]

    def is_researched(zero_idx: int, zero_at: dt.datetime, query: str) -> bool:
        d0 = zero_at.astimezone(KST).date()
        lo = dt.datetime.combine(d0 + dt.timedelta(days=1), dt.time.min, tzinfo=KST)
        hi = dt.datetime.combine(d0 + dt.timedelta(days=15), dt.time.min, tzinfo=KST)
        for idx, at, q, res, test in parsed:
            if q == query and not test and res >= 0 and idx != zero_idx and lo <= at < hi:
                return True
        return False

    zero_events = [p for p in win if p[3] == 0]
    researched = sum(1 for idx, at, q, _res, _t in zero_events if is_researched(idx, at, q))
    rate = round(researched * 100 / len(zero_events), 2) if zero_events else None

    valid = [p for p in win if p[3] >= 0]
    terms = {}
    for _idx, at, q, res, _t in valid:
        t = terms.setdefault(q, {"n": 0, "zero": 0, "last": at})
        t["n"] += 1
        if res == 0:
            t["zero"] += 1
        if at > t["last"]:
            t["last"] = at
    top = []
    for q, t in terms.items():
        if t["zero"] >= 1 and len(q) >= 2:
            top.append({
                "query_norm": q, "n": t["n"], "zero_results": t["zero"],
                "zero_rate_pct": round(t["zero"] * 100 / t["n"], 2),
                "last_kst": t["last"].astimezone(KST).strftime("%Y-%m-%d %H:%M:%S"),
                "zero_then_researched": any(
                    is_researched(idx, at, q) for idx, at, qq, _res, _t in zero_events if qq == q
                ),
            })
    top.sort(key=lambda x: (-x["zero_results"], -x["n"],
                            -dt.datetime.strptime(x["last_kst"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST).timestamp(),
                            x["query_norm"]))
    one_char = [q for q, t in terms.items() if t["zero"] >= 1 and len(q) == 1]
    one_char_agg = {
        "one_char_terms": len(one_char),
        "one_char_n": sum(terms[q]["n"] for q in one_char),
        "one_char_zero_results": sum(terms[q]["zero"] for q in one_char),
    }
    return {
        "rate": {
            "zero_result_events": len(zero_events),
            "researched_events": researched,
            "researched_rate_pct": rate,
            "unknown_results_events": sum(1 for p in win if p[3] < 0),
            "test_events_excluded": sum(
                1 for r in rows
                if bool(r[4]) and win_start <= moment(r[0]) < win_end
            ),
        },
        "top20": top,
        "one_char": one_char_agg,
    }


# 합성 시나리오 — 기준일 D = 2026-12-25, 창 [2026-12-12 00:00, 2026-12-26 00:00) KST
# 열: (KST 시각, session_id, query_norm, results, is_test)
SYNTHETIC_ROWS = [
    # ── 보석건틀릿: 창 시작 정각 포함 · 당일(0일) 제외 · +14일 23:59:59 포함
    ("2026-12-12 00:00:00", "s01", "보석건틀릿", 0, False),
    ("2026-12-12 00:00:01", "s02", "보석건틀릿", 5, False),   # 당일 → 재검색 아님
    ("2026-12-26 23:59:59", "s03", "보석건틀릿", 2, False),   # +14일 23:59:59 → 재검색 O
    # ── 활력240: +1일 00:00:00 포함
    ("2026-12-16 12:00:00", "s04", "활력240", 0, False),
    ("2026-12-17 00:00:00", "s05", "활력240", 4, False),      # +1일 00:00:00 → 재검색 O
    # ── 시계탑: 당일 23:59:59 는 제외
    ("2026-12-15 10:00:00", "s06", "시계탑", 0, False),
    ("2026-12-15 23:59:59", "s07", "시계탑", 3, False),       # 당일 → 재검색 아님
    # ── 상성표: +15일 00:00:00 은 제외
    ("2026-12-13 09:00:00", "s08", "상성표", 0, False),
    ("2026-12-28 00:00:00", "s09", "상성표", 6, False),       # +15일 00:00:00 → 제외
    # ── 테스트검색: is_test=true 는 창에서 통째로 제외
    ("2026-12-13 09:00:00", "s10", "테스트검색", 0, True),
    ("2026-12-14 12:00:00", "s11", "테스트검색", 5, True),
    # ── 명조: 재검색 이벤트가 is_test=true → 제외
    ("2026-12-18 14:00:00", "s12", "명조", 0, False),
    ("2026-12-19 15:00:00", "s13", "명조", 7, True),          # is_test → 재검색 아님
    # ── 증강3택: 재검색 후보가 results=-1(unknown) → 제외 · 0건 이전 결과 있음 이벤트도 무관
    ("2026-12-13 00:00:00", "s14", "증강3택", 2, False),      # 0건보다 이전 → 재검색 아님
    ("2026-12-20 09:00:00", "s15", "증강3택", 0, False),
    ("2026-12-22 10:00:00", "s16", "증강3택", -1, False),     # results=-1 → 제외 + unknown 카운트
    # ── 롤: 1자 검색어 (재검색률에는 포함, TOP20 개별 행에서는 분리)
    ("2026-12-20 09:00:00", "s17", "롤", 0, False),
    ("2026-12-21 10:00:00", "s18", "롤", 3, False),           # +1일 → 재검색 O
    # ── 실버 팰리스: 0건 이력 없음 → TOP20 아님
    ("2026-12-21 09:00:00", "s19", "실버 팰리스", 5, False),
    # ── 옛검색: 창 밖(시작 전) → 제외
    ("2026-12-11 23:59:59", "s20", "옛검색", 0, False),
    ("2026-12-12 00:30:00", "s21", "옛검색", 4, False),
    # ── 로딩검색: results=-1 만 있음 → unknown 별도 카운트, TOP20 제외
    ("2026-12-18 11:00:00", "s22", "로딩검색", -1, False),
    # ── 원신: 창 마지막 순간 0건 → 창 밖(+1일 00:00) 재검색 포함
    ("2026-12-25 23:59:59", "s23", "원신", 0, False),
    ("2026-12-26 00:00:00", "s24", "원신", 6, False),         # +1일 00:00:00 → 재검색 O
]


# ===========================================================================
# 1. 정적 SQL 검사
# ===========================================================================
class SchemaSqlStaticTests(unittest.TestCase):
    def test_schema_is_marked_as_proposal_and_unverified(self):
        self.assertIn("제안 초안", SCHEMA_SQL)
        self.assertIn("미적용", SCHEMA_SQL)
        self.assertIn("실제 Postgres 실행 미검증", SCHEMA_SQL)
        self.assertIn("public.search_events", SCHEMA_SQL)

    def test_minimal_columns_whitelist(self):
        block = SCHEMA_SQL[SCHEMA_SQL.find("create table if not exists public.search_events ("):]
        block = block[:block.find("\n);")]
        cols = []
        for line in block.splitlines()[1:]:
            stripped = line.strip()
            if not stripped or stripped.startswith("--"):
                continue
            if stripped.startswith("constraint"):
                break
            m = re.match(r"([a-z_][a-z0-9_]*)\s+", stripped)
            if m:
                cols.append(m.group(1))
        self.assertEqual(cols, ["id", "created_at", "session_id", "query_norm", "results", "lang", "is_test"])
        for banned in ("email", "phone", "ip_address", "user_agent", "address", "full_name"):
            self.assertNotIn(banned, cols)

    def test_required_column_types_and_defaults(self):
        self.assertRegex(SCHEMA_SQL, r"created_at\s+timestamptz\s+not null")
        self.assertRegex(SCHEMA_SQL, r"is_test\s+boolean\s+not null\s+default\s+false")
        self.assertRegex(SCHEMA_SQL, r"query_norm\s+text\s+not null")
        self.assertRegex(SCHEMA_SQL, r"results\s+integer\s+not null\s+default\s+-1")
        self.assertIn("check (results >= -1)", SCHEMA_SQL)

    def test_query_norm_80_char_limit(self):
        self.assertIn("char_length(query_norm) between 1 and 80", SCHEMA_SQL)
        self.assertIn("query_norm = btrim(query_norm)", SCHEMA_SQL)

    def test_pii_check_constraints_exist(self):
        for name in (
            "search_events_query_norm_no_email",
            "search_events_query_norm_no_url",
            "search_events_query_norm_no_phone",
            "search_events_query_norm_no_rrn_card",
        ):
            self.assertIn(name, SCHEMA_SQL)
        check_block = SCHEMA_SQL[SCHEMA_SQL.find("constraint search_events_query_norm_no_email"):]
        check_block = check_block[:check_block.find("\n);")]
        self.assertIn("@", check_block)                 # email
        self.assertIn("https?://|www", check_block)     # url
        self.assertIn("[0-9]{6}[- ]?[0-9]{7}", check_block)  # 주민번호
        self.assertIn("([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}", check_block)  # 카드 4자리 묶음
        self.assertIn("[0-9]([-[:space:]]?[0-9]){12,18}", check_block)       # 긴 숫자열
        self.assertIn("1[5-9][0-9]{2}", check_block)    # 국내 대표번호 1588-1234
        self.assertIn("0[0-9]{1,2}", check_block)       # 국내 0xx 번호

    def test_pii_trigger_order_pii_check_before_truncation(self):
        self.assertIn("create or replace function public.search_events_guard_pii()", SCHEMA_SQL)
        self.assertIn("create trigger search_events_guard_pii_trg", SCHEMA_SQL)
        self.assertIn("before insert or update of query_norm on public.search_events", SCHEMA_SQL)
        fn = SCHEMA_SQL[SCHEMA_SQL.find("create or replace function public.search_events_guard_pii()"):]
        fn = fn[:fn.find("$$;")]
        pii_at = fn.find("PII blocked")
        trunc_at = fn.find("left(new.query_norm, 80)")
        self.assertGreater(pii_at, 0)
        self.assertGreater(trunc_at, 0)
        self.assertLess(pii_at, trunc_at, "PII 검사가 80자 절단보다 먼저여야 한다")
        self.assertIn("raise exception", fn)

    def test_rls_default_deny_principles(self):
        self.assertIn("enable row level security", SCHEMA_SQL)
        self.assertIn("revoke all on table public.search_events from anon, authenticated", SCHEMA_SQL)
        self.assertIn("create policy search_events_deny_public", SCHEMA_SQL)
        self.assertIn("as restrictive", SCHEMA_SQL)
        self.assertIn("to anon, authenticated", SCHEMA_SQL)
        self.assertIn("using (false)", SCHEMA_SQL)
        self.assertIn("with check (false)", SCHEMA_SQL)
        self.assertIn("service_role", SCHEMA_SQL)

    def test_indexes_cover_window_query_and_zero_partial(self):
        for idx in (
            "search_events_created_idx",
            "search_events_query_created_idx",
            "search_events_session_created_idx",
            "search_events_zero_created_idx",
            "search_events_research_lookup_idx",
        ):
            self.assertIn(idx, SCHEMA_SQL)
        self.assertRegex(SCHEMA_SQL, r"where\s+results\s*=\s*0\s+and\s+is_test\s*=\s*false")

    def test_schema_has_no_data_writes(self):
        stripped = strip_sql_comments(SCHEMA_SQL).lower()
        self.assertNotRegex(stripped, r"\binsert\s+into\b")


class AnalyticsSqlStaticTests(unittest.TestCase):
    def test_analytics_is_marked_as_proposal_and_read_only(self):
        self.assertIn("제안 초안", ANALYTICS_SQL)
        self.assertIn("미적용", ANALYTICS_SQL)
        self.assertIn("실제 Postgres 실행 미검증", ANALYTICS_SQL)
        stripped = strip_sql_comments(ANALYTICS_SQL).lower()
        for verb in ("insert into", "update ", "delete from", "drop ", "truncate ", "alter "):
            self.assertNotIn(verb, stripped)

    def test_kst_timezone_and_half_open_window(self):
        self.assertGreaterEqual(ANALYTICS_SQL.count("'Asia/Seoul'"), 8)
        self.assertIn("(p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start", ANALYTICS_SQL)
        self.assertIn("(p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end", ANALYTICS_SQL)
        self.assertRegex(ANALYTICS_SQL, r"e\.created_at >= b\.win_start")
        self.assertRegex(ANALYTICS_SQL, r"e\.created_at <\s+b\.win_end")
        self.assertIn("[D-13 00:00:00 KST, D+1 00:00:00 KST)", ANALYTICS_SQL)
        self.assertIn("[D-14 15:00:00Z, D 15:00:00Z)", ANALYTICS_SQL)

    def test_research_day_offset_boundary_1_to_14(self):
        self.assertIn("(z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul'", ANALYTICS_SQL)
        self.assertIn("(z.zero_date + 15)::timestamp at time zone 'Asia/Seoul'", ANALYTICS_SQL)
        self.assertRegex(ANALYTICS_SQL, r"r\.created_at >= \(\(z\.zero_date \+ 1\)")
        self.assertRegex(ANALYTICS_SQL, r"r\.created_at <\s+\(\(z\.zero_date \+ 15\)")
        # +1~+14 경계 주석 고정
        self.assertIn("+1일 ~ +14일 포함", ANALYTICS_SQL)
        self.assertIn("당일(0일) 제외", ANALYTICS_SQL)
        self.assertIn("+15일 00:00:00 KST 제외", ANALYTICS_SQL)
        # TOP20 쿼리에도 같은 경계식이 있어야 한다
        self.assertIn("(z.created_at at time zone 'Asia/Seoul')::date + 1", ANALYTICS_SQL)
        self.assertIn("(z.created_at at time zone 'Asia/Seoul')::date + 15", ANALYTICS_SQL)

    def test_exclusions_is_test_results_negative_and_one_char(self):
        self.assertGreaterEqual(ANALYTICS_SQL.count("is_test = false"), 5)
        self.assertIn("is_test = true", ANALYTICS_SQL)        # 제외 건수 집계
        self.assertIn("where z.results = 0", ANALYTICS_SQL)   # 0건만 분모
        self.assertIn("results >= 0", ANALYTICS_SQL)          # unknown 제외
        self.assertIn("where results < 0", ANALYTICS_SQL)     # unknown 별도 건수
        self.assertIn("char_length(query_norm) >= 2", ANALYTICS_SQL)
        self.assertIn("char_length(query_norm) = 1", ANALYTICS_SQL)
        self.assertIn("limit 20", ANALYTICS_SQL)
        self.assertIn('collate "C"', ANALYTICS_SQL)
        self.assertIn("nullif(count(*), 0)", ANALYTICS_SQL)

    def test_guard_and_sql_share_80_and_pii_category_names(self):
        for token in ("80", "email", "url", "phone", "rrn", "card"):
            self.assertIn(token, GUARD_PY.lower() if token != "80" else GUARD_PY)
        self.assertIn("MAX_LEN = 80", GUARD_PY)


# ===========================================================================
# 2. 14일 KST 재검색률 · TOP20 경계 시뮬레이션
# ===========================================================================
class KstBoundarySimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = Simulator(SYNTHETIC_ROWS)
        cls.ref = reference_analysis(SYNTHETIC_ROWS, D)

    def test_window_bounds_kst_and_utc(self):
        start_kst, end_kst = window_bounds_utc(D)
        self.assertEqual(start_kst, "2026-12-11 15:00:00")
        self.assertEqual(end_kst, "2026-12-25 15:00:00")
        start = dt.datetime.fromisoformat(start_kst).replace(tzinfo=UTC)
        end = dt.datetime.fromisoformat(end_kst).replace(tzinfo=UTC)
        self.assertEqual((end - start).total_seconds(), 14 * 86400)

    def test_rate_matches_expected_and_python_reference(self):
        rate = self.sim.rate()
        self.assertEqual(rate["zero_result_events"], 8)
        self.assertEqual(rate["researched_events"], 4)
        self.assertEqual(rate["researched_rate_pct"], 50.0)
        self.assertEqual(rate["unknown_results_events"], 2)
        self.assertEqual(rate["test_events_excluded"], 3)
        self.assertEqual(rate, self.ref["rate"])

    def test_top20_order_values_and_reference(self):
        top = self.sim.top20()
        self.assertEqual([r["query_norm"] for r in top], [
            "증강3택", "활력240", "시계탑", "보석건틀릿", "원신", "명조", "상성표",
        ])
        by = {r["query_norm"]: r for r in top}
        self.assertNotIn("롤", by)            # 1자 분리
        self.assertNotIn("테스트검색", by)    # is_test 제외
        self.assertNotIn("로딩검색", by)      # results<0 제외
        self.assertNotIn("실버 팰리스", by)   # 0건 없음
        self.assertNotIn("옛검색", by)        # 창 밖
        self.assertEqual(by["증강3택"]["n"], 2)          # results=-1 행 제외된 n
        self.assertFalse(by["증강3택"]["zero_then_researched"])
        self.assertEqual(by["활력240"]["zero_then_researched"], True)
        self.assertEqual(by["시계탑"]["zero_then_researched"], False)
        self.assertEqual(by["보석건틀릿"]["zero_then_researched"], True)
        self.assertEqual(by["원신"]["zero_then_researched"], True)
        self.assertEqual(by["명조"]["zero_then_researched"], False)
        self.assertEqual(by["상성표"]["zero_then_researched"], False)
        self.assertEqual(by["원신"]["last_kst"], "2026-12-25 23:59:59")
        self.assertEqual(by["증강3택"]["last_kst"], "2026-12-20 09:00:00")
        self.assertEqual(by["활력240"]["zero_rate_pct"], 50.0)
        self.assertEqual(by["원신"]["zero_rate_pct"], 100.0)
        # Python 레퍼런스와 완전 일치
        self.assertEqual(top, self.ref["top20"])

    def test_one_char_terms_split_from_top20(self):
        one = self.sim.one_char()
        self.assertEqual(one, {"one_char_terms": 1, "one_char_n": 2, "one_char_zero_results": 1})
        self.assertEqual(one, self.ref["one_char"])
        # 1자 '롤' 은 재검색률 분모·분자에 포함(8건 중 4건) → 위 rate 로 확인됨

    def test_boundary_each_day_offset_isolation(self):
        """0건 검색 1건을 기준으로 각 오프셋 시각의 재검색 포함/제외를 하나씩 확인."""
        zero_at = "2026-12-15 12:00:00"  # d0 = 2026-12-15
        cases = [
            ("2026-12-15 23:59:59", False, False, "당일(0일) 23:59:59 → 제외"),
            ("2026-12-16 00:00:00", False, True, "+1일 00:00:00 KST → 포함"),
            ("2026-12-29 23:59:59", False, True, "+14일 23:59:59 KST → 포함"),
            ("2026-12-30 00:00:00", False, False, "+15일 00:00:00 KST → 제외"),
            ("2026-12-17 09:00:00", True, False, "재검색 이벤트 is_test=true → 제외"),
            ("2026-12-17 09:00:00", False, False, "재검색 events results=-1 → 제외(별도 케이스)"),
        ]
        for res_at, is_test, expected, label in cases:
            results = 5
            if "results=-1" in label:
                results = -1
            rows = [
                (zero_at, "z1", "테스트검색어", 0, False),
                (res_at, "r1", "테스트검색어", results, is_test),
            ]
            sim = Simulator(rows)
            ref = reference_analysis(rows, D)
            got = bool(sim.rate()["researched_events"])
            self.assertEqual(got, expected, label)
            self.assertEqual(ref["rate"]["researched_events"], int(expected), label)

    def test_boundary_zero_at_start_of_day(self):
        """0건 이벤트가 자정 정각이면 +1일 00:00 과 당일 23:59:59 경계."""
        zero_at = "2026-12-15 00:00:00"
        same_day = [("2026-12-15 00:00:00", "z1", "별칭", 0, False),
                    ("2026-12-15 23:59:59", "r1", "별칭", 2, False)]
        self.assertEqual(Simulator(same_day).rate()["researched_events"], 0)
        next_day = [("2026-12-15 00:00:00", "z1", "별칭", 0, False),
                    ("2026-12-16 00:00:00", "r1", "별칭", 2, False)]
        self.assertEqual(Simulator(next_day).rate()["researched_events"], 1)

    def test_window_is_half_open_at_start_and_end(self):
        """창 시작 정각 포함 · 끝 정각(D+1 00:00 KST) 미포함."""
        rows = [
            ("2026-12-12 00:00:00", "z1", "시작정각", 0, False),   # 창 시작 정각 → 포함
            ("2026-12-26 00:00:00", "z2", "끝정각", 0, False),     # D+1 00:00:00 KST → 창 밖
            ("2026-12-25 23:59:59", "z3", "마지막초", 0, False),   # 창 마지막 초 → 포함
        ]
        sim = Simulator(rows)
        top = {r["query_norm"]: r for r in sim.top20()}
        self.assertEqual(set(top), {"시작정각", "마지막초"})
        self.assertNotIn("끝정각", top)
        self.assertEqual(sim.rate()["zero_result_events"], 2)

    def test_is_test_zero_event_never_enters_denominator(self):
        rows = [
            ("2026-12-15 12:00:00", "z1", "qa검색", 0, True),
            ("2026-12-20 12:00:00", "z2", "실검색", 0, False),
        ]
        sim = Simulator(rows)
        self.assertEqual(sim.rate()["zero_result_events"], 1)
        self.assertEqual(sim.rate()["test_events_excluded"], 1)
        self.assertEqual([r["query_norm"] for r in sim.top20()], ["실검색"])

    def test_results_negative_excluded_from_rates_and_top20(self):
        rows = [
            ("2026-12-15 12:00:00", "z1", "로딩", -1, False),
            ("2026-12-15 13:00:00", "z2", "로딩", 0, False),
            ("2026-12-16 13:00:00", "z3", "로딩", -1, False),
        ]
        sim = Simulator(rows)
        rate = sim.rate()
        self.assertEqual(rate["zero_result_events"], 1)
        self.assertEqual(rate["researched_events"], 0)       # results=-1 은 재검색 아님
        self.assertEqual(rate["unknown_results_events"], 2)
        top = sim.top20()
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["n"], 1)                      # results=-1 제외된 n

    def test_empty_window_returns_null_rate(self):
        sim = Simulator([])
        rate = sim.rate()
        self.assertEqual(rate["zero_result_events"], 0)
        self.assertIsNone(rate["researched_rate_pct"])        # 분모 0 → N/A(null)

    def test_other_report_date_shifts_window(self):
        """다른 기준일 D=2026-01-01 → 창 [2025-12-19 00:00, 2026-01-02 00:00) KST."""
        start, end = window_bounds_utc("2026-01-01")
        self.assertEqual(start, "2025-12-18 15:00:00")
        self.assertEqual(end, "2026-01-01 15:00:00")
        rows = [
            ("2025-12-19 00:00:00", "z1", "새해", 0, False),   # 창 시작 포함
            ("2025-12-18 23:59:59", "z2", "옛해", 0, False),   # 창 밖
        ]
        sim = Simulator(rows)
        top = [r["query_norm"] for r in sim.top20("2026-01-01")]
        self.assertEqual(top, ["새해"])

    def test_identical_zero_words_different_query_norm_do_not_mix(self):
        """query_norm 이 다르면(공백·자모) 서로의 재검색이 아니다."""
        rows = [
            ("2026-12-15 12:00:00", "z1", "실버팰리스", 0, False),
            ("2026-12-16 12:00:00", "r1", "실버 팰리스", 4, False),
        ]
        self.assertEqual(Simulator(rows).rate()["researched_events"], 0)


# ===========================================================================
# 3. PII 차단·정규화 가드
# ===========================================================================
class PiiGuardTests(unittest.TestCase):
    def test_email_blocked(self):
        for text in ("hong@naver.com", "  test.user+tag@example.co.kr ", "A@B.CO"):
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertIn("email", guard.pii_kinds(text))

    def test_phone_domestic_and_international_blocked(self):
        samples = [
            "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678",
            "02-123-4567", "031-123-4567", "1588-1234",
            "+82 10-1234-5678", "+82-10-1234-5678", "+1 (415) 555-2671", "+1 415 555 2671",
        ]
        for text in samples:
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertTrue(guard.contains_pii(text), text)

    def test_url_blocked(self):
        for text in ("https://example.com", "http://naver.com/x?y=1", "www.example.com", "WWW.NAVER.COM", "HTTPS://A.B"):
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertIn("url", guard.pii_kinds(text))

    def test_rrn_and_card_blocked(self):
        rrn = ["900101-1234567", "9001011234567"]
        for text in rrn:
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertIn("rrn", guard.pii_kinds(text))
        cards = ["4111-1111-1111-1111", "4111 1111 1111 1111", "4111111111111111", "5500-0000-0000-0004"]
        for text in cards:
            self.assertIsNone(guard.sanitize_query(text), text)
            self.assertIn("card", guard.pii_kinds(text))

    def test_fullwidth_digits_detected_via_nfkc(self):
        self.assertIsNone(guard.sanitize_query("０１０-１２３４-５６７８"))
        self.assertTrue(guard.contains_pii("０１０-１２３４-５６７８"))

    def test_normal_game_names_aliases_and_initials_pass(self):
        for text in (
            "실버 팰리스", "실버팰리스", "ㅅㅂㅍㄹㅅ", "ㅍㅋㅁ", "10M1NTRNR",
            "LoL 26.24", "TFT 19.2", "증강3택", "원신 7.3", "활력240", "메이플",
            "보석건틀릿", "2026-12-25", "디아4 시즌10", "명조", "스타레일 4.8",
        ):
            self.assertEqual(guard.sanitize_query(text), text, text)
            self.assertFalse(guard.contains_pii(text), text)

    def test_whitespace_collapsed_and_trimmed(self):
        self.assertEqual(guard.sanitize_query("  실버   팰리스 \t "), "실버 팰리스")
        self.assertEqual(guard.sanitize_query("a\n\n b"), "a b")
        self.assertEqual(guard.sanitize_query("ㅅㅂ  ㅍㄹㅅ"), "ㅅㅂ ㅍㄹㅅ")
        self.assertEqual(guard.normalize_term("  x   y  "), "x y")

    def test_empty_inputs_return_none(self):
        for value in ("", "   ", "\t\n", None):
            self.assertIsNone(guard.sanitize_query(value), repr(value))

    def test_80_char_boundary_truncates_not_none(self):
        exact = "가" * 80
        self.assertEqual(guard.sanitize_query(exact), exact)
        over = "가" * 81
        out = guard.sanitize_query(over)
        self.assertIsNotNone(out)
        self.assertEqual(len(out), 80)
        self.assertEqual(out, "가" * 80)
        long_text = "abc " * 40          # 160자 → 공백 축약 후 159자
        out2 = guard.sanitize_query(long_text)
        self.assertLessEqual(len(out2), 80)
        self.assertEqual(out2, guard.normalize_term(long_text)[:80].rstrip())
        self.assertFalse(out2.endswith(" "))
        # 절단 경계에 공백이 걸리면 trim
        spaced = "a" * 79 + " " + "b"    # 81자
        self.assertEqual(guard.sanitize_query(spaced), "a" * 79)

    def test_pii_checked_before_truncation(self):
        # 80자 밖으로 잘릴 이메일/전화 조각이 남지 않아야 한다(None).
        self.assertIsNone(guard.sanitize_query("a" * 75 + "@example.com"))
        self.assertIsNone(guard.sanitize_query("가" * 70 + "010-1234-5678"))
        self.assertIsNone(guard.sanitize_query("가" * 79 + " hong@naver.com"))
        # 80자 안에 온전히 들어온 PII 도 당연히 차단
        self.assertIsNone(guard.sanitize_query("가" * 10 + " www.naver.com"))

    def test_sanitize_is_idempotent(self):
        for text in ("  실버   팰리스 ", "가" * 100, "LoL 26.24", "  a   b  "):
            once = guard.sanitize_query(text)
            self.assertEqual(guard.sanitize_query(once), once)

    def test_guard_docstring_states_truncate_policy(self):
        self.assertIn("절단(truncate)", GUARD_PY)
        self.assertIn("MAX_LEN = 80", GUARD_PY)
        self.assertIn("절단은 PII 검사 **뒤**", GUARD_PY)


# ===========================================================================
# 4. 정합성 문서
# ===========================================================================
class DocumentationTests(unittest.TestCase):
    def test_doc_exists_and_covers_required_topics(self):
        self.assertTrue(DOC_PATH.exists(), "docs/116a-supabase-search-events-and-pii.md 없음")
        for token in (
            "supabase/schema.sql", "supabase/analytics.sql", "scripts/search_pii_guard.py",
            "Asia/Seoul", "[D-13 00:00:00 KST, D+1 00:00:00 KST)", "[D-14 15:00:00Z, D 15:00:00Z)",
            "+1일", "+14일", "+15일", "당일", "is_test", "results < 0", "80자", "RLS",
            "실제 Postgres 실행 미검증", "연결", "제안",
        ):
            self.assertIn(token, DOC, token)

    def test_doc_records_actual_verification_results(self):
        self.assertIn("50.00", DOC)
        self.assertIn("zero_result_events", DOC)
        self.assertIn("8", DOC)
        self.assertIn("researched_events", DOC)


if __name__ == "__main__":
    unittest.main(verbosity=2)
