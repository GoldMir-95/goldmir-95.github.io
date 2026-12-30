#!/usr/bin/env python3
"""151-A 회귀 테스트 — 운영 분석 SQL · SEO 색인 점검기 · Auth JWT · 크로스 플랫폼 명함 API · Flag CLI.

    python3 -m pytest tests/151a/test_151a_ops_auth_profile.py -v

검증 층
  1) 소유권·구조 — 필수 산출물 존재 · 평문 비밀값 0건 · 무수정 경계(뮤즈 파일·build.py 등) 침범 0
  2) 운영 분석 SQL(`nextjs-app/supabase/analytics_daily_ops.sql`) — pglast 구문 파싱 · 읽기 전용(SELECT 6) ·
     일별 UV/PV · 유입경로 6채널 · 인기 공략 TOP 20 · 실측 0건 검색어 TOP 20 · 14일 KST 재검색률 코호트 규칙
  3) 명함 테이블 SQL(`005_gamer_identity_cards.sql`) — pglast 파싱 · PII 컬럼 0 · 기본 거부 RLS ·
     service_role 전용 · provider/visibility/삭제 요청 비공개 강제 · 자가 인증 차단 트리거
  4) SEO 색인 점검기(`scripts/check_seo_indexing.py`) — 합성 dist 로 정상 0오류 · 중복 title/description ·
     canonical 불일치/누락/공유 · sitemap↔dist 누락 0 · robots 차단 · GSC/네이버 내보내기 누락 검출 · CLI 종료 코드
  5) Flag 토글 CLI(`scripts/toggle_ugc_flag.py`) — PASS 만 활성 · FAIL/PENDING/미보고 게임 차단(종료 3) ·
     임계치 경계(199/200 · 14.9/15.0) · 보수적 재계산 · dry-run 기본 · --apply 시에만 env/json 기록
  6) Auth JWT·명함 API 계약(`supabase-auth.ts` · `profile/cross-platform/route.ts`) — provider 3종 ·
     fail-closed 401 · 미인증 쓰기 401 · 타인 핸들 403 · PII 필드 거부 · UID 형식 · Node 22 런타임 하네스(가능 시)
  7) 문서 · 113-A *.sql 스냅샷 갱신
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

try:  # 선택 검증 — 미설치 환경에서는 skip
    import pglast  # type: ignore
except Exception:  # pragma: no cover
    pglast = None

SCRIPT_DIR = ROOT / "scripts"
APP = ROOT / "nextjs-app"
SQL_OPS = APP / "supabase" / "analytics_daily_ops.sql"
SQL_MIG = APP / "supabase" / "migrations" / "005_gamer_identity_cards.sql"
SEO_SCRIPT = SCRIPT_DIR / "check_seo_indexing.py"
TOGGLE_SCRIPT = SCRIPT_DIR / "toggle_ugc_flag.py"
AUTH_TS = APP / "src" / "lib" / "supabase-auth.ts"
ROUTE_TS = APP / "src" / "app" / "api" / "profile" / "cross-platform" / "route.ts"
DOC = ROOT / "docs" / "151a-auth-profile-and-daily-ops.md"
MIGRATION_MAP_TEST = ROOT / "tests" / "113a" / "test_113a_migration_map.py"

REQUIRED_FILES = [SQL_OPS, SQL_MIG, SEO_SCRIPT, TOGGLE_SCRIPT, AUTH_TS, ROUTE_TS, DOC]

# 평문 비밀값·개인키 패턴(문서·코드에 실제 값이 들어가면 실패)
SECRET_PATTERNS = [
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"(?i)service_role\s*[:=]\s*['\"]eyJ"),
    re.compile(r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*['\"](?=[A-Za-z0-9+/_\-]{24,}['\"])(?![A-Z_]+['\"])[A-Za-z0-9+/_\-]{24,}['\"]"),
]

ORIGIN = "https://example.test"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def load_module(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def strip_sql_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def code_without_comments(text: str) -> str:
    """TS/JS 블록·줄 주석을 걷어낸 코드만(테스트용 단순 제거)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


# ============================================================================ 1. 구조 · 비밀값
class TestStructure(unittest.TestCase):
    def test_required_files_exist(self):
        for path in REQUIRED_FILES:
            self.assertTrue(path.is_file(), f"missing: {path.relative_to(ROOT)}")

    def test_no_plaintext_secrets(self):
        for path in REQUIRED_FILES:
            text = read(path)
            for pat in SECRET_PATTERNS:
                self.assertIsNone(pat.search(text), f"secret pattern {pat.pattern!r} in {path.name}")

    def test_no_dist_or_node_modules_under_nextjs(self):
        gitignore = APP / ".gitignore"
        if gitignore.is_file():
            gi = read(gitignore)
            for token in ("node_modules", ".next", ".env"):
                self.assertIn(token, gi)

    def test_sql_snapshot_test_updated(self):
        text = read(MIGRATION_MAP_TEST)
        self.assertIn("analytics_daily_ops.sql", text)
        self.assertIn("005_gamer_identity_cards.sql", text)


# ============================================================================ 2. 운영 분석 SQL
class TestAnalyticsDailyOpsSQL(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = read(SQL_OPS)
        cls.body = strip_sql_comments(cls.sql)

    def test_file_header_contract(self):
        for token in ("150-A", "151-A", "public.page_views", "public.search_events",
                      "$1::date", "Asia/Seoul", "is_test", "읽기 전용"):
            self.assertIn(token, self.sql)

    @unittest.skipUnless(pglast is not None, "pglast 미설치 — PostgreSQL 파서 구문 검사 skip")
    def test_pglast_parses_six_select_statements(self):
        stmts = pglast.parse_sql(self.sql)
        self.assertEqual(len(stmts), 6)
        self.assertEqual([type(s.stmt).__name__ for s in stmts], ["SelectStmt"] * 6)

    def test_read_only_no_dml_ddl(self):
        forbidden = re.findall(r"\b(insert|update|delete|merge|truncate|create|drop|alter|grant|revoke)\b",
                               self.body, flags=re.I)
        self.assertEqual(forbidden, [], f"read-only 위반: {forbidden[:5]}")

    def test_window_and_parameter_rules(self):
        self.assertIn("(p.report_date - 13)::timestamp at time zone 'Asia/Seoul'", self.sql)
        self.assertIn("(p.report_date + 1)::timestamp  at time zone 'Asia/Seoul'", self.sql)
        self.assertIn("(p.report_date - 13)::date", self.sql)
        self.assertEqual(self.sql.count("select $1::date as report_date"), 6)

    def test_report1_daily_uv_pv(self):
        first = self.body.split(";")[0]
        self.assertIn("public.page_views", first)
        self.assertIn("generate_series(0, 13)", first)
        self.assertIn("count(distinct e.browser_id)                   as uv", first)
        self.assertIn("coalesce(x.pv, 0) as pv", first)
        self.assertIn("coalesce(x.uv, 0) as uv", first)
        self.assertIn("order by d.kst_date asc", first)
        self.assertIn("and e.is_test = false", first)

    def test_report2_traffic_channels(self):
        second = self.body.split(";")[1]
        self.assertIn("public.page_views", second)
        for channel in ("'google'", "'naver'", "'dcinside'", "'arca_live'", "'direct'", "'utm'", "'internal'", "'other'"):
            self.assertIn(channel, second, f"channel {channel} 누락")
        self.assertIn("ev.utm_source is not null or ev.utm_medium is not null then 'utm'", second)
        self.assertIn("ev.ref_host like '%google.%'", second)
        self.assertIn("ev.ref_host like '%naver.%'", second)
        self.assertIn("ev.ref_host like '%dcinside.%'", second)
        self.assertIn("ev.ref_host like '%arca.live'", second)
        self.assertIn("share_pct", second)
        self.assertIn("left join agg a on a.channel = c.channel", second)
        self.assertIn("order by c.sort_order asc", second)

    def test_report3_guides_top20(self):
        third = self.body.split(";")[2]
        self.assertIn("public.page_views", third)
        self.assertIn("^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$", third)
        self.assertIn("where rank <= 20", third)
        self.assertIn("guide_slug collate \"C\" asc", third)
        self.assertIn("count(distinct browser_id) as unique_browsers", third)
        self.assertIn("last_view_kst", third)

    def test_report4_zero_result_search_queries_top20(self):
        fourth = self.body.split(";")[3]
        self.assertIn("public.search_events", fourth)
        self.assertIn("results = 0", fourth)
        self.assertIn("and results >= 0", fourth)
        self.assertIn("where is_test = false", fourth)
        self.assertIn("where zero_results >= 1", fourth)
        self.assertIn("and char_length(query_norm) >= 2", fourth)
        self.assertIn("limit 20", fourth)
        self.assertIn("zero_then_researched", fourth)
        self.assertIn("query_norm collate \"C\" asc", fourth)
        # 방어적 PII 마스킹
        self.assertIn("query_norm ~* '[^[:space:]@]+@[^[:space:]@]+", fourth)
        self.assertIn("then null", fourth)

    def test_report4b_summary(self):
        fifth = self.body.split(";")[4]
        for token in ("masked_events_excluded", "unknown_results_events", "test_events_excluded",
                      "zero_result_events", "one_char_terms", "one_char_n", "one_char_zero_results"):
            self.assertIn(token, fifth)

    def test_report5_research_cohort_and_kpi(self):
        sixth = self.body.split(";")[5]
        self.assertIn("public.search_events", sixth)
        self.assertIn("where bf.first_seen <= p.report_date - 14", sixth)
        self.assertIn("(z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul'", sixth)
        self.assertIn("(z.zero_date + 15)::timestamp at time zone 'Asia/Seoul'", sixth)
        self.assertIn("r.results >= 0", sixth)
        self.assertIn("r.id <> z.id", sixth)
        for token in ("zero_result_events", "researched_events", "researched_rate_pct",
                      "first_search_browsers", "new_first_seen_browsers",
                      "excluded_incomplete_events", "incomplete_browsers",
                      "unknown_results_events", "test_events_excluded"):
            self.assertIn(token, sixth)
        self.assertIn("nullif(count(*), 0)", sixth)

    def test_no_pii_columns_anywhere(self):
        for col in ("email", "phone", "real_name", "full_name", "address", "rrn", "resident_number", "password", "user_agent"):
            self.assertNotRegex(self.body, rf"(?i)\b{col}\b", f"PII 컬럼 {col} 등장")

    def test_semantic_python_reference_rules(self):
        """SQL 경계 규칙을 Python 레퍼런스로 교차 확인(창 14일 · 재검색 +1~+14일 · 완료 코호트)."""
        from datetime import date, datetime, timedelta, timezone

        kst = timezone(timedelta(hours=9))
        d = date(2026, 12, 26)
        start = datetime(d.year, d.month, d.day, tzinfo=kst) - timedelta(days=13)
        end = datetime(d.year, d.month, d.day, tzinfo=kst) + timedelta(days=1)
        self.assertEqual(start.isoformat(), "2026-12-13T00:00:00+09:00")
        self.assertEqual(end.isoformat(), "2026-12-27T00:00:00+09:00")
        self.assertEqual((end - start).days, 14)
        # 관찰 완료 경계: first_seen <= D-14
        self.assertEqual(d - timedelta(days=14), date(2026, 12, 12))
        # 재검색 경계: zero_date +1일 00:00 <= t < zero_date +15일 00:00
        zd = date(2026, 12, 20)
        lo = datetime(zd.year, zd.month, zd.day, tzinfo=kst) + timedelta(days=1)
        hi = datetime(zd.year, zd.month, zd.day, tzinfo=kst) + timedelta(days=15)
        self.assertEqual((lo.date(), hi.date()), (date(2026, 12, 21), date(2027, 1, 4)))


# ============================================================================ 3. 005 명함 테이블 SQL
class TestGamerIdentityCardsMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = read(SQL_MIG)
        cls.body = strip_sql_comments(cls.sql).lower()

    @unittest.skipUnless(pglast is not None, "pglast 미설치 skip")
    def test_pglast_parses(self):
        stmts = pglast.parse_sql(self.sql)
        kinds = [type(s.stmt).__name__ for s in stmts]
        self.assertIn("CreateStmt", kinds)
        self.assertIn("CreatePolicyStmt", kinds)
        self.assertIn("CreateTrigStmt", kinds)
        self.assertIn("CreateFunctionStmt", kinds)

    def test_table_and_columns(self):
        self.assertIn("create table if not exists public.gamer_identity_cards", self.body)
        for col in ("handle", "auth_user_id", "provider", "display_name", "preferred_langs", "timezone",
                    "pinned_game", "favorite_games", "daily_routine", "owned_characters",
                    "linked_accounts", "visibility", "consent_version", "deletion_requested_at",
                    "created_at", "updated_at"):
            self.assertRegex(self.body, rf"\b{col}\b", f"컬럼 {col} 누락")

    def test_no_pii_columns(self):
        # 컬럼 정의 줄에서 금지 PII 컬럼이 없어야 한다
        table = self.body.split("create table if not exists public.gamer_identity_cards", 1)[1].split(");", 1)[0]
        columns = re.findall(r"^\s{2}([a-z_]+)\s+(?:text|uuid|jsonb|timestamptz)", table, flags=re.M)
        self.assertGreaterEqual(len(columns), 14, columns)
        for forbidden in ("email", "phone", "tel", "real_name", "full_name", "address", "rrn",
                          "resident_number", "birthdate", "birthday", "ip", "password", "token",
                          "access_token", "refresh_token", "oauth_token", "cookie"):
            self.assertNotIn(forbidden, columns)

    def test_constraints(self):
        for token in ("provider in ('discord', 'google', 'kakao')",
                      "display_name ~*", "visibility in ('private', 'friends', 'public')",
                      "deletion_requested_at is null or visibility = 'private'",
                      "jsonb_typeof(linked_accounts) = 'array'",
                      "jsonb_array_length(linked_accounts) <= 10",
                      "consent_version ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'",
                      "no_pii_keys"):
            self.assertIn(token.lower(), self.body)

    def test_rls_default_deny_service_role_only(self):
        for token in ("alter table public.gamer_identity_cards enable row level security",
                      "revoke all on table public.gamer_identity_cards from public, anon, authenticated",
                      "grant select, insert, update, delete on table public.gamer_identity_cards to service_role",
                      "create policy gamer_identity_cards_deny_public",
                      "as restrictive", "using (false)", "with check (false)"):
            self.assertIn(token, self.body)

    def test_trigger_prevents_self_verification(self):
        self.assertIn("verificationstatus', 'unverified'", self.body)
        self.assertIn("gamer_identity_cards_guard_trg", self.body)
        self.assertIn("raise exception 'gamer_identity_cards: pii/xss blocked in display_name'", self.body)

    def test_no_subquery_in_check_constraint(self):
        # CHECK 제약 안에 서브쿼리(not exists / select)를 쓰면 Postgres 가 거부한다
        table = self.body.split("create table if not exists public.gamer_identity_cards", 1)[1].split(");", 1)[0]
        self.assertNotIn("not exists", table)
        self.assertNotIn("select 1", table)


# ============================================================================ 4. SEO 색인 점검기
GOOD_TITLE_KO = "NEXA 한국 홈 — 게임 공략과 도구"
GOOD_TITLE_EN = "NEXA English home — game guides and tools"
GOOD_DESC_KO = "티어, 공략, 쿠폰, 패치 일정까지 한 곳에서 확인하는 NEXA 게임 정보 허브의 한국어 홈입니다."
GOOD_DESC_EN = "Check tiers, guides, coupons and patch schedules in one place at the NEXA game information hub."


def _page(title, desc, canonical, *, noindex=False, og_url=None) -> str:
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    og = f'<meta property="og:url" content="{og_url}">' if og_url else ""
    return (
        "<!doctype html><html><head>"
        f"<title>{title}</title>"
        f'<meta name="description" content="{desc}">'
        f'{robots}<link rel="canonical" href="{canonical}">{og}'
        "</head><body>ok</body></html>"
    )


def _write_dist(root: pathlib.Path, pages: dict, sitemap_urls, *, robots: str | None = None,
                extra_sitemap: str = "") -> pathlib.Path:
    dist = root / "dist"
    dist.mkdir(parents=True, exist_ok=True)
    for rel, content in pages.items():
        target = dist / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    if sitemap_urls is not None:
        items = "".join(
            f"  <url><loc>{u}</loc><lastmod>2026-12-26</lastmod></url>\n" for u in sitemap_urls
        )
        (dist / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + items + extra_sitemap + "</urlset>\n",
            encoding="utf-8",
        )
    if robots is None:
        robots = (
            "User-agent: *\nAllow: /\nDisallow: /api/\n\n"
            f"Sitemap: {ORIGIN}/sitemap.xml\n"
        )
    (dist / "robots.txt").write_text(robots, encoding="utf-8")
    (root / "config.json").write_text(json.dumps({"site_origin": ORIGIN}), encoding="utf-8")
    return dist


def _valid_pages():
    return {
        "ko/index.html": _page(GOOD_TITLE_KO, GOOD_DESC_KO, f"{ORIGIN}/ko/"),
        "en/index.html": _page(GOOD_TITLE_EN, GOOD_DESC_EN, f"{ORIGIN}/en/"),
        "index.html": _page("NEXA", "short", f"{ORIGIN}/", noindex=True),
        "googleabc123.html": "google-site-verification: googleabc123.html",
    }


class TestSeoIndexingCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module(SEO_SCRIPT, "check_seo_indexing_151a")

    def _run(self, root, **kwargs):
        return self.mod.run_check(root, root / "dist", site_origin=ORIGIN, **kwargs)

    def _codes(self, report):
        return [f["code"] for f in report["findings"] if f["severity"] == "error"]

    def test_clean_dist_zero_errors(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            self.assertEqual(report["summary"]["errors"], 0, report["findings"])
            self.assertEqual(report["summary"]["sitemap_urls"], 2)
            self.assertEqual(report["summary"]["indexable_html"], 2)
            self.assertEqual(report["summary"]["index_missing_static"], 0)
            self.assertEqual(report["summary"]["index_missing_total"], 0)
            self.assertEqual(report["external_console"]["google_search_console"]["status"], "not_checked_login_required")
            self.assertEqual(report["external_console"]["naver_search_advisor"]["status"], "not_checked_login_required")

    def test_duplicate_title_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            pages = _valid_pages()
            pages["en/index.html"] = _page(GOOD_TITLE_KO, GOOD_DESC_EN, f"{ORIGIN}/en/")
            _write_dist(root, pages, [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            self.assertIn("title_duplicate", self._codes(report))
            self.assertGreaterEqual(report["summary"]["title_duplicate"], 1)

    def test_duplicate_description_detected(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            pages = _valid_pages()
            pages["en/index.html"] = _page(GOOD_TITLE_EN, GOOD_DESC_KO, f"{ORIGIN}/en/")
            _write_dist(root, pages, [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            self.assertIn("description_duplicate", self._codes(report))
            self.assertGreaterEqual(report["summary"]["description_duplicate"], 1)

    def test_missing_meta_and_canonical(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            pages = _valid_pages()
            pages["ko/index.html"] = "<!doctype html><html><head><title></title></head><body>x</body></html>"
            _write_dist(root, pages, [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            codes = self._codes(report)
            for code in ("canonical_missing", "title_missing", "description_missing"):
                self.assertIn(code, codes)

    def test_canonicalized_page_pointing_to_existing_target(self):
        """220-A 이후 canonical 계약: 다른 실재 페이지를 가리키는 canonical 은 '통합(색인 제외)'으로 처리된다.

        234-A 정합: 220-A 가 루트·짧은 주소 통합을 위해 canonical_mismatch 대신 canonicalized_pages 로 세고
        색인 집계에서 뺀다(그래서 canonical_mismatch·canonical_shared 오류는 더 이상 나지 않는다).
        대신 sitemap 에 남아 있는 동통합 페이지는 sitemap_url_not_indexable 로 잡힌다.
        """
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            pages = _valid_pages()
            pages["en/index.html"] = _page(GOOD_TITLE_EN, GOOD_DESC_EN, f"{ORIGIN}/ko/")
            _write_dist(root, pages, [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            codes = self._codes(report)
            self.assertNotIn("canonical_mismatch", codes)
            self.assertNotIn("canonical_shared", codes)
            self.assertEqual(report["summary"]["canonical_mismatch"], 0)
            self.assertEqual(report["summary"]["indexable_html"], 1)  # en 은 /ko/ 로 통합 — ko 만 색인 대상
            self.assertEqual(report["cross"]["sitemap_not_indexable"], 1)
            self.assertEqual(report["cross"]["sitemap_not_indexable_urls"], [f"{ORIGIN}/en/"])
            self.assertIn("sitemap_url_not_indexable", codes)

    def test_sitemap_missing_file_and_indexable_missing_from_sitemap(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/"])  # en 누락
            report = self._run(root)
            codes = self._codes(report)
            self.assertIn("indexable_missing_from_sitemap", codes)
            self.assertEqual(report["summary"]["index_missing_static"], 1)
            self.assertEqual(report["cross"]["missing_in_sitemap_urls"], [f"{ORIGIN}/en/"])

            # sitemap 에 없는 파일 URL
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/", f"{ORIGIN}/ghost/"])
            report2 = self._run(root)
            self.assertIn("sitemap_loc_missing_file", self._codes(report2))

    def test_sitemap_url_not_indexable(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            urls = [f"{ORIGIN}/ko/", f"{ORIGIN}/en/", f"{ORIGIN}/"]
            _write_dist(root, _valid_pages(), urls)
            report = self._run(root)
            self.assertIn("sitemap_url_not_indexable", self._codes(report))
            self.assertEqual(report["cross"]["sitemap_not_indexable"], 1)

    def test_sitemap_duplicate_loc(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            report = self._run(root)
            self.assertIn("sitemap_duplicate_loc", self._codes(report))
            self.assertEqual(report["summary"]["sitemap_duplicate_locs"], 1)

    def test_robots_checks(self):
        bad_robots = {
            "no_api": f"User-agent: *\nAllow: /\n\nSitemap: {ORIGIN}/sitemap.xml\n",
            "no_sitemap": "User-agent: *\nAllow: /\nDisallow: /api/\n",
            "full_block": f"User-agent: *\nDisallow: /\n\nSitemap: {ORIGIN}/sitemap.xml\n",
            "blocks_sitemap": f"User-agent: *\nAllow: /\nDisallow: /ko/\n\nSitemap: {ORIGIN}/sitemap.xml\n",
            "yeti": f"User-agent: *\nAllow: /\nDisallow: /api/\n\nUser-agent: Yeti\nDisallow: /\n\nSitemap: {ORIGIN}/sitemap.xml\n",
        }
        expected = {
            "no_api": "robots_no_api_disallow",
            "no_sitemap": "robots_no_sitemap",
            "full_block": "robots_full_block",
            "blocks_sitemap": "robots_blocks_sitemap_url",
            "yeti": "robots_yeti_blocked",
        }
        for label, robots in bad_robots.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as td:
                root = pathlib.Path(td)
                _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"], robots=robots)
                report = self._run(root)
                self.assertIn(expected[label], self._codes(report), label)

    def test_gsc_export_missing_index(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            export = root / "gsc.json"
            export.write_text(json.dumps({"rows": [
                {"url": f"{ORIGIN}/ko/", "verdict": "PASS", "coverageState": "Submitted and indexed"},
                {"url": f"{ORIGIN}/en/", "verdict": "FAIL", "coverageState": "Crawled - currently not indexed"},
            ]}), encoding="utf-8")
            report = self._run(root, gsc_export=str(export))
            codes = self._codes(report)
            self.assertIn("gsc_index_missing", codes)
            self.assertEqual(report["summary"]["index_missing_external"], 1)
            self.assertEqual(report["external_console"]["google_search_console"]["status"], "checked")
            self.assertEqual(report["external_console"]["google_search_console"]["missing_urls"], [f"{ORIGIN}/en/"])

    def test_gsc_export_all_indexed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            export = root / "gsc.json"
            export.write_text(json.dumps([
                {"inspectionResult": {"indexStatusResult": {"verdict": "PASS"}}},
            ]), encoding="utf-8")
            # URL 없는 행은 무시 — 커버 0 (오류 아님, info)
            report = self._run(root, gsc_export=str(export))
            self.assertEqual(report["summary"]["errors"], 0)

    def test_naver_export_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            export = root / "naver.json"
            export.write_text(json.dumps({"indexed_urls": [f"{ORIGIN}/ko/"]}), encoding="utf-8")
            report = self._run(root, naver_export=str(export))
            self.assertIn("naver_index_missing", self._codes(report))
            self.assertEqual(report["summary"]["index_missing_external"], 1)
            # 전체 목록이면 0
            export.write_text(json.dumps({"indexed_urls": [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"]}), encoding="utf-8")
            report2 = self._run(root, naver_export=str(export))
            self.assertEqual(report2["summary"]["errors"], 0)

    def test_cli_exit_codes_and_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            _write_dist(root, _valid_pages(), [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            json_out = root / "out" / "report.json"
            md_out = root / "out" / "report.md"
            with contextlib.redirect_stdout(io.StringIO()):
                rc = self.mod.main(["--root", str(root), "--json-out", str(json_out), "--md-out", str(md_out)])
            self.assertEqual(rc, 0)
            self.assertTrue(json_out.is_file() and md_out.is_file())
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], "nexa-seo-indexing-check")
            self.assertEqual(data["summary"]["errors"], 0)
            self.assertIn("색인 누락", md_out.read_text(encoding="utf-8"))

            # 깨진 dist → exit 1
            pages = _valid_pages()
            pages["en/index.html"] = _page(GOOD_TITLE_KO, GOOD_DESC_EN, f"{ORIGIN}/en/")
            _write_dist(root, pages, [f"{ORIGIN}/ko/", f"{ORIGIN}/en/"])
            with contextlib.redirect_stdout(io.StringIO()):
                rc2 = self.mod.main(["--root", str(root)])
            self.assertEqual(rc2, 1)

    def test_real_repo_dist_if_present(self):
        dist = ROOT / "dist"
        if not (dist / "sitemap.xml").is_file():
            self.skipTest("dist/ 없음 — `python3 scripts/build.py --clean` 후 실행")
        robots = (dist / "robots.txt").read_text(encoding="utf-8") if (dist / "robots.txt").is_file() else ""
        if "Disallow: /api/" not in robots:
            # source 에 커밋된 오래된 dist 스냅샷(이 PR 과 무관) — fresh 빌드일 때만 실측 검사
            self.skipTest("dist/ 가 오래된 스냅샷(robots 에 /api/ 차단 없음) — build.py --clean 후 실행")
        report = self.mod.run_check(ROOT, dist, site_origin=None)
        # 234-A 정합: 220-A 로 루트 `/` 이 index,follow 색인 기준선이 되며 실빌드에 알려진 잔여 2건이 생겼다.
        #   ① description_duplicate(index.html, ko/index.html) — 루트와 /ko/ 홈이 같은 meta description
        #   ② indexable_missing_from_sitemap(<origin>/) — 루트 / 는 색인 가능하지만 sitemap.xml(155 URL)에 없다
        # 237-A 정합: 그 2건은 PR #407(235-A, scripts/build.py)이 루트 description 분리 + 루트 sitemap 등재로 해소한다.
        # 이 브랜치는 #407 을 merge하지 않으므로(파일 교집합 0), 빌드 산출물이 실제로 루트를 sitemap 에 넣었는지로
        # 허용 목록을 분기한다 — 미병합(현재 source)이면 루트 관련 2건만 허용, #407 병합 후(root_in_sitemap)에는
        # 허용 목록이 0건이 되어 오류 0건을 요구한다(사후 제거할 diff 는 docs/237a-followup.md).
        origin = report["site_origin"].rstrip("/")
        sitemap_text = (dist / "sitemap.xml").read_text(encoding="utf-8")
        root_in_sitemap = f"<loc>{origin}/</loc>" in sitemap_text
        allow_root_gap = 1 if not root_in_sitemap else 0
        errs = [f for f in report["findings"] if f["severity"] == "error"]
        for f in errs:
            if f["code"] == "indexable_missing_from_sitemap" and allow_root_gap:
                self.assertEqual(f["target"], f"{origin}/", f"루트 외 sitemap 누락: {f}")
            elif f["code"] == "description_duplicate" and allow_root_gap:
                self.assertEqual(f["target"], "index.html, ko/index.html", f"루트·/ko 외 description 중복: {f}")
            else:
                self.fail(f"알 수 없는 SEO 오류: {f}")
        self.assertLessEqual(report["summary"]["index_missing_static"], allow_root_gap)
        self.assertTrue(set(report["cross"]["missing_in_sitemap_urls"]) <= ({f"{origin}/"} if allow_root_gap else set()))
        self.assertEqual(report["summary"]["title_duplicate"], 0)
        self.assertLessEqual(report["summary"]["description_duplicate"], allow_root_gap)


# ============================================================================ 5. Flag 토글 CLI
def _kpi_report(games: dict) -> dict:
    """143-A evaluate_kpi_gate.py --format json 형태의 게임 리포트 생성."""
    out = {}
    for slug, (browsers, rate, decision) in games.items():
        out[slug] = {
            "slug": slug,
            "decision": decision,
            "ugc_open_eligible": decision == "PASS",
            "kpis": {
                "first_search_browsers": {"value": browsers, "decision": decision},
                "research_rate_14d_pct": {"value": rate, "decision": decision},
            },
        }
    return {"schema": "nexa-kpi-gate-report", "report_date": "2026-12-26", "games": out}


def _kpi_report_per_metric(games: dict) -> dict:
    out = {}
    for slug, (b, bd, r, rd, overall) in games.items():
        out[slug] = {
            "slug": slug, "decision": overall, "ugc_open_eligible": overall == "PASS",
            "kpis": {
                "first_search_browsers": {"value": b, "decision": bd},
                "research_rate_14d_pct": {"value": r, "decision": rd},
            },
        }
    return {"schema": "nexa-kpi-gate-report", "report_date": "2026-12-26", "games": out}


class TestToggleUgcFlag(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module(TOGGLE_SCRIPT, "toggle_ugc_flag_151a")

    def _run_cli(self, args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = self.mod.main(args)
        return rc, buf.getvalue()

    def _write_report(self, tmp: pathlib.Path, data: dict) -> pathlib.Path:
        p = tmp / "kpi.json"
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return p

    def test_constants_match_contract(self):
        self.assertEqual(self.mod.FLAG_KEY, "ugc_enabled_games")
        self.assertEqual(self.mod.THRESHOLDS["first_search_browsers"]["target"], 200)
        self.assertEqual(self.mod.THRESHOLDS["research_rate_14d_pct"]["target"], 15.0)

    def test_threshold_boundaries(self):
        d = self.mod.decide_from_value
        self.assertEqual(d("first_search_browsers", 199)[0], "FAIL")
        self.assertEqual(d("first_search_browsers", 200)[0], "PASS")
        self.assertEqual(d("research_rate_14d_pct", 14.9)[0], "FAIL")
        self.assertEqual(d("research_rate_14d_pct", 15.0)[0], "PASS")
        self.assertEqual(d("research_rate_14d_pct", 100.0)[0], "PASS")
        for bad in (None, float("nan"), float("inf"), "abc", True, -1, 101):
            self.assertEqual(d("research_rate_14d_pct", bad)[0], "PENDING_DATA", f"{bad!r}")
        self.assertEqual(d("first_search_browsers", None)[0], "PENDING_DATA")

    def test_classify_conservative(self):
        c = self.mod.classify_game
        # 리포트가 PASS 라 해도 수치가 199 면 FAIL 로 보수적
        fake_pass = {"decision": "PASS", "ugc_open_eligible": True,
                     "kpis": {"first_search_browsers": {"value": 199, "decision": "PASS"},
                              "research_rate_14d_pct": {"value": 15.0, "decision": "PASS"}}}
        self.assertEqual(c("tft", fake_pass)["decision"], "FAIL")
        # 리포트가 PASS 라 해도 값이 없으면 PENDING_DATA
        no_value = {"decision": "PASS", "ugc_open_eligible": True,
                    "kpis": {"first_search_browsers": {"value": None, "decision": "PASS"},
                             "research_rate_14d_pct": {"value": 15.0, "decision": "PASS"}}}
        self.assertEqual(c("tft", no_value)["decision"], "PENDING_DATA")
        # 수치만 있는 요약 입력
        flat = {"first_search_browsers": 200, "research_rate_14d_pct": 15.0}
        self.assertEqual(c("lol", flat)["decision"], "PASS")
        self.assertEqual(c("lol", {"first_search_browsers": 201, "research_rate_14d_pct": 14.99})["decision"], "FAIL")
        self.assertEqual(c("lol", {})["decision"], "PENDING_DATA")
        self.assertEqual(c("lol", None)["decision"], "PENDING_DATA")
        # 두 KPI 중 하나 FAIL 이면 종합 FAIL
        mixed = {"kpis": {"first_search_browsers": {"value": 250, "decision": "PASS"},
                          "research_rate_14d_pct": {"value": 14.9, "decision": "FAIL"}},
                 "decision": "FAIL", "ugc_open_eligible": False}
        self.assertEqual(c("tft", mixed)["decision"], "FAIL")

    def test_plan_enables_only_pass(self):
        report = self.mod.parse_report(_kpi_report({
            "tft": (210, 15.0, "PASS"),
            "lol": (199, 15.0, "FAIL"),
            "silver-palace": (None, None, "PENDING_DATA"),
        }))
        plan = self.mod.build_plan(report, current=[], known_games=["tft", "lol", "silver-palace"])
        self.assertEqual(plan["games"], ["tft"])
        self.assertEqual(plan["value"], "tft")
        self.assertEqual(plan["blocked"], [])
        self.assertEqual(plan["status"], "ok")
        self.assertEqual(plan["action"], "update")
        self.assertEqual(plan["eligible"], ["tft"])

    def test_plan_blocks_non_pass_request(self):
        report = self.mod.parse_report(_kpi_report({
            "tft": (210, 15.0, "PASS"),
            "lol": (199, 15.0, "FAIL"),
            "silver-palace": (None, None, "PENDING_DATA"),
        }))
        plan = self.mod.build_plan(report, current=[], enable=["tft", "lol", "silver-palace", "genshin"],
                                   known_games=["tft", "lol", "silver-palace", "genshin"])
        blocked = {b["game"]: b["reason"] for b in plan["blocked"]}
        self.assertEqual(blocked["lol"], "kpi_fail")
        self.assertEqual(blocked["silver-palace"], "kpi_pending_data")
        self.assertEqual(blocked["genshin"], "not_in_report")
        self.assertEqual(plan["status"], "blocked")
        self.assertNotIn("lol", plan["games"])
        self.assertNotIn("silver-palace", plan["games"])
        self.assertEqual(plan["games"], ["tft"])

    def test_plan_prunes_current_non_pass(self):
        report = self.mod.parse_report(_kpi_report({
            "tft": (210, 15.0, "PASS"),
            "lol": (50, 5.0, "FAIL"),
        }))
        plan = self.mod.build_plan(report, current=["tft", "lol"], known_games=["tft", "lol"])
        self.assertEqual(plan["games"], ["tft"])
        self.assertEqual(plan["removed_not_pass"], ["lol"])
        self.assertTrue(plan["changed"])

    def test_plan_disable_clear_noop(self):
        report = self.mod.parse_report(_kpi_report({"tft": (210, 15.0, "PASS"), "lol": (400, 20.0, "PASS")}))
        p1 = self.mod.build_plan(report, current=["lol", "tft"], known_games=["tft", "lol"])
        self.assertEqual(p1["games"], ["lol", "tft"])
        self.assertFalse(p1["changed"])
        self.assertEqual(p1["action"], "noop")
        p2 = self.mod.build_plan(report, current=["lol", "tft"], disable=["lol"], known_games=["tft", "lol"])
        self.assertEqual(p2["games"], ["tft"])
        p3 = self.mod.build_plan(report, current=["tft"], clear=True, known_games=["tft", "lol"])
        self.assertEqual(p3["games"], [])
        self.assertEqual(p3["value"], "")
        self.assertEqual(p3["action"], "clear")

    def test_cli_dry_run_default_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({
                "tft": (210, 15.0, "PASS"), "lol": (199, 15.0, "FAIL"),
            }))
            out = tmp / "payload.json"
            rc, stdout = self._run_cli(["--report", str(report_path), "--out", str(out), "--format", "json"])
            self.assertEqual(rc, 0, stdout)
            payload = json.loads(stdout)
            self.assertTrue(payload["dry_run"])
            self.assertFalse(payload["applied"])
            self.assertEqual(payload["value"], "tft")
            self.assertFalse(out.exists(), "dry-run 인데 파일이 쓰였다")

    def test_cli_apply_out_and_env_file(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({
                "tft": (210, 15.0, "PASS"),
                "lol": (250, 16.0, "PASS"),
                "silver-palace": (None, None, "PENDING_DATA"),
            }))
            out = tmp / "payload.json"
            env_file = tmp / ".env.local"
            env_file.write_text("# comment\nNEXT_PUBLIC_SITE_URL=https://example.test\nugc_enabled_games=lol,silver-palace\nOTHER=1\n",
                                encoding="utf-8")
            rc, stdout = self._run_cli(["--report", str(report_path), "--current", "lol,silver-palace",
                                        "--apply", "--out", str(out), "--env-file", str(env_file)])
            self.assertEqual(rc, 0, stdout)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(payload["dry_run"])
            self.assertTrue(payload["applied"])
            self.assertEqual(payload["games"], ["lol", "tft"])
            self.assertEqual(payload["removed_not_pass"], ["silver-palace"])
            env_text = env_file.read_text(encoding="utf-8")
            self.assertIn("ugc_enabled_games=lol,tft\n", env_text)
            self.assertNotIn("silver-palace", env_text)
            self.assertIn("NEXT_PUBLIC_SITE_URL=https://example.test", env_text)
            self.assertIn("OTHER=1", env_text)
            self.assertIn("ugc_enabled_games=lol,tft", stdout)

    def test_env_file_append_when_missing(self):
        new_text, before, existed = self.mod.render_env_file_update("A=1\nB=2", "tft")
        self.assertEqual(new_text, "A=1\nB=2\nugc_enabled_games=tft\n")
        self.assertEqual(before, "")
        self.assertFalse(existed)
        new_text2, before2, existed2 = self.mod.render_env_file_update("A=1\nexport ugc_enabled_games=old\nugc_enabled_games=dup\n", "")
        self.assertEqual(new_text2, "A=1\nugc_enabled_games=\n")
        self.assertTrue(existed2)
        self.assertEqual(before2, "export ugc_enabled_games=old")

    def test_cli_blocked_exit3_writes_nothing(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({
                "tft": (210, 15.0, "PASS"), "lol": (199, 15.0, "FAIL"),
            }))
            out = tmp / "payload.json"
            env_file = tmp / ".env.local"
            env_file.write_text("ugc_enabled_games=\n", encoding="utf-8")
            rc, stdout = self._run_cli(["--report", str(report_path), "--enable", "tft,lol",
                                        "--apply", "--out", str(out), "--env-file", str(env_file),
                                        "--format", "json"])
            self.assertEqual(rc, 3, stdout)
            self.assertFalse(out.exists())
            self.assertEqual(env_file.read_text(encoding="utf-8"), "ugc_enabled_games=\n")
            payload = json.loads(stdout)
            self.assertEqual(payload["status"], "blocked")
            self.assertEqual(payload["blocked"][0]["game"], "lol")

    def test_cli_apply_requires_output_target(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({"tft": (210, 15.0, "PASS")}))
            rc, _ = self._run_cli(["--report", str(report_path), "--apply"])
            self.assertEqual(rc, 2)

    def test_cli_invalid_report(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            bad = tmp / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            rc, _ = self._run_cli(["--report", str(bad)])
            self.assertEqual(rc, 2)
            rc2, _ = self._run_cli(["--report", str(tmp / "missing.json")])
            self.assertEqual(rc2, 2)

    def test_cli_github_env(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({"tft": (210, 15.0, "PASS")}))
            gh_env = tmp / "github_env"
            gh_env.write_text("EXISTING=1\n", encoding="utf-8")
            rc, _ = self._run_cli(["--report", str(report_path), "--apply", "--github-env", str(gh_env)])
            self.assertEqual(rc, 0)
            self.assertEqual(gh_env.read_text(encoding="utf-8"), "EXISTING=1\nugc_enabled_games=tft\n")

    def test_cli_current_from_environment(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            report_path = self._write_report(tmp, _kpi_report({"tft": (210, 15.0, "PASS")}))
            old = os.environ.get("ugc_enabled_games")
            os.environ["ugc_enabled_games"] = "tft"
            try:
                rc, stdout = self._run_cli(["--report", str(report_path), "--format", "json"])
            finally:
                if old is None:
                    os.environ.pop("ugc_enabled_games", None)
                else:
                    os.environ["ugc_enabled_games"] = old
            self.assertEqual(rc, 0)
            payload = json.loads(stdout)
            self.assertEqual(payload["previous"], ["tft"])
            self.assertEqual(payload["action"], "noop")
            self.assertFalse(payload["changed"])


# ============================================================================ 6. Auth JWT · 명함 API 계약
class TestAuthAndProfileContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.auth_src = read(AUTH_TS)
        cls.route_src = read(ROUTE_TS)
        cls.auth_code = code_without_comments(cls.auth_src)
        cls.route_code = code_without_comments(cls.route_src)

    def test_auth_ts_contract(self):
        for token in (
            'export const AUTH_PROVIDERS = ["discord", "google", "kakao"] as const;',
            'from "node:crypto"',
            'export const SUPABASE_AUDIENCE = "authenticated";',
            'export const SUPABASE_ROLE = "authenticated";',
            "SUPABASE_ISSUER_SUFFIX = \"/auth/v1\"",
            "CLOCK_SKEW_SECONDS = 30",
            'LEGACY_HANDLE_HEADER_TRUSTED = false',
            "verifyHs256",
            "verifyWithJwks",
            "RS256",
            "ES256",
            "alg === \"NONE\"",
            "alg_none_rejected",
            "auth_unconfigured",
            "token_expired",
            "provider_not_allowed",
            "anonymous_session",
            "unauthenticated",
            "is_anonymous === true",
            "invalid_audience",
            "invalid_role",
            "invalid_issuer",
            'headers.get("authorization")',
            "Bearer",
            "auth-token",
            "export async function getSupabaseAuthSession",
            "export function resolveOwnHandle",
            "status: 403",
            "code: \"forbidden\"",
            "code: \"invalid_handle\"",
            "HANDLE_PATTERN = /^[a-z0-9_]{3,24}$/",
            "export const SAFE_SESSION_FIELDS = [\"sub\", \"provider\", \"handle\", \"displayName\"] as const;",
            "FORBIDDEN_SESSION_CLAIMS",
        ):
            self.assertIn(token, self.auth_code, f"누락: {token}")

    def test_auth_ts_never_reads_legacy_header(self):
        # 헤더 핸들을 읽는 코드가 없어야 한다(상수 이름·주석만 존재)
        self.assertNotIn('headers.get("x-nexa-handle")', self.auth_code)
        self.assertNotIn("headers.get('x-nexa-handle')", self.auth_code)
        self.assertNotRegex(self.auth_code, r"x-nexa-handle\s*\)\s*;")

    def test_route_ts_contract(self):
        for token in (
            'export const runtime = "nodejs";',
            'export const dynamic = "force-dynamic";',
            'export async function GET',
            'export async function PUT',
            'export async function POST',
            "getSupabaseAuthSession(request)",
            "resolveOwnHandle(",
            "401",
            "403",
            "413",
            "422",
            "503",
            "storage_not_configured",
            "payload_too_large",
            "invalid_json",
            "pii_field_rejected",
            "server_managed_field",
            "unknown_field",
            "pii_blocked_display_name",
            "xss_blocked_display_name",
            "invalid_linked_account_uid",
            "duplicate_linked_account",
            "server_managed_field",
            "gamer_identity_cards",
            "SUPABASE_SERVICE_ROLE_KEY",
            "MAX_BODY_BYTES = 16 * 1024",
            "EMBEDDED_VERIFICATION_STATUS = \"unverified\"",
            "UID_PATTERNS",
            "steam: /^\\d{17}$/",
            "riot: /^[A-Za-z0-9_]{3,16}#[A-Za-z0-9]{2,8}$/",
            "mobile_game: /^\\d{6,12}$/",
            "\"steam\", \"riot\", \"mobile_game\"",
            "deletionRequestedAt !== null && visibility !== \"private\"",
            "visibilityForcedPrivate",
            "export function validateCardInput",
            "export function toCardRow",
            "export function toCardResponse",
        ):
            self.assertIn(token, self.route_code, f"누락: {token}")

    def test_route_ts_does_not_trust_legacy_header(self):
        self.assertNotIn("x-nexa-handle", self.route_code)
        self.assertNotIn("NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY", self.route_code)

    def test_forbidden_pii_fields_mirror_schema(self):
        schema = json.loads(read(ROOT / "data" / "schemas" / "cross-platform-profile.schema.json"))
        schema_forbidden = set(schema["x-nexa"]["pii_policy"]["forbidden_fields"])
        # 130-A 금지 필드가 라우트의 FORBIDDEN_PII_FIELDS 에 모두 들어 있어야 한다
        block = self.route_code.split("export const FORBIDDEN_PII_FIELDS = [", 1)[1].split("] as const;", 1)[0]
        route_fields = set(re.findall(r'"([a-z_]+)"', block))
        self.assertTrue(schema_forbidden <= route_fields,
                        f"누락: {sorted(schema_forbidden - route_fields)}")

    def test_to_card_row_has_no_pii_columns(self):
        block = self.route_code.split("export function toCardRow(", 1)[1].split("\n}", 1)[0]
        keys = re.findall(r"^\s{4}([a-z_]+)[:,]", block, flags=re.M)
        self.assertIn("handle", keys)
        self.assertIn("auth_user_id", keys)
        for forbidden in ("email", "phone", "real_name", "full_name", "address", "password", "token",
                          "access_token", "refresh_token", "oauth_token"):
            self.assertNotIn(forbidden, keys)
        self.assertNotIn("email", block)

    # ------------------------------------------------------------------ Node 22 런타임 하네스
    def _find_node(self):
        candidates = [os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node"]
        for c in candidates:
            if c and pathlib.Path(c).is_file():
                try:
                    ver = subprocess.run([c, "-p", "process.versions.node"], capture_output=True, text=True, timeout=10)
                    major_minor = tuple(int(x) for x in ver.stdout.strip().split(".")[:2])
                    if major_minor >= (22, 6):
                        return c
                except Exception:
                    continue
        return None

    def test_node_runtime_harness_if_node22(self):
        node = self._find_node()
        if not node:
            self.skipTest("Node 22.6+ 없음 — TS 런타임 하네스 skip (정적 계약 검사는 위에서 통과)")
        harness_js = r"""
import crypto from "node:crypto";
let failures = 0, checks = 0;
function ok(name, cond, detail="") { checks++; if (cond) console.log("PASS "+name); else { failures++; console.log("FAIL "+name+" "+(detail||"")); } }
const auth = await import("./supabase-auth.ts");
const route = await import("./route.ts");
const URL_ = "https://demo.supabase.co", SECRET = "harness-secret-151a", SUB = "11111111-2222-3333-4444-555555555555";
const b64 = (v) => (Buffer.isBuffer(v) ? v : Buffer.from(typeof v === "string" ? v : JSON.stringify(v))).toString("base64url");
function sign(payload, { secret = SECRET, alg = "HS256" } = {}) {
  const input = b64({ alg, typ: "JWT" }) + "." + b64(payload);
  if (alg === "none") return input + ".";
  return input + "." + b64(crypto.createHmac("sha256", secret).update(input).digest());
}
function payload(over = {}) {
  const now = Math.floor(Date.now()/1000);
  return { aud: "authenticated", exp: now+3600, iat: now, iss: URL_+"/auth/v1", role: "authenticated", sub: SUB,
           app_metadata: { provider: "discord" }, user_metadata: { nexa_handle: "nexa_player" }, email: "p@example.com", ...over };
}
function req(method, headers = {}, body) { return new Request("https://nexa.test/api/profile/cross-platform", { method, headers, body: body === undefined ? undefined : JSON.stringify(body) }); }
const BODY = { displayName: "별빛탐험가", preferredLangs: ["ko"], timezone: "Asia/Seoul", pinnedGame: "lol", favoriteGames: ["lol","tft"],
  dailyRoutine: ["lol"], ownedCharacters: [{ game: "genshin", name: "푸리나" }],
  linkedAccounts: [{ platform: "steam", uid: "76561198000000000", game: "arc-raiders", region: "asia" }],
  visibility: "public", consentVersion: "2026-12-26", deletionRequestedAt: null };

for (const k of ["NEXT_PUBLIC_SUPABASE_URL","NEXT_PUBLIC_SUPABASE_ANON_KEY","SUPABASE_JWT_SECRET","SUPABASE_AUTH_JWKS_URL","SUPABASE_SERVICE_ROLE_KEY"]) delete process.env[k];

// 1) 인증 없음 → 401
let r = await route.GET(req("GET")); ok("no auth GET 401", r.status === 401 && (await r.json()).code === "unauthenticated");
r = await route.PUT(req("PUT", {}, BODY)); ok("no auth PUT 401", r.status === 401);
r = await route.PUT(req("PUT", { "x-nexa-handle": "nexa_player" }, BODY)); ok("legacy header only 401", r.status === 401);
// 2) fail-closed — 설정 없음
const token = sign(payload());
r = await route.GET(req("GET", { authorization: "Bearer " + token })); ok("auth_unconfigured 401", r.status === 401 && (await r.json()).code === "auth_unconfigured");
// 3) HS256 설정
process.env.NEXT_PUBLIC_SUPABASE_URL = URL_; process.env.SUPABASE_JWT_SECRET = SECRET;
const H = { authorization: "Bearer " + token };
r = await route.GET(req("GET", H)); ok("own GET → 503 storage_not_configured", r.status === 503 && (await r.json()).code === "storage_not_configured");
r = await route.GET(req("GET", H, undefined)); // no-op
const otherUrl = "https://nexa.test/api/profile/cross-platform?handle=other_user";
r = await route.GET(new Request(otherUrl, { headers: H })); ok("other handle GET 403", r.status === 403 && (await r.json()).code === "forbidden");
r = await route.PUT(req("PUT", H, { ...BODY, handle: "other_user" })); ok("other handle PUT 403", r.status === 403);
r = await route.POST(req("POST", H, { ...BODY, handle: "other_user" })); ok("other handle POST 403", r.status === 403);
r = await route.PUT(req("PUT", H, { ...BODY, handle: "nexa_player" })); ok("own PUT valid → 503", r.status === 503);
r = await route.POST(req("POST", H, BODY)); ok("own POST valid → 503", r.status === 503);
r = await route.PUT(req("PUT", H, { ...BODY, email: "a@b.com" })); ok("email field 422 pii_field_rejected", r.status === 422 && (await r.json()).code === "pii_field_rejected");
r = await route.PUT(req("PUT", H, { ...BODY, displayName: "<script>x</script>" })); ok("displayName XSS 400", r.status === 400 && (await r.json()).code === "xss_blocked_display_name");
r = await route.PUT(req("PUT", H, { ...BODY, displayName: "010-1234-5678" })); ok("displayName phone 400", r.status === 400 && (await r.json()).code === "pii_blocked_display_name");
r = await route.PUT(req("PUT", H, { ...BODY, verificationStatus: "verified" })); ok("self verification 422", r.status === 422 && (await r.json()).code === "server_managed_field");
r = await route.PUT(req("PUT", H, { ...BODY, linkedAccounts: [{ platform: "steam", uid: "12" }] })); ok("bad steam uid 422", r.status === 422);
// 토큰 실패
const now = Math.floor(Date.now()/1000);
const bad = [
  ["expired", sign(payload({ exp: now - 3600 })), "token_expired"],
  ["provider github", sign(payload({ app_metadata: { provider: "github" } })), "provider_not_allowed"],
  ["provider email", sign(payload({ app_metadata: { provider: "email" } })), "provider_not_allowed"],
  ["service_role", sign(payload({ role: "service_role" })), "invalid_token"],
  ["wrong aud", sign(payload({ aud: "anon" })), "invalid_token"],
  ["wrong iss", sign(payload({ iss: "https://evil.test/auth/v1" })), "invalid_token"],
  ["anonymous", sign(payload({ is_anonymous: true })), "anonymous_session"],
  ["bad sig", sign(payload(), { secret: "wrong" }), "invalid_token"],
  ["alg none", sign(payload(), { alg: "none" }), "invalid_token"],
];
for (const [label, t, code] of bad) { const res = await auth.verifySupabaseAccessToken(t); ok("reject "+label+" → "+code, res.ok === false && res.code === code, JSON.stringify(res)); }
// provider 3종 + 핸들 파생 + PII 미노출
for (const p of ["discord", "google", "kakao"]) { const res = await auth.verifySupabaseAccessToken(sign(payload({ app_metadata: { provider: p } }))); ok("provider "+p+" ok", res.ok === true && res.session.provider === p); }
let res = await auth.verifySupabaseAccessToken(sign(payload({ user_metadata: {} })));
ok("fallback handle u_<12hex>", res.ok === true && /^u_[0-9a-f]{12}$/.test(res.session.handle));
ok("session no email", res.ok === true && !JSON.stringify(res.session).includes("p@example.com") && Object.keys(res.session).sort().join(",") === "displayName,handle,provider,sub");
res = await auth.verifySupabaseAccessToken(sign(payload({ user_metadata: { preferred_username: "Cool_Player!!" } })));
ok("nickname normalized handle", res.ok === true && res.session.handle === "cool_player");
// 검증 헬퍼
const v = route.validateCardInput(BODY);
ok("validateCardInput ok", v.ok === true);
ok("linked verificationStatus unverified", v.ok === true && v.value.linkedAccounts[0].verificationStatus === "unverified");
const del = route.validateCardInput({ ...BODY, visibility: "public", deletionRequestedAt: "2026-12-26T04:00:00+09:00" });
ok("deletion forces private", del.ok === true && del.value.visibility === "private" && del.value.visibilityForcedPrivate === true);
const empty = route.validateCardInput({ consentVersion: "2026-12-26" });
ok("missing displayName 422", empty.ok === false && empty.code === "invalid_display_name");
const row = route.toCardRow({ sub: SUB, provider: "discord", handle: "nexa_player", displayName: null }, "nexa_player", v.value, "2026-12-26T00:00:00.000Z");
ok("toCardRow no PII keys", !/(^|,)(email|phone|real_name|full_name|address|password|token)/.test(Object.keys(row).join(",")));
// 쿠키 폴백
const cookie = "sb-demo-auth-token=" + encodeURIComponent(JSON.stringify([token, "r", null]));
r = await route.GET(req("GET", { cookie })); ok("cookie fallback auth → 503", r.status === 503);
// JWKS(RS256) 경로
const envJ = { NEXT_PUBLIC_SUPABASE_URL: URL_ };
const rsa = crypto.generateKeyPairSync("rsa", { modulusLength: 2048 });
const jwk = rsa.publicKey.export({ format: "jwk" });
const input = b64({ alg: "RS256", typ: "JWT", kid: "k1" }) + "." + b64(payload());
const rsToken = input + "." + b64(crypto.sign("RSA-SHA256", Buffer.from(input), rsa.privateKey));
auth.resetJwksCache();
res = await auth.verifySupabaseAccessToken(rsToken, { env: envJ, fetchJwks: async () => ({ keys: [{ ...jwk, kid: "k1", alg: "RS256", use: "sig" }] }) });
ok("RS256 JWKS verify ok", res.ok === true, JSON.stringify(res));
console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            (tmp / "supabase-auth.ts").write_text(self.auth_src, encoding="utf-8")
            rewritten = self.route_src.replace('from "next/server"', 'from "./next-server-stub.ts"')
            rewritten = rewritten.replace('from "@/lib/supabase-auth"', 'from "./supabase-auth.ts"')
            (tmp / "route.ts").write_text(rewritten, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(
                "export class NextResponse {\n"
                "  status: number; body: unknown;\n"
                "  constructor(body: unknown, init?: { status?: number }) { this.body = body; this.status = init?.status ?? 200; }\n"
                "  static json(body: unknown, init?: { status?: number }) { return new NextResponse(body, init); }\n"
                "  async json() { return this.body; }\n"
                "}\n",
                encoding="utf-8",
            )
            (tmp / "harness.mjs").write_text(harness_js, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, timeout=120, cwd=str(tmp),
            )
            output = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, output[-3000:])
            self.assertIn("failures=0", output, output[-2000:])


# ============================================================================ 7. 문서
class TestDocs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(DOC)

    def test_required_sections(self):
        for token in (
            "analytics_daily_ops.sql",
            "check_seo_indexing.py",
            "toggle_ugc_flag.py",
            "supabase-auth.ts",
            "profile/cross-platform/route.ts",
            "005_gamer_identity_cards.sql",
            "Discord",
            "Google",
            "Kakao",
            "401",
            "403",
            "fail-closed",
            "ugc_enabled_games",
            "실명",
            "전화",
            "이메일",
            "pglast",
            "Google Search Console",
            "네이버",
            "ugc_enabled_games=tft",
            "미적용",
            "evaluate_kpi_gate.py",
        ):
            self.assertIn(token, self.doc, f"문서 누락: {token}")

    def test_no_secret_values(self):
        for pat in SECRET_PATTERNS:
            self.assertIsNone(pat.search(self.doc), pat.pattern)


if __name__ == "__main__":
    unittest.main(verbosity=2)
