#!/usr/bin/env python3
"""173-A 회귀 테스트 — 비PII 분석 차원 확장(006) · /api/events/search game_slug · tests/149a 호환.

    python3 -m pytest tests/173a/ -v

검증 층
  1) 006_analytics_dimensions.sql — pglast AST(AlterTable·Do·Comment·Index) · 멱등 IF NOT EXISTS ·
     device_class 4값 CHECK · game_slug 정규식 CHECK · (game_slug, created_at) 인덱스 ·
     UA 원문·IP 컬럼 0 · 기존 권한/RLS 무변경 · [검증 SQL] 블록
  2) /api/events/search route.ts — readGameSlug 정규식·길이 상한·null 안전 처리(파이썬 대응 구현 교차) ·
     recordSearchEvent 로 game_slug 전달 · analytics.ts insertSearchEvent · types.ts 화이트리스트
  3) 기존 PII 차단 100% 유지 — search.ts PII_PATTERNS 12종 추출 + 74+ PII 변형 차단 + 안전 질의 통과 +
     PII 질의의 스킵 경로(recordSearchEvent 앞) 정적 확인
  4) Node 22 런타임 하네스(없으면 skip) — 실제 route.POST 호출(game_slug 23종 케이스 · PII 80+ 페이로드) ·
     실제 analytics.insertSearchEvent/insertPageView 행 검증
  5) 호환 — tests/149a 주 migration 목록(006 허용 · analytics_weekly_executive.sql 선택 허용) · 149a 실행
  6) 문서 docs/173a-* 필수 토큰 · 비밀값 0
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
SQL_001 = APP / "supabase" / "migrations" / "001_init_production.sql"
SQL_006 = APP / "supabase" / "migrations" / "006_analytics_dimensions.sql"
ROUTE_TS = SRC / "app" / "api" / "events" / "search" / "route.ts"
SEARCH_TS = LIB / "search.ts"
ANALYTICS_TS = LIB / "analytics.ts"
TYPES_TS = LIB / "types.ts"
TEST_149A = ROOT / "tests" / "149a" / "test_149a_nextjs_backend.py"
DOC_173A = ROOT / "docs" / "173a-analytics-dimensions-006.md"
NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

DEVICE_CLASSES = ("mobile", "tablet", "desktop", "unknown")
GAME_SLUG_RE = r"^[a-z0-9-]+$"
MAX_GAME_SLUG_LEN = 40


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_sql_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def flat_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if not cand:
            continue
        try:
            ver = subprocess.run([cand, "-p", "process.versions.node"], capture_output=True, text=True, timeout=10)
            if ver.returncode == 0 and int(ver.stdout.strip().split(".")[0]) >= 22:
                return cand
        except Exception:
            continue
    return None


# ============================================================================ TS 추출 (149a 와 같은 방식)
def ts_array(text: str, name: str) -> list[str]:
    match = re.search(rf"\b{name}\s*=\s*\[(.*?)\]\s*as const;", text, re.S)
    assert match, f"TS 배열 {name} 를 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', match.group(1))


def extract_pii_patterns() -> list[tuple[str, re.Pattern[str]]]:
    text = read(SEARCH_TS)
    block = re.search(r"export const PII_PATTERNS[^=]*=\s*\[(.*?)\];", text, re.S)
    assert block, "PII_PATTERNS 블록을 찾지 못했습니다"
    patterns: list[tuple[str, re.Pattern[str]]] = []
    for line in block.group(1).splitlines():
        m = re.search(r'\{\s*kind:\s*"([a-z_]+)",\s*regex:\s*/(.+)/([a-z]*)\s*,?\s*\}', line.strip())
        if not m:
            continue
        kind, body, flags = m.group(1), m.group(2), m.group(3)
        body = body.replace(r"\/", "/")
        py_flags = re.IGNORECASE if "i" in flags else 0
        patterns.append((kind, re.compile(body, py_flags)))
    return patterns


_EXTRACTED = extract_pii_patterns()
DATE_RE = re.compile(r"(?<![0-9])[0-9]{4}[-./][0-9]{1,2}[-./][0-9]{1,2}(?![0-9])")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")


def ts_normalize_term(term: str | None) -> str | None:
    if term is None:
        return None
    value = re.sub(r"\s+", " ", CONTROL_RE.sub(" ", str(term))).strip()
    return value or None


def ts_pii_kinds(text: str | None) -> list[str]:
    if text is None:
        return []
    probe = unicodedata.normalize("NFKC", str(text))
    if not probe:
        return []
    phone_probe = DATE_RE.sub(" ", probe)
    found = []
    for kind, rx in _EXTRACTED:
        hay = phone_probe if kind.startswith("phone") else probe
        if rx.search(hay) is not None:
            found.append(kind)
    return found


def ts_sanitize_query(term: str | None) -> str | None:
    norm = ts_normalize_term(term)
    if norm is None:
        return None
    if ts_pii_kinds(norm):
        return None
    out = norm[:80].rstrip()
    return out or None


def extract_route_constants() -> tuple[re.Pattern[str], int]:
    """route.ts 의 GAME_SLUG_PATTERN · MAX_GAME_SLUG_LEN 리터럴을 읽는다."""
    text = read(ROUTE_TS)
    m = re.search(r"const GAME_SLUG_PATTERN = /(.+?)/;", text)
    assert m, "route.ts GAME_SLUG_PATTERN 리터럴을 찾지 못했습니다"
    ml = re.search(r"const MAX_GAME_SLUG_LEN = (\d+);", text)
    assert ml, "route.ts MAX_GAME_SLUG_LEN 리터럴을 찾지 못했습니다"
    return re.compile(m.group(1)), int(ml.group(1))


def read_game_slug_mirror(value: object) -> str | None:
    """route.ts readGameSlug 의 파이썬 대응 구현(같은 정규식 리터럴·길이 상한·PII 가드)."""
    if not isinstance(value, str):
        return None
    candidate = value.strip()
    pattern, max_len = extract_route_constants()
    if len(candidate) < 1 or len(candidate) > max_len:
        return None
    if pattern.search(candidate) is None:
        return None
    if ts_pii_kinds(candidate):
        return None
    return candidate


# 74+ PII 변형 — email · url · phone · rrn · card · long_id · 전각(NFKC) · 복합
PII_VARIANTS: list[str] = [
    # email 14
    "user@example.com", "USER@EXAMPLE.COM", "a.b+c@sub.domain.co.kr", "user＠example.com",
    "user @ example . com", "a@b.io", "메일 user@naver.com 주소", "x@y.org",
    "first.last@company.net", "테스트@네이버.컴", "foo@bar.co", "9@q.kr",
    "name+tag@gmail.com", "support@nexa.gg",
    # url 18
    "https://example.com", "http://a.b", "HTTP://EXAMPLE.COM", "www.example.com", "WWW.NAVER.COM",
    "ftp://files.example.com", "javascript:alert(1)", "data:text/html,hi", "//evil.example.com",
    "example.com/path", "bit.ly/abc123", "naver.com/a", "https://a.b/c?d=e", "www.anantagame.com",
    "https://goldmir-95.github.io/lol/", "http://localhost:3000", "discord.gg/nexatest",
    "HTTPS://SHOP.EXAMPLE.ORG/item",
    # phone 26
    "010-1234-5678", "01012345678", "010 1234 5678", "010.1234.5678", "+82 10-1234-5678",
    "+82-10-1234-5678", "02-123-4567", "02.123.4567", "031 123 4567", "1588-1234", "1899-1234",
    "０１０-１２３４-５６７８", "+1 (415) 555-2671", "010-9876-5432", "010 9876 5432",
    "02-987-6543", "051-123-4567", "064-700-1234", "1566-9999", "1644-0000", "0101234567",
    "+82 10 1234 5678", "+82-2-123-4567", "(02) 123-4567", "031.999.8888", "＋８２ １０ ５５５５ １２３４",
    # rrn / card / long id 16
    "900101-1234567", "900101 1234567", "9001011234567", "９００１０１-１２３４５６７",
    "4111-1111-1111-1111", "4111 1111 1111 1111", "4111111111111111", "1234-5678-9012-3456",
    "1234567890123", "1234 5678 9012 3456 7", "123-456-789-012-345",
    "560101-2345678", "750505-1122334", "5500-0000-1111-2222", "110-123-456789",
    "8801011234567",
    # 복합(안내 문장 안 PII) 12
    "제 번호는 010-1234-5678 입니다", "연락처 user@naver.com", "자세히 www.example.com 참고",
    "계좌 1234567890123", "주민번호 900101-1234567 확인", "카드 4111-1111-1111-1111 결제",
    "010.1234.5678로 연락", "메일: a@b.io", "http://a.b 링크", "+82 10-1234-5678 문자",
    "사업자 123-45-67890", "내 번호 01098765432",
    # 구두점·전각 우회 4
    "user＠example．com", "０１０．１２３４．５６７８", "ｗｗｗ．ｅｘａｍｐｌｅ．ｃｏｍ", "４１１１－１１１１－１１１１－１１１１",
]

SAFE_QUERIES = [
    ("실버 팰리스", "실버 팰리스"), ("  실버   팰리스  ", "실버 팰리스"), ("ㅅㅂㅍㄹㅅ", "ㅅㅂㅍㄹㅅ"),
    ("원신 7.3", "원신 7.3"), ("2026-12-25", "2026-12-25"), ("lol 16.24", "lol 16.24"), ("op.gg", "op.gg"),
    ("명조 4.0 쿠폰", "명조 4.0 쿠폰"), ("TFT 19.2 메타", "TFT 19.2 메타"), ("증바람 ㅈㅂㄹ", "증바람 ㅈㅂㄹ"),
    ("스타레일 워프 천장", "스타레일 워프 천장"), ("포켓몬 18타입 상성", "포켓몬 18타입 상성"),
    ("010", "010"), ("버전 1.0.0", "버전 1.0.0"), ("ㅁㅈ", "ㅁㅈ"), ("실버팰리스", "실버팰리스"),
]


# ============================================================================ 1. SQL 006
class Migration006Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = read(SQL_006)
        cls.code = strip_sql_comments(cls.sql)
        cls.flat = flat_ws(cls.code)
        cls.sql001 = read(SQL_001)
        cls.code001 = strip_sql_comments(cls.sql001)

    def test_006_exists_and_parses_as_postgres(self):
        import pglast
        stmts = pglast.parse_sql(self.sql)
        kinds = [s.stmt.__class__.__name__ for s in stmts]
        self.assertEqual(
            kinds,
            ["AlterTableStmt", "DoStmt", "CommentStmt", "AlterTableStmt", "DoStmt", "CommentStmt", "IndexStmt"],
            kinds,
        )

    def test_006_adds_device_class_and_game_slug_idempotently(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        alters = [s for s in stmts if s.stmt.__class__.__name__ == "AlterTableStmt"] if hasattr(stmts[0], "stmt") else []
        alters = [s for s in stmts if s.__class__.__name__ == "AlterTableStmt"]
        self.assertEqual(len(alters), 2)
        seen = {}
        for al in alters:
            table = al.relation.relname
            self.assertEqual(al.relation.schemaname, "public", table)
            self.assertEqual(len(al.cmds), 1, table)
            cmd = al.cmds[0]
            self.assertEqual(int(cmd.subtype), 0, f"{table}: ADD COLUMN 이어야 한다")  # AT_AddColumn
            self.assertTrue(cmd.missing_ok, f"{table}: IF NOT EXISTS(missing_ok) 이어야 한다")
            coldef = cmd.def_
            seen[table] = (coldef.colname, coldef.typeName.names[-1].sval)
        self.assertEqual(seen["page_views"], ("device_class", "text"))
        self.assertEqual(seen["search_events"], ("game_slug", "text"))
        # 텍스트로도 IF NOT EXISTS 확인
        self.assertIn("alter table public.page_views add column if not exists device_class text;", self.flat)
        self.assertIn("alter table public.search_events add column if not exists game_slug text;", self.flat)

    def test_006_device_class_check_constraint_four_values(self):
        self.assertIn("page_views_device_class_allowed", self.code)
        self.assertIn(
            "check (device_class is null or device_class in ('mobile', 'tablet', 'desktop', 'unknown'))",
            self.flat,
        )
        # DO 블록이 pg_constraint 로 제약 이름 존재를 먼저 본다(멱등)
        self.assertRegex(
            self.flat,
            r"if not exists \( select 1 from pg_constraint where conrelid = 'public\.page_views'::regclass and conname = 'page_views_device_class_allowed' \) then alter table public\.page_views add constraint page_views_device_class_allowed",
        )
        # 4값 외 값은 CHECK 로 거부(예: bot) — 허용값 정확히 4개
        m = re.search(r"device_class in \(([^)]*)\)", self.flat)
        self.assertIsNotNone(m)
        self.assertEqual(tuple(re.findall(r"'([a-z]+)'", m.group(1))), DEVICE_CLASSES)

    def test_006_game_slug_check_constraint_and_length(self):
        import pglast
        self.assertIn("search_events_game_slug_format", self.code)
        self.assertIn("game_slug is null", self.flat)
        self.assertIn(f"game_slug ~ '{GAME_SLUG_RE}'", self.flat)
        self.assertIn(f"char_length(game_slug) between 1 and {MAX_GAME_SLUG_LEN}", self.flat)
        self.assertRegex(
            self.flat,
            r"if not exists \( select 1 from pg_constraint where conrelid = 'public\.search_events'::regclass and conname = 'search_events_game_slug_format' \) then alter table public\.search_events add constraint search_events_game_slug_format",
        )
        # DO 블록 본문(AST)에도 CHECK 가 들어 있다
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        dos = [s for s in stmts if s.__class__.__name__ == "DoStmt"]
        bodies = " ".join(flat_ws(d.args[0].arg.sval) for d in dos)
        self.assertIn("search_events_game_slug_format", bodies)
        self.assertIn(f"game_slug ~ '{GAME_SLUG_RE}'", bodies)

    def test_006_game_slug_created_index_ast(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        indexes = [s for s in stmts if s.__class__.__name__ == "IndexStmt"]
        self.assertEqual(len(indexes), 1)
        idx = indexes[0]
        self.assertEqual(idx.idxname, "search_events_game_slug_created_idx")
        self.assertEqual(idx.relation.schemaname, "public")
        self.assertEqual(idx.relation.relname, "search_events")
        self.assertTrue(idx.if_not_exists)
        self.assertEqual([p.name for p in idx.indexParams], ["game_slug", "created_at"])
        self.assertIn(
            "create index if not exists search_events_game_slug_created_idx on public.search_events (game_slug, created_at);",
            self.flat,
        )

    def test_006_no_pii_columns_never_user_agent_or_ip(self):
        code = self.code.lower()
        # DDL 부분(comment on ... 문장 제외)에는 UA 원문·IP 컬럼이 없다
        ddl = "\n".join(l for l in code.splitlines() if not l.strip().startswith("comment on"))
        for forbidden in ("user_agent", "useragent", "user-agent", "ip_address", "ip_addr", "remote_addr", "client_ip", "email", "phone"):
            self.assertNotIn(forbidden, ddl, f"006 DDL 에 금지 컬럼/토큰: {forbidden}")
        # 헤더·컬럼 주석에는 'User-Agent 원문·IP ... 저장하지 않는다' 고지
        self.assertIn("User-Agent 원문·IP 주소는 절대 저장하지 않는다", self.sql)
        self.assertIn("User-Agent 원문·IP 주소는 저장하지 않는다", self.sql)
        # 컬럼을 새로 만드는 것은 device_class · game_slug 두 개뿐
        self.assertEqual(len(re.findall(r"\badd column if not exists\b", code)), 2)
        self.assertEqual(sorted(re.findall(r"add column if not exists ([a-z_]+)", code)), ["device_class", "game_slug"])

    def test_006_is_idempotent_and_changes_no_authority(self):
        code = self.code.lower()
        self.assertEqual(len(re.findall(r"\badd column if not exists\b", code)), 2)
        self.assertEqual(len(re.findall(r"\bcreate index if not exists\b", code)), 1)
        self.assertEqual(len(re.findall(r"\bdo \$\$", code)), 2)
        for forbidden in ("drop table", "drop column", "truncate", "disable row level security",
                          "revoke ", "grant ", "create table", "create or replace function",
                          "drop policy", "drop trigger", "alter column", "drop constraint"):
            self.assertNotIn(forbidden, code, f"006 이 기존 스키마·권한을 바꾼다: {forbidden}")
        self.assertIsNone(re.search(r"password\s*=|-----BEGIN", self.sql, re.I))

    def test_006_targets_existing_001_tables_and_new_columns(self):
        # 001 이 만든 테이블에만 컬럼을 붙인다
        self.assertRegex(self.code001, r"create table if not exists public\.search_events \(")
        self.assertRegex(self.code001, r"create table if not exists public\.page_views \(")
        # 001 에는 아직 없는 컬럼이다(006 이 신규 추가)
        for col in ("device_class", "game_slug"):
            self.assertNotRegex(self.code001, rf"\b{col}\b")
        # 기존 001 핵심 가드·RLS 는 그대로
        for token in ("search_events_guard_pii_trg", "search_events_deny_public", "page_views_deny_public",
                      "revoke update, delete, truncate on table public.page_views from service_role"):
            self.assertIn(token, self.sql001)

    def test_006_has_verification_sql_block(self):
        self.assertIn("[검증 SQL]", self.sql)
        for token in ("information_schema.columns", "pg_constraint", "pg_indexes",
                      "search_events_game_slug_created_idx", "page_views_device_class_allowed",
                      "search_events_game_slug_format", "search_events_guard_pii_trg"):
            self.assertIn(token, self.sql)
        # 실행되는 SQL(주석 제거)에는 검증용 DML 도 없다 — DDL 4종(add column·add constraint·comment·create index)뿐
        self.assertIsNone(re.search(r"\b(insert|delete|update|truncate|drop)\b", self.code, re.I))

    def test_006_consistent_with_ts_whitelists(self):
        analytics = read(ANALYTICS_TS)
        self.assertEqual(
            ts_array(analytics, "SEARCH_EVENT_COLUMNS"),
            ["created_at", "session_id", "query_norm", "results", "lang", "is_test", "game_slug"],
        )
        self.assertEqual(
            ts_array(analytics, "PAGE_VIEW_COLUMNS"),
            ["created_at", "browser_id", "path", "referrer_host", "utm_source", "utm_medium",
             "utm_campaign", "lang", "is_test", "device_class"],
        )
        self.assertIn('export const DEVICE_CLASSES: readonly DeviceClass[] = ["mobile", "tablet", "desktop", "unknown"];', analytics)
        # route.ts 정규식·길이 상한 == 006 CHECK
        pattern, max_len = extract_route_constants()
        self.assertEqual(pattern.pattern, GAME_SLUG_RE)
        self.assertEqual(max_len, MAX_GAME_SLUG_LEN)
        self.assertIn(f"char_length(game_slug) between 1 and {max_len}", self.flat)


# ============================================================================ 2. route.ts · types.ts · analytics.ts
class RouteGameSlugContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = read(ROUTE_TS)
        cls.analytics = read(ANALYTICS_TS)
        cls.types = read(TYPES_TS)

    def test_route_has_whitelist_constants(self):
        self.assertIn("const GAME_SLUG_PATTERN = /^[a-z0-9-]+$/;", self.route)
        self.assertIn("const MAX_GAME_SLUG_LEN = 40;", self.route)
        self.assertIn("function readGameSlug(value: unknown): string | null", self.route)
        self.assertIn('if (typeof value !== "string") return null;', self.route)
        self.assertIn("const candidate = value.trim();", self.route)
        self.assertIn("if (candidate.length < 1 || candidate.length > MAX_GAME_SLUG_LEN) return null;", self.route)
        self.assertIn("if (!GAME_SLUG_PATTERN.test(candidate)) return null;", self.route)
        self.assertIn("if (containsPii(candidate)) return null;", self.route)
        self.assertIn('import { containsPii, sanitizeQuery } from "@/lib/search";', self.route)

    def test_route_reads_game_slug_and_passes_to_record(self):
        self.assertIn("const gameSlug = readGameSlug(body.game_slug);", self.route)
        start = self.route.find("await recordSearchEvent({")
        self.assertGreater(start, 0)
        call = self.route[start:self.route.find("});", start)]
        for token in ("session_id: sessionCandidate", "query_norm: queryNorm", "results,",
                      "lang,", "is_test: isTest", "game_slug: gameSlug"):
            self.assertIn(token, call, f"recordSearchEvent 인자 누락: {token}")
        # game_slug 는 선택 필드 — body.game_slug 없어도 계약(400)이 바뀌지 않는다
        self.assertNotIn('fail(400, "invalid_game_slug")', self.route)
        self.assertNotIn("invalid_game_slug", self.route)

    def test_route_never_reads_user_agent_or_ip(self):
        code = "\n".join(l for l in self.route.splitlines() if not l.lstrip().startswith(("*", "/*", "//")))
        for forbidden in ("user-agent", "userAgent", "headers.get", "x-forwarded-for", "x-real-ip", "request.ip"):
            self.assertNotIn(forbidden, code)

    def test_types_and_analytics_wire_game_slug(self):
        block = re.search(r"export interface SearchEventInput \{(.*?)\n\}", self.types, re.S).group(1)
        self.assertIn("game_slug?: string | null;", block)
        self.assertIn('export type DeviceClass = "mobile" | "tablet" | "desktop" | "unknown";', self.types)
        page_block = re.search(r"export interface PageViewInput \{(.*?)\n\}", self.types, re.S).group(1)
        self.assertIn("device_class?: DeviceClass | null;", page_block)
        self.assertIn("game_slug: input.game_slug ?? null,", self.analytics)
        self.assertIn("device_class: normalizeDeviceClass(input.device_class),", self.analytics)
        self.assertIn("export function normalizeDeviceClass(value: unknown): DeviceClass | null", self.analytics)
        # row 에 넣는 키는 화이트리스트 그대로 — UA·IP·이메일 키 없음
        for forbidden in ("user_agent", "ip_address", "remote_addr", "email", "phone"):
            self.assertNotIn(forbidden, self.analytics.split("insertSearchEvent")[1].split("recordSearchEvent")[0])

    def test_read_game_slug_python_mirror_valid_and_invalid(self):
        self.assertGreaterEqual(len(PII_VARIANTS), 74)
        valid = ["lol", "tft", "silver-palace", "arc-raiders", "gta-6", "palworld-mobile", "wuwa",
                 "a", "a-b-c", "  silver-palace  ", "x" * MAX_GAME_SLUG_LEN, "lol-2"]
        for raw in valid:
            expected = raw.strip()
            self.assertEqual(read_game_slug_mirror(raw), expected, raw)
        invalid = ["", "   ", "LOL", "Lol", "원신", "lol_rank", "lol/rank", "lol?x=1", "lol.lol",
                   "lol lol", "lol<script>", "a_b", "a" * (MAX_GAME_SLUG_LEN + 1),
                   "010-1234-5678", "01012345678", "1588-1234", "4111-1111-1111-1111",
                   None, 123, True, [], {}, ["lol"], {"slug": "lol"}]
        for raw in invalid:
            self.assertIsNone(read_game_slug_mirror(raw), repr(raw))
        # 브리프 지정 정규식 ^[a-z0-9-]+$ 은 하이픈 위치를 제한하지 않는다 — 그대로 허용되고 DB CHECK 도 같은 규칙이다.
        for raw in ("-lol", "lol-", "lol--rank", "---"):
            self.assertEqual(read_game_slug_mirror(raw), raw)
        # 숫자·하이픈만으로 된 전화번호는 정규식을 통과하지만 PII 가드가 거부한다
        self.assertRegex("010-1234-5678", GAME_SLUG_RE)
        self.assertIsNone(read_game_slug_mirror("010-1234-5678"))
        # PII 는 정규식을 통과하지 못한다
        for pii in PII_VARIANTS:
            self.assertIsNone(read_game_slug_mirror(pii), f"PII 가 game_slug 로 통과: {pii!r}")


# ============================================================================ 3. PII 차단 100% 유지
class PiiPreservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.route = read(ROUTE_TS)
        cls.search = read(SEARCH_TS)

    def test_pii_patterns_unchanged_12_kinds(self):
        kinds = [kind for kind, _ in _EXTRACTED]
        self.assertEqual(len(kinds), 12, kinds)
        self.assertEqual(
            kinds,
            ["email", "email_loose", "url_scheme", "url_any_scheme", "url_protocol_relative",
             "url_domain_path", "phone", "phone_kr", "phone_kr_rep", "rrn", "card", "long_id"],
        )

    def test_74_plus_pii_variants_still_blocked(self):
        self.assertGreaterEqual(len(PII_VARIANTS), 74)
        for variant in PII_VARIANTS:
            self.assertTrue(ts_pii_kinds(variant), f"PII 를 잡지 못함: {variant!r}")
            self.assertIsNone(ts_sanitize_query(variant), f"PII 인데 통과: {variant!r}")

    def test_safe_queries_still_pass(self):
        for raw, expected in SAFE_QUERIES:
            self.assertEqual(ts_sanitize_query(raw), expected, raw)

    def test_pii_truncation_order_preserved(self):
        self.assertIsNone(ts_sanitize_query("가" * 80 + " user@example.com"))
        self.assertEqual(len(ts_sanitize_query("가" * 100)), 80)

    def test_route_pii_skip_happens_before_record_search_event(self):
        for token in ("const queryNorm = sanitizeQuery(rawQuery);",
                      'const piiBlocked = rawQuery.trim() !== "" && queryNorm === null;',
                      "const zeroResultQuery = !piiBlocked && queryNorm !== null && results === 0 ? queryNorm : null;",
                      "if (queryNorm === null) {",
                      'storage: "skipped"'):
            self.assertIn(token, self.route)
        # PII 질의는 queryNorm === null → recordSearchEvent 전에 202 skipped 로 끝난다
        self.assertLess(self.route.find("if (queryNorm === null) {"), self.route.find("await recordSearchEvent({"))
        # recordSearchEvent 호출 앞에서만 gameSlug 가 쓰인다(스킵 경로에는 저장 없음)
        skip_block = self.route.split("if (queryNorm === null) {", 1)[1].split("}", 1)[0]
        self.assertNotIn("recordSearchEvent", skip_block)
        self.assertIn("zero_result_query: zeroResultQuery", self.route)
        self.assertIn("pii_blocked: piiBlocked", self.route)


# ============================================================================ 4. Node 22 런타임 하네스
NEXT_SERVER_STUB = """export class NextResponse {
  status: number;
  body: unknown;
  headers: Record<string, string>;
  constructor(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    this.body = body;
    this.status = init?.status ?? 200;
    this.headers = init?.headers ?? {};
  }
  static json(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    return new NextResponse(body, init);
  }
  async json() { return this.body; }
}
"""

ANALYTICS_STUB = """export const calls: Array<Record<string, unknown>> = [];
export async function recordSearchEvent(input: Record<string, unknown>) {
  calls.push(input);
  return { stored: true, storage: "supabase", error_code: null };
}
export function resetCalls() { calls.length = 0; }
"""

SUPABASE_STUB = """interface Row { table: string; row: Record<string, unknown>; }
const g = globalThis as unknown as { __nexa173aInserts?: Row[]; __nexa173aInsertError?: boolean };
export function createClient(_url: string, _key: string, _options?: Record<string, unknown>) {
  return {
    from(table: string) {
      return {
        insert(row: Record<string, unknown>) {
          if (!g.__nexa173aInserts) g.__nexa173aInserts = [];
          g.__nexa173aInserts.push({ table, row });
          return Promise.resolve({ error: g.__nexa173aInsertError ? { message: "boom 503" } : null });
        },
      };
    },
  };
}
"""

ROUTE_HARNESS = r"""
import * as route from "./route.ts";
import { calls, resetCalls } from "./analytics-stub.ts";

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";
function req(body, method = "POST") {
  return new Request("https://nexa.test/api/events/search", {
    method, headers: { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}
async function post(body) {
  resetCalls();
  const r = await route.POST(req(body));
  const json = await r.json();
  return { status: r.status, json, calls: calls.map((c) => ({ ...c })) };
}
const base = { session_id: UUID, query: "실버 팰리스", results: 3, lang: "ko" };

// 1) game_slug 정상 저장
let out = await post({ ...base, game_slug: "lol" });
ok("valid game_slug lol", out.status === 202 && out.json.stored === true && out.calls.length === 1 && out.calls[0].game_slug === "lol", out);
out = await post({ ...base, game_slug: "  silver-palace  " });
ok("trim game_slug", out.calls.length === 1 && out.calls[0].game_slug === "silver-palace", out.calls);
out = await post({ ...base, game_slug: "x".repeat(40) });
ok("40 len game_slug", out.calls.length === 1 && out.calls[0].game_slug === "x".repeat(40), out.calls);

// 2) 미전달 → null (이벤트는 저장)
out = await post({ ...base });
ok("missing game_slug → null", out.status === 202 && out.calls.length === 1 && out.calls[0].game_slug === null, out);
out = await post({ ...base, game_slug: null });
ok("null game_slug", out.calls.length === 1 && out.calls[0].game_slug === null, out);

// 3) 잘못된 game_slug → null 안전 처리(400 아님 · 이벤트는 저장)
const invalidSlugs = ["", "   ", "LOL", "Lol", "원신", "lol_rank", "lol/rank", "lol?x=1", "lol.lol",
  "lol lol", "lol<script>", "a_b", "a".repeat(41), "user@example.com",
  "010-1234-5678", "https://example.com", 123, true, ["lol"], { slug: "lol" }];
for (const bad of invalidSlugs) {
  out = await post({ ...base, game_slug: bad });
  ok("invalid game_slug → null: " + JSON.stringify(bad),
     out.status === 202 && out.json.ok === true && out.calls.length === 1 && out.calls[0].game_slug === null, out);
}

// 4) 0건 검색 + game_slug
out = await post({ session_id: UUID, query: "실버 팰리스", results: 0, lang: "ko", game_slug: "genshin" });
ok("zero results + game_slug", out.status === 202 && out.json.zero_result_query === "실버 팰리스"
   && out.calls.length === 1 && out.calls[0].game_slug === "genshin" && out.calls[0].results === 0, out);

// 5) PII 질의는 game_slug 가 있어도 저장 스킵 · zero_result_query null
const piiList = __PII_JSON__;
for (const pii of piiList) {
  out = await post({ session_id: UUID, query: pii, results: 0, lang: "ko", game_slug: "lol" });
  ok("PII blocked: " + pii,
     out.status === 202 && out.json.pii_blocked === true && out.json.stored === false
     && out.json.storage === "skipped" && out.json.query_norm === null && out.json.zero_result_query === null
     && out.calls.length === 0, out);
}

// 6) 세션 UUID 불량 → 스킵(저장 없음)
out = await post({ ...base, session_id: "not-a-uuid", game_slug: "lol" });
ok("bad session skipped", out.status === 202 && out.json.storage === "skipped" && out.calls.length === 0, out);

// 7) 계약 유지 — invalid_results 400 · missing_query 400 · GET 405 · 큰 본문 413
out = await post({ ...base, results: -5 });
ok("invalid results 400", out.status === 400 && out.json.error === "invalid_results", out);
out = await post({ session_id: UUID, results: 1 });
ok("missing query 400", out.status === 400 && out.json.error === "missing_query", out);
const gr = route.GET();
ok("GET 405", gr.status === 405, gr.status);
const big = await route.POST(req({ ...base, query: "a".repeat(5000) }));
ok("payload too large 413", big.status === 413, big.status);

// 8) 이벤트 입력에 PII 필드가 끼지 않는다(game_slug 외 추가 키 없음)
out = await post({ ...base, game_slug: "tft", email: "a@b.com", user_agent: "UA", ip: "1.2.3.4" });
const keys = Object.keys(out.calls[0] ?? {}).sort().join(",");
ok("no extra PII keys in record input", keys === "game_slug,is_test,lang,query_norm,results,session_id", keys);

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""

ANALYTICS_HARNESS = r"""
process.env.NEXT_PUBLIC_SUPABASE_URL = "https://stub.supabase.test";
process.env.SUPABASE_SERVICE_ROLE_KEY = "stub-service-role-key";

const analytics = await import("./analytics.ts");
const g = globalThis;
function inserted() { return g.__nexa173aInserts ?? []; }
function reset() { g.__nexa173aInserts = []; }
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";

reset();
await analytics.insertSearchEvent({ session_id: UUID, query_norm: "실버 팰리스", results: 3, game_slug: "lol" });
let rows = inserted();
ok("insertSearchEvent game_slug", rows.length === 1 && rows[0].table === "search_events" && rows[0].row.game_slug === "lol", rows);
ok("search row no PII keys", Object.keys(rows[0].row).sort().join(",") === "game_slug,is_test,lang,query_norm,results,session_id", Object.keys(rows[0].row));

reset();
await analytics.insertSearchEvent({ session_id: UUID, query_norm: "원신", results: -1 });
rows = inserted();
ok("insertSearchEvent missing game_slug → null", rows.length === 1 && rows[0].row.game_slug === null, rows);

reset();
const rec = await analytics.recordSearchEvent({ session_id: UUID, query_norm: "tft", results: 0, game_slug: "tft" });
rows = inserted();
ok("recordSearchEvent stored", rec.stored === true && rec.storage === "supabase" && rows[0].row.game_slug === "tft", rec);

reset();
await analytics.insertPageView({ browser_id: UUID, path: "/lol/", device_class: "mobile" });
rows = inserted();
ok("insertPageView device_class", rows.length === 1 && rows[0].table === "page_views" && rows[0].row.device_class === "mobile", rows);
reset();
await analytics.insertPageView({ browser_id: UUID, path: "/lol/" });
rows = inserted();
ok("insertPageView missing device_class → null", rows[0].row.device_class === null, rows);
reset();
await analytics.insertPageView({ browser_id: UUID, path: "/lol/", device_class: "Mozilla/5.0 (iPhone)" });
rows = inserted();
ok("insertPageView raw UA rejected → null", rows[0].row.device_class === null, rows);

// 화이트리스트와 실제 INSERT 키 일치
reset();
await analytics.insertSearchEvent({ session_id: UUID, query_norm: "lol", results: 1 });
ok("search keys == SEARCH_EVENT_COLUMNS", Object.keys(inserted()[0].row).sort().join(",") === [...analytics.SEARCH_EVENT_COLUMNS].filter((c) => c !== "created_at").sort().join(","), Object.keys(inserted()[0].row));
reset();
await analytics.insertPageView({ browser_id: UUID, path: "/lol/", device_class: "unknown" });
ok("pv keys == PAGE_VIEW_COLUMNS", Object.keys(inserted()[0].row).sort().join(",") === [...analytics.PAGE_VIEW_COLUMNS].filter((c) => c !== "created_at").sort().join(","), Object.keys(inserted()[0].row));
ok("DEVICE_CLASSES 4", analytics.DEVICE_CLASSES.join(",") === "mobile,tablet,desktop,unknown", analytics.DEVICE_CLASSES);
ok("normalizeDeviceClass rejects UA/IP", analytics.normalizeDeviceClass("1.2.3.4") === null && analytics.normalizeDeviceClass("desktop") === "desktop");

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""


class NodeRuntimeHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = find_node()

    def _run(self, out: str) -> str:
        self.assertIn("failures=0", out, out[-3000:])
        return out

    def test_route_game_slug_runtime(self):
        node = self.node
        if not node:
            self.skipTest("Node 22 없음")
        route_src = read(ROUTE_TS)
        rewritten = route_src.replace('from "next/server"', 'from "./next-server-stub.ts"')
        rewritten = rewritten.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
        rewritten = rewritten.replace('from "@/lib/search"', 'from "./search.ts"')
        self.assertNotIn('"@/lib/analytics"', rewritten)
        self.assertNotIn('"next/server"', rewritten)
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            (tmp / "route.ts").write_text(rewritten, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "analytics-stub.ts").write_text(ANALYTICS_STUB, encoding="utf-8")
            (tmp / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            harness = ROUTE_HARNESS.replace("__PII_JSON__", json.dumps(PII_VARIANTS, ensure_ascii=False))
            (tmp / "harness.mjs").write_text(harness, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, timeout=180, cwd=str(tmp),
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            self._run(out)
            m = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
            self.assertIsNotNone(m)
            self.assertGreaterEqual(int(m.group(2)), 100)  # 23 invalid + 74+ PII 변형 포함

    def test_analytics_insert_runtime(self):
        node = self.node
        if not node:
            self.skipTest("Node 22 없음")
        analytics_src = read(ANALYTICS_TS)
        rewritten = analytics_src.replace('from "./env"', 'from "./env.ts"')
        rewritten = rewritten.replace('await import("@supabase/supabase-js")', 'await import("./supabase-stub.ts")')
        self.assertNotIn('from "./env"', rewritten)
        self.assertNotIn('"@supabase/supabase-js"', rewritten)
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td)
            (tmp / "analytics.ts").write_text(rewritten, encoding="utf-8")
            (tmp / "env.ts").write_text(read(LIB / "env.ts"), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            (tmp / "supabase-stub.ts").write_text(SUPABASE_STUB, encoding="utf-8")
            (tmp / "harness.mjs").write_text(ANALYTICS_HARNESS, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, timeout=120, cwd=str(tmp),
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            self._run(out)


# ============================================================================ 5. tests/149a 호환
class Compat149ATests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text149a = read(TEST_149A)

    def test_149a_migration_test_allows_006_and_optional_weekly_executive(self):
        self.assertIn("006_analytics_dimensions.sql", self.text149a)
        self.assertIn("analytics_weekly_executive.sql", self.text149a)
        block = re.search(r"def test_primary_migration_lives_under_nextjs_app_only\(self\):(.*?)(?=\n    def |\nclass |\nif __name__)", self.text149a, re.S)
        self.assertIsNotNone(block)
        body = block.group(1)
        # 006 은 필수, analytics_weekly_executive.sql 은 선택(병합 전·후 모두 통과)
        self.assertIn("006_analytics_dimensions.sql", body)
        self.assertIn("optional = {\"nextjs-app/supabase/analytics_weekly_executive.sql\"}", body)
        self.assertNotIn("self.assertEqual(sqls, [", body)

    def test_149a_whitelist_test_reflects_006_columns(self):
        self.assertIn('"game_slug"', self.text149a)
        self.assertIn('"device_class"', self.text149a)

    def test_149a_test_suite_passes(self):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(TEST_149A), "-q"],
            cwd=str(ROOT), capture_output=True, text=True, timeout=180,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout[-2500:] + proc.stderr[-1500:])

    def test_tests_169a_not_touched_and_not_present_in_source(self):
        # PR #306 과 겹칠 수 있는 tests/169a 는 기준 source 에 없다 — 이 작업은 건드리지 않는다.
        # (PR #306 병합 뒤에는 존재할 수 있으므로 존재 여부를 강제하지 않고, 173-A 산출물에도 언급만 한다.)
        doc = read(DOC_173A) if DOC_173A.is_file() else ""
        self.assertIn("tests/169a", doc)
        self.assertIn("PR #306", doc)


# ============================================================================ 6. 문서
class DocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(DOC_173A)

    def test_doc_has_required_tokens(self):
        required = [
            "173-A", "006_analytics_dimensions.sql", "device_class", "game_slug",
            "mobile", "tablet", "desktop", "unknown", "User-Agent", "IP", "pglast",
            "Draft PR", "tests/149a", "analytics_weekly_executive.sql", "tests/169a", "PR #306",
            "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662", "^[a-z0-9-]+$", "40",
            "search_events_game_slug_created_idx", "page_views_device_class_allowed",
            "search_events_game_slug_format", "PII", "analytics_weekly_executive.sql",
            "tsc --noEmit", "null", "recordSearchEvent", "insertSearchEvent", "containsPii",
        ]
        for token in required:
            self.assertIn(token, self.doc, f"문서 토큰 누락: {token}")

    def test_doc_has_no_secret_literals(self):
        patterns = {
            "jwt": r"eyJ[A-Za-z0-9_-]{8,}",
            "pem": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
            "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
        }
        for label, pattern in patterns.items():
            self.assertIsNone(re.search(pattern, self.doc), label)


if __name__ == "__main__":
    unittest.main()
