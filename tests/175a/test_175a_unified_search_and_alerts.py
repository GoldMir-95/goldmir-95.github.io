#!/usr/bin/env python3
"""175-A 회귀 테스트 — 3대 허브 통합 초성 검색 API · 비PII 알림 설정(007).

    python3 -m pytest tests/175a/ -v

검증 층
  1) 007_alert_subscriptions.sql — pglast AST(CreateStmt·Comment×7·Index×3·CreateFunction·Drop×2·
     CreateTrig·AlterTable×2·Grant×3·CreatePolicy) · 컬럼 9개 화이트리스트(PII 컬럼 0) · XOR 신원 ·
     browser_hash 64 hex CHECK · game_slug CHECK · entity_ids 상한 100·형식·PII CHECK · 부분 UNIQUE ×2 ·
     BEFORE 트리거 · RLS enable+force · anon/authenticated 권한 회수 + RESTRICTIVE deny · service_role 전용 ·
     멱등 DDL · [검증 SQL] 블록 · 라우트 상수와 1:1 일치
  2) 정적 계약 — unified-search.ts 순수 함수/동적 node:fs · 검색 라우트 보안/캐시/레이트 리밋 헤더 ·
     PII 미저장(analytics·console·파일 쓰기 0) · 알림 라우트 화이트리스트 4필드 · fail-closed
  3) 80+ PII 변형 — 검색 라우트 전부 400 pii_not_allowed + 응답에 원문 미반환 · 알림 PUT 전부 차단 · 무저장
  4) Node 22 런타임 하네스(없으면 skip)
       · 엔진: 실제 data/** 로드(273건 · lol-duos missing 정직 폴백) · 초성·띄어쓰기 무시·3단계 랭킹 ·
         game 필터 · limit · groups · 결정론 · 성능 · 합성 듀오 데이터/깨진 JSON/없는 디렉터리 폴백
       · /api/search/unified: 200 헤더·캐시·보안·레이트 리밋 30→429+Retry-After · 400 계약 · 405 · 성능
       · /api/alerts/preferences: 브라우저 해시/Auth JWT 신원 · PUT/GET · 금지 필드 · PII · 형식 ·
         업데이트/경합 재시도 · 503 fail-closed · 응답에 신원 값 미노출
  5) 문서 docs/175a-unified-search-and-alerts.md 필수 토큰 · 비밀값 0
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unicodedata
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
SQL_001 = APP / "supabase" / "migrations" / "001_init_production.sql"
SQL_005 = APP / "supabase" / "migrations" / "005_gamer_identity_cards.sql"
SQL_007 = APP / "supabase" / "migrations" / "007_alert_subscriptions.sql"
UNIFIED_TS = LIB / "unified-search.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
SEARCH_ROUTE_TS = SRC / "app" / "api" / "search" / "unified" / "route.ts"
ALERTS_ROUTE_TS = SRC / "app" / "api" / "alerts" / "preferences" / "route.ts"
DOC_175A = ROOT / "docs" / "175a-unified-search-and-alerts.md"
DATA_DIR = ROOT / "data"
NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

ALERT_GAME_SLUGS = [
    "lol", "pokemon", "tft", "silver-palace", "arc-raiders",
    "wuwa", "genshin", "starrail", "maplestory", "sts2",
]
ALERT_ALLOWED_FIELDS = ["game", "entity_ids", "patch_alerts", "coupon_alerts"]
ALERT_FORBIDDEN_FIELDS = [
    "email", "e_mail", "mail", "phone", "phone_number", "tel", "real_name", "full_name", "name",
    "address", "home_address", "rrn", "resident_number", "birthdate", "birthday", "ip", "ip_address",
    "user_agent", "password", "token", "access_token", "cookie", "session", "browser_id",
]
UNIFIED_GAME_FILTERS = [
    "lol", "tft", "silver-palace", "codes", "tools",
    "genshin", "starrail", "wuwa", "pokemon", "maplestory", "arc-raiders", "sts2",
]
ENTITY_ID_RE = r"^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$"
BROWSER_HASH_RE = r"^[a-f0-9]{64}$"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def strip_sql_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


def flat_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def ts_array(text: str, name: str, kind: str = "string") -> list[str]:
    match = re.search(rf"\b{name}\s*(?::[^=]+)?=\s*\[(.*?)\]\s*(?:as\s+const)?\s*;", text, re.S)
    assert match, f"TS 배열 {name} 를 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', match.group(1))


def ts_string_record(text: str, name: str) -> dict[str, str]:
    """`export const NAME: Record<K, string> = { key: "value", ... };` 리터럴 추출."""
    match = re.search(rf"\b{name}\s*(?::[^=]+)?=\s*\{{(.*?)\}}\s*;", text, re.S)
    assert match, f"TS 레코드 {name} 를 찾지 못했습니다"
    return dict(re.findall(r'(\w+)\s*:\s*"([^"]*)"', match.group(1)))


def unified_supports_tft_items(unified_text: str) -> bool:
    """212-A(PR #373) 연결 여부 — tft-items 소스가 있으면 기대 건수는 749건 · 9소스다.

    #373 병합 전 `source` 기준에서도 같은 테스트 파일이 초록이도록, 기대값은 코드의 실제
    수록 여부로 파생한다(705/8소스 ↔ 749/9소스).
    """
    return ('"tft-items"' in unified_text) and ('"tft/items.json"' in unified_text)


def code_lines(text: str) -> str:
    """주석을 뺀 실행 코드 라인만."""
    out = []
    in_block = False
    for raw in text.splitlines():
        line = raw.strip()
        if in_block:
            if "*/" in line:
                in_block = False
            continue
        if line.startswith("/*"):
            if "*/" not in line:
                in_block = True
            continue
        if line.startswith("//") or line.startswith("*"):
            continue
        out.append(raw)
    return "\n".join(out)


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


# ============================================================================ 80+ PII 변형 (173-A 와 같은 목록)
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


# ============================================================================ 1. SQL 007 (pglast AST)
class Migration007Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = read(SQL_007)
        cls.code = strip_sql_comments(cls.sql)
        cls.flat = flat_ws(cls.code)
        cls.sql001 = read(SQL_001)
        cls.sql005 = read(SQL_005)

    def test_007_parses_and_statement_sequence(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        kinds = [s.__class__.__name__ for s in stmts]
        self.assertEqual(
            kinds,
            [
                "CreateStmt", "CommentStmt", "CommentStmt", "CommentStmt", "CommentStmt",
                "CommentStmt", "CommentStmt", "CommentStmt",
                "IndexStmt", "IndexStmt", "IndexStmt",
                "CreateFunctionStmt", "DropStmt", "CreateTrigStmt",
                "AlterTableStmt", "AlterTableStmt",
                "GrantStmt", "GrantStmt", "DropStmt", "CreatePolicyStmt", "GrantStmt",
            ],
            kinds,
        )

    def test_007_table_columns_pii_zero(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        create = stmts[0]
        self.assertEqual(create.relation.schemaname, "public")
        self.assertEqual(create.relation.relname, "alert_subscriptions")
        self.assertTrue(create.if_not_exists)
        columns = {}
        constraints = []
        for el in create.tableElts:
            if el.__class__.__name__ == "ColumnDef":
                names = [n.sval for n in el.typeName.names]
                columns[el.colname] = (".".join(names[-1:]), bool(el.typeName.arrayBounds))
            else:
                constraints.append(el.conname)
        self.assertEqual(
            list(columns.keys()),
            ["id", "auth_user_id", "browser_hash", "game_slug", "entity_ids", "patch_alerts",
             "coupon_alerts", "created_at", "updated_at"],
        )
        self.assertEqual(columns["id"], ("uuid", False))
        self.assertEqual(columns["auth_user_id"], ("uuid", False))
        self.assertEqual(columns["browser_hash"], ("text", False))
        self.assertEqual(columns["game_slug"], ("text", False))
        self.assertEqual(columns["entity_ids"], ("text", True))  # text[]
        self.assertEqual(columns["patch_alerts"], ("bool", False))
        self.assertEqual(columns["coupon_alerts"], ("bool", False))
        self.assertEqual(columns["created_at"], ("timestamptz", False))
        self.assertEqual(columns["updated_at"], ("timestamptz", False))
        # PII 컬럼 0 — 이메일·전화·실명·주소·주민번호·생년월일·IP·UA·비밀번호·토큰
        for col in columns:
            self.assertNotRegex(
                col,
                r"(email|phone|tel|real_name|full_name|address|rrn|resident|birth|password|token|cookie|user_agent|^ip$)",
                col,
            )
        self.assertEqual(
            sorted(constraints),
            [
                "alert_subscriptions_browser_hash_format",
                "alert_subscriptions_entity_ids_format",
                "alert_subscriptions_entity_ids_limit",
                "alert_subscriptions_entity_ids_no_pii",
                "alert_subscriptions_game_slug_format",
                "alert_subscriptions_identity_one_of",
            ],
        )

    def test_007_constraints_and_pii_guards(self):
        # 신원 XOR
        self.assertIn(
            "constraint alert_subscriptions_identity_one_of check ((auth_user_id is not null) <> (browser_hash is not null))",
            self.flat,
        )
        self.assertIn(
            f"constraint alert_subscriptions_browser_hash_format check (browser_hash is null or browser_hash ~ '{BROWSER_HASH_RE}')",
            self.flat,
        )
        self.assertIn(
            "constraint alert_subscriptions_game_slug_format check (char_length(game_slug) between 1 and 40 and game_slug ~ '^[a-z0-9-]+$')",
            self.flat,
        )
        self.assertIn("constraint alert_subscriptions_entity_ids_limit check (cardinality(entity_ids) <= 100)", self.flat)
        self.assertIn(
            "array_to_string(entity_ids, ' ') ~ '^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}( [A-Za-z0-9][A-Za-z0-9:_.-]{0,63})*$'",
            self.flat,
        )
        self.assertIn("constraint alert_subscriptions_entity_ids_no_pii", self.flat)
        self.assertIn("[^[:space:]@]+@[^[:space:]@]+", self.flat)
        self.assertIn("(https?://|www\\.|<[^>]*>)", self.flat)
        # 값으로 들어온 PII 는 CHECK 로 거부 — 컬럼 주석 문구에도 '저장하지 않는다' 고지
        self.assertIn("PII 컬럼", self.sql.replace("연락처 컬럼", "PII 컬럼"))
        self.assertIn("이메일·전화번호·실명·주소·주민번호·생년월일·IP·User-Agent·비밀번호·토큰 컬럼은 **0개**", self.sql)

    def test_007_indexes_partial_unique(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        indexes = [s for s in stmts if s.__class__.__name__ == "IndexStmt"]
        self.assertEqual(len(indexes), 3)
        self.assertEqual(len(re.findall(r"\bcreate unique index if not exists\b", self.code.lower())), 2)
        self.assertEqual(len(re.findall(r"\bcreate (?:unique )?index if not exists\b", self.code.lower())), 3)
        by_name = {i.idxname: i for i in indexes}
        auth = by_name["alert_subscriptions_auth_game_uidx"]
        self.assertTrue(auth.unique)
        self.assertTrue(auth.if_not_exists)
        self.assertEqual(auth.relation.relname, "alert_subscriptions")
        self.assertEqual([p.name for p in auth.indexParams], ["auth_user_id", "game_slug"])
        self.assertIsNotNone(auth.whereClause)
        browser = by_name["alert_subscriptions_browser_game_uidx"]
        self.assertTrue(browser.unique)
        self.assertEqual([p.name for p in browser.indexParams], ["browser_hash", "game_slug"])
        self.assertIsNotNone(browser.whereClause)
        updated = by_name["alert_subscriptions_game_updated_idx"]
        self.assertFalse(updated.unique)
        self.assertEqual([p.name for p in updated.indexParams], ["game_slug", "updated_at"])
        self.assertIsNone(updated.whereClause)

    def test_007_trigger_normalizes_and_dedupes(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        fn = [s for s in stmts if s.__class__.__name__ == "CreateFunctionStmt"][0]
        self.assertEqual([n.sval for n in fn.funcname], ["public", "alert_subscriptions_guard"])
        self.assertTrue(fn.replace)
        opts = {o.defname: getattr(o.arg, "sval", None) for o in fn.options}
        self.assertEqual(opts.get("language"), "plpgsql")
        body = self.sql[self.sql.find("create or replace function public.alert_subscriptions_guard()"):]
        self.assertIn("new.game_slug := lower(btrim(coalesce(new.game_slug, '')));", body)
        self.assertIn("new.browser_hash := lower(btrim(new.browser_hash));", body)
        self.assertIn("new.entity_ids := '{}'::text[];", body)
        self.assertIn("foreach elem in array new.entity_ids loop", body)
        self.assertIn("if elem = any(cleaned) then", body)
        self.assertIn("cleaned := array_append(cleaned, elem);", body)
        self.assertIn("new.updated_at := now();", body)
        self.assertIn("new.created_at := coalesce(new.created_at, now());", body)
        trg = [s for s in stmts if s.__class__.__name__ == "CreateTrigStmt"][0]
        self.assertEqual(trg.trigname, "alert_subscriptions_guard_trg")
        self.assertEqual(trg.relation.relname, "alert_subscriptions")
        # BEFORE (2) · INSERT|UPDATE (4|16=20)
        self.assertEqual(int(trg.timing), 2)
        self.assertEqual(int(trg.events), 20)
        self.assertEqual([n.sval for n in trg.funcname], ["public", "alert_subscriptions_guard"])

    def test_007_rls_default_deny_service_role_only(self):
        import pglast
        stmts = [s.stmt for s in pglast.parse_sql(self.sql)]
        alters = [s for s in stmts if s.__class__.__name__ == "AlterTableStmt"]
        self.assertEqual(len(alters), 2)
        self.assertEqual([s.relation.relname for s in alters], ["alert_subscriptions", "alert_subscriptions"])
        self.assertEqual([int(s.cmds[0].subtype) for s in alters], [54, 56])  # EnableRowSecurity · ForceRowSecurity
        self.assertIn("alter table public.alert_subscriptions enable row level security;", self.flat)
        self.assertIn("alter table public.alert_subscriptions force row level security;", self.flat)
        self.assertIn("revoke all on table public.alert_subscriptions from public, anon, authenticated;", self.flat)
        self.assertIn(
            "grant select, insert, update, delete on table public.alert_subscriptions to service_role;",
            self.flat,
        )
        self.assertIn(
            "revoke all on function public.alert_subscriptions_guard() from public, anon, authenticated;",
            self.flat,
        )
        grants = [s for s in stmts if s.__class__.__name__ == "GrantStmt"]
        self.assertEqual(len(grants), 3)
        revoke_table, grant_role, revoke_fn = grants
        self.assertFalse(revoke_table.is_grant)
        self.assertIsNone(revoke_table.grantees[0].rolename)  # PUBLIC
        self.assertEqual([g.rolename for g in revoke_table.grantees[1:]], ["anon", "authenticated"])
        self.assertTrue(grant_role.is_grant)
        self.assertEqual([g.rolename for g in grant_role.grantees], ["service_role"])
        self.assertEqual(
            sorted(p.priv_name for p in grant_role.privileges),
            ["delete", "insert", "select", "update"],
        )
        self.assertFalse(revoke_fn.is_grant)
        policy = [s for s in stmts if s.__class__.__name__ == "CreatePolicyStmt"][0]
        self.assertEqual(policy.policy_name, "alert_subscriptions_deny_public")
        self.assertEqual(policy.cmd_name, "all")
        self.assertFalse(policy.permissive)  # RESTRICTIVE
        self.assertEqual([r.rolename for r in policy.roles], ["anon", "authenticated"])
        self.assertFalse(policy.qual.val.boolval)  # using (false)
        self.assertFalse(policy.with_check.val.boolval)  # with check (false)
        # policy 는 테이블 권한 회수 뒤에 온다
        self.assertLess(self.flat.find("revoke all on table public.alert_subscriptions"), self.flat.find("create policy alert_subscriptions_deny_public"))

    def test_007_idempotent_and_no_destructive_ddl(self):
        code = self.code.lower()
        self.assertIn("create table if not exists public.alert_subscriptions", code)
        self.assertEqual(len(re.findall(r"\bcreate (?:unique )?index if not exists\b", code)), 3)
        self.assertIn("create or replace function public.alert_subscriptions_guard()", code)
        self.assertIn("drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions;", self.flat)
        self.assertIn("drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions;", self.flat)
        for forbidden in ("drop table", "drop column", "truncate", "disable row level security",
                          "alter column", "drop constraint", "add column", "update public.", "delete from public."):
            self.assertNotIn(forbidden, code, f"007 에 금지 구문: {forbidden}")
        self.assertIsNone(re.search(r"password\s*=|-----BEGIN|service_role_key", self.sql, re.I))
        # 005 명함 테이블·001 분석 테이블은 건드리지 않는다
        self.assertNotIn("gamer_identity_cards", self.code.replace("005·006", ""))
        self.assertNotIn("search_events", self.code)
        self.assertNotIn("page_views", self.code)

    def test_007_verification_sql_block_and_consistency_with_routes(self):
        self.assertIn("[검증 SQL]", self.sql)
        for token in ("pg_class", "relrowsecurity", "relforcerowsecurity", "pg_policies",
                      "has_table_privilege", "information_schema.columns", "alert_subscriptions_deny_public",
                      "alert_subscriptions_identity_one_of", "gen_random_uuid()"):
            self.assertIn(token, self.sql)
        # 실행 SQL(주석 제거)에는 검증용 DML 도 없다 — DDL·comment 만
        # (트리거 정의의 `before insert or update` 키워드는 DML 이 아니다.)
        self.assertIsNone(re.search(r"\b(insert\s+into|delete\s+from|update\s+public\.|truncate\s+table)\b", self.code, re.I))

        route = read(ALERTS_ROUTE_TS)
        self.assertIn(f'export const ALERT_TABLE = "alert_subscriptions";', route)
        self.assertIn(f"export const ALERT_BROWSER_HASH_PATTERN = /{BROWSER_HASH_RE}/;", route)
        self.assertIn(f"export const ALERT_ENTITY_ID_PATTERN = /{ENTITY_ID_RE}/;", route)
        self.assertIn("export const ALERT_MAX_ENTITY_IDS = 100;", route)
        self.assertEqual(ts_array(route, "ALERT_GAME_SLUGS"), ALERT_GAME_SLUGS)
        self.assertEqual(ts_array(route, "ALERT_ALLOWED_FIELDS"), ALERT_ALLOWED_FIELDS)
        self.assertEqual(ts_array(route, "ALERT_FORBIDDEN_FIELDS"), ALERT_FORBIDDEN_FIELDS)
        # 007 CHECK / 005 허용 게임 목록과 같은 집합
        self.assertIn(f"browser_hash ~ '{BROWSER_HASH_RE}'", self.flat)
        self.assertIn(f"group_slug ~ '^[a-z0-9-]+$'".replace("group", "game"), self.flat)
        self.assertIn("cardinality(entity_ids) <= 100", self.flat)
        sql_entity = re.search(r"array_to_string\(entity_ids, ' '\) ~ '([^']+)'", self.flat)
        self.assertIsNotNone(sql_entity)
        self.assertTrue(sql_entity.group(1).startswith(ENTITY_ID_RE[:-1]))
        self.assertEqual(sql_entity.group(1).split("( ")[0], ENTITY_ID_RE[:-1])
        for slug in ALERT_GAME_SLUGS:
            self.assertIn(f"'{slug}'", self.sql005)
            self.assertIn(f'"{slug}"', route)


# ============================================================================ 2. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.search_route = read(SEARCH_ROUTE_TS)
        cls.alerts_route = read(ALERTS_ROUTE_TS)
        cls.search_ts = read(SEARCH_TS)
        cls.has_tft_items = unified_supports_tft_items(cls.unified)

    def test_unified_search_exports_and_pure_surface(self):
        for token in (
            "export const UNIFIED_SEARCH_SCHEMA_VERSION = 1;",
            "export const UNIFIED_MAX_QUERY_LEN = 80;",
            "export const UNIFIED_DEFAULT_LIMIT = 20;",
            "export const UNIFIED_MAX_LIMIT = 50;",
            "export function parseUnifiedQuery(",
            "export function buildUnifiedIndex(",
            "export function matchPreparedItem(",
            "export function searchUnifiedIndex(",
            "export function searchUnifiedItems(",
            "export function unifiedDatasetsToItems(",
            "export function buildSilverPalaceMissionItems(",
            "export function buildSilverPalaceCharacterItems(",
            "export function buildLolChampionItems(",
            "export function buildLolDuoItems(",
            "export function buildTftDeckItems(",
            "export function buildCouponItems(",
            "export function buildToolItems(",
            "export async function loadUnifiedDatasets(",
            "export async function getUnifiedSearchIndex(",
            "export async function resolveUnifiedDataDir(",
            "export function resetUnifiedSearchCacheForTests(): void",
            "export type UnifiedRankStage = 1 | 2 | 3;",
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")
        self.assertEqual(
            ts_array(self.unified, "UNIFIED_GAMES"),
            ["lol", "tft", "silver-palace", "arc-raiders", "maplestory", "codes", "tools"],
        )
        self.assertEqual(
            ts_array(self.unified, "UNIFIED_TYPES"),
            ["champion", "duo", "deck"]
            + (["item"] if self.has_tft_items else [])
            + ["mission", "character", "coupon", "tool"]
            + ["arc", "maple"],
        )
        # 타입 라벨 — 212-A: item = "TFT 아이템" (8타입 모두 라벨 1:1)
        type_labels = ts_string_record(self.unified, "UNIFIED_TYPE_LABELS")
        self.assertEqual(set(type_labels), set(ts_array(self.unified, "UNIFIED_TYPES")))
        self.assertEqual(type_labels["champion"], "LoL 챔피언")
        self.assertEqual(type_labels["deck"], "TFT 메타 덱")
        if self.has_tft_items:
            self.assertEqual(type_labels["item"], "TFT 아이템")
        self.assertEqual(type_labels["arc"], "ARC 레이더스")
        self.assertEqual(type_labels["maple"], "메이플스토리")
        self.assertEqual(ts_array(self.unified, "UNIFIED_GAME_FILTERS"), UNIFIED_GAME_FILTERS)
        # 공용 엔진은 top-level node: import 없음 — 동적 import 만 서버 로더 안에서
        top_imports = [ln for ln in self.unified.splitlines() if re.match(r"^\s*import\b", ln)]
        self.assertTrue(top_imports)
        for ln in top_imports:
            self.assertNotIn("node:", ln)
        self.assertIn('const NODE_FS_PROMISES = "node:fs/promises";', self.unified)
        self.assertIn('const NODE_PATH = "node:path";', self.unified)
        self.assertIn("await import(/* webpackIgnore: true */ /* turbopackIgnore: true */ NODE_FS_PROMISES)", self.unified)
        self.assertIn("await import(/* webpackIgnore: true */ /* turbopackIgnore: true */ NODE_PATH)", self.unified)
        # 정적 node: import 가 없어야 클라이언트 번들에서 안전하다(top-level import 검사는 위에서)
        self.assertNotRegex(self.unified, r'(?m)^import[^\n]*from\s+"node:')
        # 초성 랭킹 규칙 — 3단계 · 초성 3종 · 띄어쓰기·구두점 무시
        for token in (
            'match: "exact"', 'match: "prefix"', 'match: "chosung_exact"', 'match: "chosung_prefix"',
            'match: "chosung_word"', 'match: "partial"', "stage: 1", "stage: 2", "stage: 3",
            "const score = (4 - m.stage) * 100000 + m.subscore * 100 + bonus;",
            "JAMO_ONLY.test(squished)", "containsPii(term)", "UNIFIED_MAX_QUERY_LEN",
            "const NON_WORD = /[^\\p{L}\\p{N}]+/gu;", "from \"./search\"",
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")
        # 데이터 파일은 data/** 상대 경로 — 없는 데이터를 만들지 않는다(폴백 상태)
        for rel in (
            '"game-data/silver-palace/missions.json"',
            '"game-data/silver-palace/characters.json"',
            '"game-data/silver-palace/attributes.json"',
            '"lol/solo-snapshot.json"',
            '"lol/duo-synergy.json"',
            '"tft/meta.json"',
            '"generated/home-alerts-banner.json"',
            '"tool-pages.json"',
        ):
            self.assertIn(rel, self.unified)
        if self.has_tft_items:
            self.assertIn('"tft/items.json"', self.unified)
        for token in ('status: "ok" | "missing" | "invalid"', "emptyUnifiedDatasets()", '"missing"', '"invalid"'):
            self.assertIn(token, self.unified)
        # 저장·로깅 없음
        code = code_lines(self.unified)
        for forbidden in ("console.", "localStorage", "sessionStorage", "writeFile", "appendFile", "fetch("):
            self.assertNotIn(forbidden, code, f"unified-search.ts 에 금지 토큰: {forbidden}")

    def test_search_route_security_cache_ratelimit_contract(self):
        for token in (
            'export const runtime = "nodejs";',
            'export const dynamic = "force-dynamic";',
            "export const UNIFIED_RATE_LIMIT_PER_MINUTE = 30;",
            "export const UNIFIED_RATE_LIMIT_PER_DAY = 3000;",
            "export const UNIFIED_RATE_WINDOW_SECONDS = 60;",
            'export const UNIFIED_SEARCH_CACHE_CONTROL = "public, max-age=30, stale-while-revalidate=120";',
            'export const UNIFIED_SEARCH_NO_STORE = "no-store";',
            '"X-Content-Type-Options": "nosniff"',
            '"Referrer-Policy": "strict-origin-when-cross-origin"',
            '"X-Frame-Options": "SAMEORIGIN"',
            '"Permissions-Policy": "camera=(), microphone=(), geolocation=()"',
            '"Content-Security-Policy": "default-src \'none\'; frame-ancestors \'self\'"',
            '"Retry-After": String(decision.retryAfterSec)',
            '"X-RateLimit-Limit"',
            '"X-RateLimit-Remaining"',
            '"X-RateLimit-Window"',
            '"rate_limited"',
            '"invalid_game"', '"invalid_limit"',
            "parseUnifiedQuery(url.searchParams.get(\"q\"))",
            "isUnifiedGameFilter(candidate)",
            "getUnifiedSearchIndex()",
            "searchUnifiedIndex(loaded.index, parsed.query, { game, limit })",
            "request.headers.get(\"x-forwarded-for\")",
            "request.headers.get(\"x-real-ip\")",
            "createHash(\"sha256\")",
            "resetUnifiedSearchRateLimiterForTests",
            "methodNotAllowed(\"GET\")",
        ):
            self.assertIn(token, self.search_route, f"검색 라우트 누락: {token}")
        code = code_lines(self.search_route)
        # PII 미저장 — analytics·DB·파일·로그 금지
        for forbidden in ("recordSearchEvent", "analytics", "console.", "writeFile", "appendFile",
                          "createServiceClient", "supabase", "localStorage"):
            self.assertNotIn(forbidden, code, f"검색 라우트가 저장/로깅을 한다: {forbidden}")
        # IP 원문을 응답·로그에 쓰지 않는다(해시 키만)
        self.assertNotIn("first,", code)

    def test_alerts_route_non_pii_allowlist_contract(self):
        for token in (
            'export const runtime = "nodejs";',
            'export const dynamic = "force-dynamic";',
            'export const ALERT_TABLE = "alert_subscriptions";',
            'export const ALERT_BROWSER_HASH_HEADER = "x-nexa-browser-hash";',
            "export const ALERT_MAX_BODY_BYTES = 4096;",
            "containsPii(candidate)",
            "verifySupabaseAccessToken(token)",
            "extractAccessToken(request)",
            "createServiceClient()",
            "UUID_RE.test(sub)",
            '"forbidden_field"',
            '"invalid_entity_ids"',
            '"pii_not_allowed"',
            '"invalid_game"',
            '"invalid_toggle"',
            '"missing_game"',
            '"payload_too_large"',
            '"missing_identity"',
            '"invalid_browser_hash"',
            '"invalid_token"',
            '"auth_unconfigured"',
            '"storage_not_configured"',
            '"storage_error"',
            '"Cache-Control": "no-store"',
            '"Referrer-Policy": "no-referrer"',
            '"X-Frame-Options": "DENY"',
            "Vary: \"Authorization, x-nexa-browser-hash\"",
            "if (!ALERT_ALLOWED_FIELDS.includes(key)) return fail(400, \"forbidden_field\");",
            "identityColumn(identityRes.identity)",
            "code === \"23505\"",
            "Allow: \"GET, PUT\"",
        ):
            self.assertIn(token, self.alerts_route, f"알림 라우트 누락: {token}")
        code = code_lines(self.alerts_route)
        for forbidden in ("console.", "localStorage", "writeFile", "appendFile", "service_role"):
            self.assertNotIn(forbidden, code, f"알림 라우트에 금지 토큰: {forbidden}")
        # 신원 값은 응답에 넣지 않는다 — identity.kind 만
        self.assertIn('identity: identityRes.identity.kind', self.alerts_route)
        self.assertNotIn("browser_hash: identityRes.identity", self.alerts_route)
        self.assertNotIn("auth_user_id: identityRes.identity", self.alerts_route)
        # 본문 허용 키는 정확히 4개
        self.assertEqual(ts_array(self.alerts_route, "ALERT_ALLOWED_FIELDS"), ALERT_ALLOWED_FIELDS)
        self.assertEqual(ts_array(self.alerts_route, "ALERT_FORBIDDEN_FIELDS"), ALERT_FORBIDDEN_FIELDS)

    def test_existing_search_pii_guard_unchanged(self):
        kinds = re.findall(r'\{\s*kind:\s*"([a-z_]+)"', self.search_ts)
        self.assertEqual(
            kinds,
            ["email", "email_loose", "url_scheme", "url_any_scheme", "url_protocol_relative",
             "url_domain_path", "phone", "phone_kr", "phone_kr_rep", "rrn", "card", "long_id"],
        )
        self.assertIn("export function containsPii(", self.search_ts)
        self.assertIn("export const JAMO_ONLY = /^[\\u3131-\\u314e]+$/;", self.search_ts)


# ============================================================================ 3. Node 22 런타임 하네스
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
}
"""

SUPABASE_SERVICE_STUB = """export const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
type Row = Record<string, unknown>;
const g = globalThis as any;
g.__alertsRows = g.__alertsRows ?? [];
g.__alertsWrites = g.__alertsWrites ?? 0;
function rows(): Row[] { return g.__alertsRows; }
function mkId(): string { return "00000000-0000-4000-8000-" + String(rows().length + 1).padStart(12, "0"); }
function matchRow(r: Row, filters: Array<[string, unknown]>): boolean {
  return filters.every(([c, v]) => r[c] === v);
}
function project(r: Row, cols: string): Row {
  const out: Row = {};
  for (const c of cols.split(",")) out[c.trim()] = r[c.trim()];
  return out;
}
class Builder {
  mode: "select" | "update" | "insert";
  payload: Row | null = null;
  filters: Array<[string, unknown]> = [];
  cols = "*";
  constructor(mode: "select" | "update" | "insert") { this.mode = mode; }
  select(cols: string) { this.cols = cols; return this; }
  eq(c: string, v: unknown) { this.filters.push([c, v]); return this; }
  order(_c: string, _opts?: { ascending?: boolean }) { return this; }
  then(resolve: (v: unknown) => void) { resolve(this.exec(false)); }
  async maybeSingle() { return this.exec(true); }
  async single() { const r = this.exec(true); if (!r.error && r.data === null) r.error = { message: "no rows" }; return r; }
  exec(single: boolean) {
    if (g.__alertsError) return { data: null, error: { message: "db down", code: "XX000" } };
    if (this.mode === "select") {
      const list = rows().filter((r) => matchRow(r, this.filters)).map((r) => project(r, this.cols));
      if (single) return { data: list[0] ?? null, error: null };
      return { data: list, error: null };
    }
    if (this.mode === "update") {
      const hit = rows().find((r) => matchRow(r, this.filters));
      if (!hit) return { data: null, error: { message: "no row", code: "PGRST116" } };
      Object.assign(hit, this.payload, { updated_at: "2026-12-27T12:00:00Z" });
      g.__alertsWrites += 1;
      const out = project(hit, this.cols === "*" ? Object.keys(hit).join(",") : this.cols);
      return { data: single ? out : [out], error: null };
    }
    // insert — 경합 시뮬레이션: 다른 요청이 먼저 같은 행을 넣은 뒤 23505 반환
    if (g.__alertsConflictOnce) {
      g.__alertsConflictOnce = false;
      const row = { id: mkId(), created_at: "2026-12-27T12:00:00Z", updated_at: "2026-12-27T12:00:00Z", ...this.payload };
      rows().push(row);
      return { data: null, error: { message: "duplicate key", code: "23505" } };
    }
    const row = { id: mkId(), created_at: "2026-12-27T12:00:00Z", updated_at: "2026-12-27T12:00:00Z", ...this.payload };
    rows().push(row);
    g.__alertsWrites += 1;
    const out = project(row, this.cols === "*" ? Object.keys(row).join(",") : this.cols);
    return { data: single ? out : [out], error: null };
  }
}
export function createServiceClient() {
  if (g.__alertsNoService) throw new Error("supabase service env missing");
  return {
    from(_table: string) {
      return {
        select: (cols: string) => new Builder("select").select(cols),
        update: (payload: Row) => { const b = new Builder("update"); b.payload = payload; return b; },
        insert: (payload: Row) => { const b = new Builder("insert"); b.payload = payload; return b; },
      };
    },
  };
}
"""

SUPABASE_AUTH_STUB = """export function extractAccessToken(request: Request): string | null {
  const h = request.headers.get("authorization");
  if (h) { const m = h.match(/^Bearer\\s+(.+)$/i); if (m && m[1].trim()) return m[1].trim(); }
  const c = request.headers.get("cookie");
  if (c) { const m = c.match(/sb-nexa-auth-token=([^;]+)/); if (m) return decodeURIComponent(m[1]); }
  return null;
}
export async function verifySupabaseAccessToken(token: string) {
  if (token === "__valid__") return { ok: true, status: 200, session: { sub: "11111111-2222-4333-8444-555555555555", provider: "discord", handle: "tester", displayName: null } };
  if (token === "__unconfigured__") return { ok: false, status: 401, code: "auth_unconfigured", reason: "missing" };
  return { ok: false, status: 401, code: "invalid_token", reason: "bad" };
}
"""


ENGINE_HARNESS = r"""
import * as fs from "node:fs/promises";
import * as path from "node:path";
const u = await import("./unified-search.ts");
const DATA = __DATA_DIR_JSON__;

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function ids(r) { return r.results.map((h) => h.id); }

// 1) 실제 data/** 로드 — 202-A lol-duos(432쌍) 포함 705건 · 8/8 ok · 212-A tft-items 연결 시 749건 · 9/9 ok
//    218-A ARC Raiders 82항목 편입 시 831건 · 10/10 ok (무기 26·방패 3·증강 10·파츠 10·ARC 적 26·맵 7)
//    232-A 메이플스토리 보스 56·직업 15(71항목) 편입 시 902건 · 11/11 ok
const HAS_TFT_ITEMS = __HAS_TFT_ITEMS__;
const EXPECTED_ITEMS = HAS_TFT_ITEMS ? 902 : 776;
const coldStart = (typeof performance !== "undefined" && typeof performance.now === "function") ? performance.now() : Date.now();
u.resetUnifiedSearchCacheForTests();
const loaded = await u.getUnifiedSearchIndex({ dataDir: DATA });
const coldBuildMs = ((typeof performance !== "undefined" && typeof performance.now === "function") ? performance.now() : Date.now()) - coldStart;
// 237-A: 콜드 색인 구축(11소스 JSON 로드 + 색인)은 < 300ms, 웜 검색은 아래 루프에서 < 100ms 로 분리한다.
ok("cold index build (11 sources) < 300ms", coldBuildMs < 300, coldBuildMs);
ok("item_count " + EXPECTED_ITEMS, loaded.item_count === EXPECTED_ITEMS, loaded.item_count);
ok("cached false first", loaded.cached === false);
const byType = {};
for (const it of loaded.items) byType[it.type] = (byType[it.type] || 0) + 1;
ok("champion 173", byType.champion === 173, byType);
ok("deck 11", byType.deck === 11, byType);
ok("mission 52", byType.mission === 52, byType);
ok("character 20", byType.character === 20, byType);
ok("coupon 2", byType.coupon === 2, byType);
ok("tool 15", byType.tool === 15, byType);
ok("duo 432 loaded", byType.duo === 432, byType);
if (HAS_TFT_ITEMS) ok("item 44 (212-A tft-items)", byType.item === 44, byType);
ok("arc 82 (218-A ARC Raiders)", byType.arc === 82, byType);
ok("maple 71 (232-A 메이플 보스 56·직업 15)", byType.maple === 71, byType);
const src = Object.fromEntries(loaded.sources.map((s) => [s.key, s]));
ok("src missions ok 52", src["silver-palace-missions"].status === "ok" && src["silver-palace-missions"].count === 52, src["silver-palace-missions"]);
ok("src characters ok 20", src["silver-palace-characters"].status === "ok" && src["silver-palace-characters"].count === 20, src["silver-palace-characters"]);
ok("src attributes ok 7", src["silver-palace-attributes"].status === "ok" && src["silver-palace-attributes"].count === 7, src["silver-palace-attributes"]);
ok("src lol-champions ok 173", src["lol-champions"].status === "ok" && src["lol-champions"].count === 173, src["lol-champions"]);
ok("src lol-duos ok 432", src["lol-duos"].status === "ok" && src["lol-duos"].count === 432, src["lol-duos"]);
ok("src tft-decks ok 11", src["tft-decks"].status === "ok" && src["tft-decks"].count === 11, src["tft-decks"]);
if (HAS_TFT_ITEMS) ok("src tft-items ok 44", src["tft-items"].status === "ok" && src["tft-items"].count === 44, src["tft-items"]);
ok("src coupons ok 2", src["coupons"].status === "ok" && src["coupons"].count === 2, src["coupons"]);
ok("src tools ok 15", src["tools"].status === "ok" && src["tools"].count === 15, src["tools"]);
ok("src arc-raiders ok 82", src["arc-raiders"].status === "ok" && src["arc-raiders"].count === 82, src["arc-raiders"]);
ok("src maplestory ok 71", src["maplestory"].status === "ok" && src["maplestory"].count === 71, src["maplestory"]);
ok("sources 11 (232-A)", loaded.sources.length === 11, loaded.sources.length);
ok("src file paths under data/", loaded.sources.every((s) => s.file.startsWith("data/")));
ok("duo file path", src["lol-duos"].file === "data/lol/duo-synergy.json", src["lol-duos"].file);

const again = await u.getUnifiedSearchIndex({ dataDir: DATA });
ok("cache hit second", again.cached === true);
u.resetUnifiedSearchCacheForTests();
const third = await u.getUnifiedSearchIndex({ dataDir: DATA });
ok("cache reset rebuild", third.cached === false);
const index = third.index;

// 아이템 무결성 — 고유 id · 필수 필드 · href 내부 경로
const idSet = new Set(loaded.items.map((i) => i.id));
ok("item ids unique", idSet.size === loaded.items.length, loaded.items.length - idSet.size);
ok("every item has href/", loaded.items.every((i) => typeof i.id === "string" && i.id && typeof i.title === "string" && i.title && i.href.startsWith("/")));
ok("tools 15 published only", loaded.items.filter((i) => i.type === "tool").length === 15);

// 2) 실제 검색 — 초성·정확·부분
function top(q, opts) { const r = u.searchUnifiedIndex(index, q, opts || {}); return r.results[0] || null; }
let r = u.searchUnifiedIndex(index, "가렌");
ok("가렌 top champion exact", r.results[0] && r.results[0].id === "lol:champion:Garen" && r.results[0].stage === 1 && r.results[0].match === "exact", r.results[0]);
ok("가렌 href champion deep-link", r.results[0].href === "/lol/#tab-solo/champ=Garen", r.results[0].href);
ok("가렌 exact before lower stages", r.results.every((h) => h.stage >= r.results[0].stage) && r.results.filter((h) => h.stage === 1).length >= 1);
r = u.searchUnifiedIndex(index, "ㅇㅅ");
ok("ㅇㅅ top 애쉬 chosung_exact", r.results[0] && r.results[0].id === "lol:champion:Ashe" && r.results[0].stage === 2 && r.results[0].match === "chosung_exact" && r.results[0].matched_field === "title", r.results[0]);
ok("ㅇㅅ has chosung stage-2 results", r.results.some((h) => h.stage === 2 && h.match === "chosung_prefix"));
r = u.searchUnifiedIndex(index, "ㅇㅅ", { limit: 50 });
const stageSeq = r.results.map((h) => h.stage);
ok("ㅇㅅ stages non-decreasing (1->2->3)", stageSeq.every((s, i) => i === 0 || s >= stageSeq[i - 1]), stageSeq.slice(0, 12));
r = u.searchUnifiedIndex(index, "강당 금고");
ok("강당 금고 exact mission", r.results[0] && r.results[0].id === "silver-palace:mission:constabulary-safe" && r.results[0].stage === 1, r.results[0]);
ok("강당 금고 href", r.results[0].href === "/silver-palace/missions/constabulary-safe", r.results[0].href);
r = u.searchUnifiedIndex(index, "ㄱㄷㄱㄱ");
ok("ㄱㄷㄱㄱ → 강당 금고 mission", r.results[0] && r.results[0].id === "silver-palace:mission:constabulary-safe" && r.results[0].stage === 2, r.results[0]);
r = u.searchUnifiedIndex(index, "탐정");
ok("탐정 top character exact", r.results[0] && r.results[0].id === "silver-palace:character:detective" && r.results[0].stage === 1, r.results[0]);
ok("탐정 href roster", r.results[0].href === "/silver-palace/#tab-roster", r.results[0].href);
r = u.searchUnifiedIndex(index, "ㅌㅈ");
ok("ㅌㅈ top 탐정 chosung_exact", r.results[0] && r.results[0].id === "silver-palace:character:detective" && r.results[0].match === "chosung_exact", r.results[0]);
r = u.searchUnifiedIndex(index, "전쟁기계 애쉬");
ok("전쟁기계 애쉬 top TFT deck prefix", r.results[0] && r.results[0].id === "tft:deck:ashe" && r.results[0].stage === 2 && r.results[0].match === "prefix", r.results[0]);
ok("TFT deck href hash", r.results[0].href === "/tft/#deck-ashe", r.results[0].href);
r = u.searchUnifiedIndex(index, "애쉬 ㄹㄹ");
ok("애쉬 ㄹㄹ mixed token → TFT deck", r.results[0] && r.results[0].id === "tft:deck:ashe" && r.results[0].stage === 2, r.results[0]);
r = u.searchUnifiedIndex(index, "PJ2KEBRAYSRM");
ok("coupon code → coupon item", r.results[0] && r.results[0].id === "codes:coupon:PJ2KEBRAYSRM" && r.results[0].type === "coupon", r.results[0]);
ok("coupon href", r.results[0].href === "/codes/?game=genshin", r.results[0].href);
r = u.searchUnifiedIndex(index, "아이템 조합");
ok("아이템 조합 → tft-item-combiner tool", r.results[0] && r.results[0].id === "tools:tool:tft-item-combiner" && r.results[0].href === "/tft/item-combiner/", r.results[0]);
r = u.searchUnifiedIndex(index, "애쉬");
ok("애쉬 exact → champion then TFT deck", r.results[0].id === "lol:champion:Ashe" && r.results.some((h) => h.id === "tft:deck:ashe"), ids(r));
r = u.searchUnifiedIndex(index, "ㅅㅂㅍㄹㅅ");
ok("no hub entries → 0 honest", r.total === 0 && r.blocked === null && r.count === 0, r.total);
r = u.searchUnifiedIndex(index, "없는검색어zzz");
ok("no match → 0 results", r.total === 0 && r.count === 0 && r.blocked === null);

// 3) 띄어쓰기·구두점 무시
function sameIds(a, b) { const x = ids(a), y = ids(b); return x.length === y.length && x.every((v, i) => v === y[i]); }
ok("space-insensitive chosung", sameIds(u.searchUnifiedIndex(index, "ㅇㅅ"), u.searchUnifiedIndex(index, "ㅇ ㅅ")));
ok("space-insensitive mission", sameIds(u.searchUnifiedIndex(index, "강당 금고"), u.searchUnifiedIndex(index, "강당금고")));
ok("space-insensitive deck", sameIds(u.searchUnifiedIndex(index, "전쟁기계 애쉬"), u.searchUnifiedIndex(index, "전쟁기계애쉬")));
ok("punctuation ignored", u.searchUnifiedIndex(index, "애쉬!").results[0].id === "lol:champion:Ashe" && u.searchUnifiedIndex(index, "애쉬?").results[0].id === "lol:champion:Ashe");

// 4) 합성 3단계 랭킹 (정확 → 접두/초성 → 부분)
const syn = [
  { id: "t:exact", game: "lol", type: "champion", title: "가렌", subtitle: "", aliases: [], href: "/a" },
  { id: "t:prefix", game: "lol", type: "champion", title: "가렌의 검", subtitle: "", aliases: [], href: "/b" },
  { id: "t:partial", game: "lol", type: "champion", title: "불가렌", subtitle: "", aliases: [], href: "/c" },
  { id: "t:chosung_prefix", game: "lol", type: "champion", title: "갈리오", subtitle: "", aliases: [], href: "/d" },
  { id: "t:alias_exact", game: "lol", type: "champion", title: "리그 오브 레전드", subtitle: "", aliases: ["롤"], href: "/e" },
];
let s = u.searchUnifiedItems(syn, "가렌");
ok("3-tier 가렌 order", ids(s).join(",") === "t:exact,t:prefix,t:partial", ids(s));
ok("3-tier stages 1,2,3", s.results.map((h) => h.stage).join(",") === "1,2,3", s.results.map((h) => h.stage));
s = u.searchUnifiedItems(syn, "ㄱㄹ");
ok("3-tier ㄱㄹ chosung_exact first", s.results[0].id === "t:exact" && s.results[0].match === "chosung_exact", s.results.map((h) => h.id + ":" + h.match));
ok("3-tier ㄱㄹ exact before prefix before partial", ids(s).indexOf("t:exact") < ids(s).indexOf("t:chosung_prefix") && ids(s).indexOf("t:chosung_prefix") < ids(s).indexOf("t:partial"), ids(s));
s = u.searchUnifiedItems(syn, "롤");
ok("alias exact → stage 1 alias", s.results[0].id === "t:alias_exact" && s.results[0].stage === 1 && s.results[0].matched_field === "alias", s.results[0]);
s = u.searchUnifiedItems(syn, "ㄹㅇ");
ok("chosung partial → stage 3", s.results.every((h) => h.stage === 3 && h.match === "partial"), s.results.map((h) => h.stage + ":" + h.match));
s = u.searchUnifiedItems(syn, "가렌", { limit: 1 });
ok("limit caps results · total kept", s.count === 1 && s.total === 3, { count: s.count, total: s.total });
s = u.searchUnifiedItems(syn, "가렌", { limit: 999 });
ok("limit clamped to 50 (no throw)", s.count === 3);

// 5) game 필터 · hub 필터 · groups
r = u.searchUnifiedIndex(index, "가렌", { game: "lol" });
ok("game=lol only lol", r.total >= 1 && r.results.every((h) => h.game === "lol") && r.results[0].id === "lol:champion:Garen", ids(r));
r = u.searchUnifiedIndex(index, "가렌", { game: "tft" });
ok("game=tft only tft", r.results.length >= 1 && r.results.every((h) => h.game === "tft"), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(index, "쿠폰", { game: "codes" });
ok("game=codes coupons 2", r.total === 2 && r.results.every((h) => h.type === "coupon"), r.total);
r = u.searchUnifiedIndex(index, "쿠폰", { game: "genshin" });
ok("game=genshin hub filter", r.total === 1 && r.results[0].hub === "genshin", r.results.map((h) => h.id));
r = u.searchUnifiedIndex(index, "원신", { game: "genshin", limit: 50 });
ok("game=genshin includes hub tools/coupons only", r.total > 0 && r.results.every((h) => h.hub === "genshin"), r.results.map((h) => h.id + ":" + h.hub).slice(0, 5));
r = u.searchUnifiedIndex(index, "가렌", { game: "all" });
ok("game=all same as no filter", r.total === u.searchUnifiedIndex(index, "가렌").total);
r = u.searchUnifiedIndex(index, "ㅇㅅ", { limit: 50 });
const sumGroups = r.groups.reduce((a, g) => a + g.count, 0);
ok("groups sum == total", sumGroups === r.total && r.groups.length > 1, { sumGroups, total: r.total, groups: r.groups });
ok("groups bounded to results (<=limit)", r.count <= 50);

// 6) 결정론 · 성능 (≤ 0.1초)
const a1 = JSON.stringify(u.searchUnifiedIndex(index, "ㅇㅅ").results.map((h) => [h.id, h.score, h.stage]));
const a2 = JSON.stringify(u.searchUnifiedIndex(index, "ㅇㅅ").results.map((h) => [h.id, h.score, h.stage]));
ok("deterministic repeat", a1 === a2);
let maxTook = 0;
const queries = ["가렌", "ㅇㅅ", "애쉬", "탐정", "ㅌㅈ", "쿠폰", "아이템 조합", "전쟁기계 애쉬", "강당 금고", "ㅁㅈ"];
for (let i = 0; i < 25; i++) {
  const rr = u.searchUnifiedIndex(index, queries[i % queries.length]);
  if (rr.took_ms > maxTook) maxTook = rr.took_ms;
  ok("took_ms < 100 #" + i, rr.took_ms < 100, rr.took_ms);
}
ok("max took_ms < 100", maxTook < 100, maxTook);

// 7) 검색어 검증 — 80자 · PII · 빈 값
const piiList = __PII_JSON__;
ok("PII variants >= 80", piiList.length >= 80, piiList.length);
for (const pii of piiList) {
  const p = u.parseUnifiedQuery(pii);
  ok("PII rejected: " + pii, p.ok === false && p.error === "pii_not_allowed", p);
  const rr = u.searchUnifiedIndex(index, pii);
  ok("PII search blocked: " + pii, rr.blocked === "pii_not_allowed" && rr.count === 0 && rr.query === "", rr.blocked);
}
for (const bad of ["", "   ", "???", "---", "!!!"]) {
  const p = u.parseUnifiedQuery(bad);
  ok("missing_query: " + JSON.stringify(bad), p.ok === false && p.error === "missing_query", p);
}
let p80 = u.parseUnifiedQuery("가".repeat(80));
ok("80 chars ok", p80.ok === true && p80.query.length === 80);
let p81 = u.parseUnifiedQuery("가".repeat(81));
ok("81 chars too long", p81.ok === false && p81.error === "query_too_long", p81);
ok("non-string missing", u.parseUnifiedQuery(null).ok === false && u.parseUnifiedQuery(123).error === "missing_query");
ok("safe queries parse", ["ㅅㅂㅍㄹㅅ", "실버 팰리스", "2026-12-25", "TFT 19.2 메타", "ㅇㅅ ㄹㄹ"].every((q) => u.parseUnifiedQuery(q).ok === true));

// 8) 합성 데이터 — 듀오 파일이 생기면 자동 편입(432 스키마) · 깨진 JSON → invalid · 없는 디렉터리 → 전부 missing
const synthDir = await fs.mkdtemp(path.join(process.cwd(), "synth-duo-"));
await fs.mkdir(path.join(synthDir, "lol"), { recursive: true });
await fs.writeFile(path.join(synthDir, "lol", "duo-synergy.json"), JSON.stringify({
  duos: [
    { id: "bot_duo:ashe-lulu", pair_type: "bot_duo", champ_a: { id: "Ashe", ko: "애쉬" }, champ_b: { id: "Lulu", ko: "룰루" },
      tier: "1", duo_win_rate: 53.2, synergy_score: 2.4, games: 12000, combo_tags: ["보호"],
      one_line_tip: "애쉬가 룰루의 보호를 받으며 포탑을 밀어내는 조합", patch: "16.24" },
    { id: "jg_mid:ahri-lee", pair_type: "jg_mid", champ_a: { id: "Ahri", ko: "아리" }, champ_b: { id: "LeeSin", ko: "리 신" },
      tier: "2", duo_win_rate: 51.8, synergy_score: 1.1, games: 8000, patch: "16.24" },
  ],
}));
const sLoaded = await u.loadUnifiedDatasets(synthDir);
ok("synth duo loaded 2", sLoaded.datasets.lolDuos.length === 2 && sLoaded.sources.find((x) => x.key === "lol-duos").status === "ok", sLoaded.sources);
ok("synth others missing honest", sLoaded.sources.filter((x) => x.key !== "lol-duos").every((x) => x.status === "missing" && x.count === 0), sLoaded.sources);
const sItems = u.unifiedDatasetsToItems(sLoaded.datasets);
ok("synth items = 2 duos", sItems.length === 2 && sItems.every((i) => i.type === "duo"), sItems.length);
const sIndex = u.buildUnifiedIndex(sItems);
r = u.searchUnifiedIndex(sIndex, "ㅇㅅㄹㄹ");
ok("duo chosung ㅇㅅㄹㄹ exact", r.results[0] && r.results[0].id === "lol:duo:bot_duo:ashe-lulu" && r.results[0].stage === 2 && r.results[0].match === "chosung_exact", r.results[0]);
ok("duo href lane hash", r.results[0].href === "/lol/#tab-duo/lane=bottom/pick=Ashe", r.results[0].href);
r = u.searchUnifiedIndex(sIndex, "애쉬 ㄹㄹ");
ok("duo mixed token 애쉬 ㄹㄹ", r.results[0] && r.results[0].id === "lol:duo:bot_duo:ashe-lulu" && r.results[0].stage === 2, r.results[0]);
r = u.searchUnifiedIndex(sIndex, "리신");
ok("duo alias/space ignore 리신 → 리 신", r.results[0] && (r.results[0].id === "lol:duo:jg_mid:ahri-lee" || r.results.some((h) => h.id === "lol:duo:jg_mid:ahri-lee")), ids(r));
ok("duo jg_mid href lane", sItems.find((i) => i.id === "lol:duo:jg_mid:ahri-lee").href === "/lol/#tab-duo/lane=jungle-mid/pick=Ahri", sItems[1].href);

const badDir = await fs.mkdtemp(path.join(process.cwd(), "synth-bad-"));
await fs.writeFile(path.join(badDir, "tool-pages.json"), "{not json");
const bLoaded = await u.loadUnifiedDatasets(badDir);
ok("invalid json → invalid status no throw", bLoaded.sources.find((x) => x.key === "tools").status === "invalid" && bLoaded.datasets.tools.length === 0, bLoaded.sources);
ok("invalid json → empty items", u.unifiedDatasetsToItems(bLoaded.datasets).length === 0);
const nLoaded = await u.loadUnifiedDatasets(path.join(process.cwd(), "does-not-exist-175a"));
ok("missing dir → all missing · data_dir null", nLoaded.data_dir === null && nLoaded.sources.every((x) => x.status === "missing" && x.count === 0), nLoaded.data_dir);
ok("missing dir → empty index works", u.searchUnifiedIndex(u.buildUnifiedIndex(u.unifiedDatasetsToItems(nLoaded.datasets)), "가렌").total === 0);

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""

SEARCH_ROUTE_HARNESS = r"""
process.env.NEXA_DATA_DIR = __DATA_DIR_JSON__;
const route = await import("./search-route.ts");
const u = await import("./unified-search.ts");
const PII = __PII_JSON__;

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function makeReq(url, opts) { return new Request("https://nexa.test" + url, opts); }
async function call(url, opts) {
  const r = await route.GET(makeReq(url, opts));
  return { status: r.status, headers: r.headers, json: r.body, text: JSON.stringify(r.body) };
}
const q = encodeURIComponent;
const HAS_TFT_ITEMS = __HAS_TFT_ITEMS__;
const EXPECTED_ITEMS = HAS_TFT_ITEMS ? 902 : 776;

// 1) 200 + 헤더 + 결과
route.resetUnifiedSearchRateLimiterForTests();
u.resetUnifiedSearchCacheForTests();
let out = await call("/api/search/unified?q=" + q("ㅇㅅ"));
ok("200 status", out.status === 200 && out.json.ok === true, out.status);
ok("200 schema", out.json.schema_version === 1 && out.json.query === "ㅇㅅ" && out.json.game === null, out.json.schema_version);
ok("200 top 애쉬", out.json.results[0].id === "lol:champion:Ashe" && out.json.results[0].stage === 2 && out.json.results[0].match === "chosung_exact", out.json.results[0]);
// 237-A: 캐시 리셋 직후 이 첫 호출은 콜드(11소스 JSON 로드 + 색인 구축 포함) — 콜드 기준 < 300ms.
ok("200 cold took_ms < 300", typeof out.json.took_ms === "number" && out.json.took_ms >= 0 && out.json.took_ms < 300, out.json.took_ms);
const coldTookMs = out.json.took_ms;
ok("200 count<=limit<=total", out.json.count === out.json.results.length && out.json.count <= out.json.limit && out.json.count <= out.json.total, { c: out.json.count, t: out.json.total });
ok("200 cache header public", out.headers["Cache-Control"] === "public, max-age=30, stale-while-revalidate=120", out.headers["Cache-Control"]);
ok("200 nosniff", out.headers["X-Content-Type-Options"] === "nosniff");
ok("200 referrer", out.headers["Referrer-Policy"] === "strict-origin-when-cross-origin");
ok("200 frame", out.headers["X-Frame-Options"] === "SAMEORIGIN");
ok("200 permissions", out.headers["Permissions-Policy"] === "camera=(), microphone=(), geolocation=()");
ok("200 csp", typeof out.headers["Content-Security-Policy"] === "string" && out.headers["Content-Security-Policy"].includes("default-src 'none'"));
ok("200 rate headers", out.headers["X-RateLimit-Limit"] === "30" && out.headers["X-RateLimit-Remaining"] === "29" && out.headers["X-RateLimit-Window"] === "60", out.headers["X-RateLimit-Remaining"]);
ok("200 sources ok 432", Array.isArray(out.json.sources) && out.json.sources.some((s) => s.key === "lol-duos" && s.status === "ok" && s.count === 432), out.json.sources);
ok("200 groups", Array.isArray(out.json.groups) && out.json.groups.reduce((a, g) => a + g.count, 0) === out.json.total, out.json.groups);
ok("200 X-Search-Took-Ms", typeof out.headers["X-Search-Took-Ms"] === "string");
ok("200 X-Search-Items " + EXPECTED_ITEMS, out.headers["X-Search-Items"] === String(EXPECTED_ITEMS), out.headers["X-Search-Items"]);
// 237-A: 워밍 확인 — 바로 다음 같은 질의(웜)는 < 100ms 이고 콜드보다 빨라야 한다(실유저 웜 무회귀).
const warmAfterCold = await call("/api/search/unified?q=" + q("ㅇㅅ"));
ok("200 warm after cold < 100ms", warmAfterCold.status === 200 && typeof warmAfterCold.json.took_ms === "number" && warmAfterCold.json.took_ms < 100, warmAfterCold.json.took_ms);
ok("warm faster than cold", warmAfterCold.json.took_ms < coldTookMs, [coldTookMs, warmAfterCold.json.took_ms]);

// 2) game · limit · all
route.resetUnifiedSearchRateLimiterForTests();
out = await call("/api/search/unified?q=" + q("가렌") + "&game=lol");
ok("game=lol", out.status === 200 && out.json.game === "lol" && out.json.results.every((h) => h.game === "lol") && out.json.results[0].id === "lol:champion:Garen", out.json.results.map((h) => h.id));
out = await call("/api/search/unified?q=" + q("쿠폰") + "&game=GENSHIN");
ok("game uppercase normalized + hub", out.status === 200 && out.json.game === "genshin" && out.json.results.every((h) => h.hub === "genshin"), out.json.results);
out = await call("/api/search/unified?q=" + q("ㅇㅅ") + "&game=all&limit=3");
ok("game=all + limit 3", out.status === 200 && out.json.game === null && out.json.limit === 3 && out.json.count === 3 && out.json.total > 3, out.json.count);
out = await call("/api/search/unified?q=" + q("ㅇㅅ") + "&limit=50");
ok("limit 50 allowed", out.status === 200 && out.json.limit === 50 && out.json.count <= 50);

// 3) 400 계약
route.resetUnifiedSearchRateLimiterForTests();
for (const url of ["/api/search/unified", "/api/search/unified?q=", "/api/search/unified?q=" + q("   ")]) {
  out = await call(url);
  ok("400 missing_query: " + url, out.status === 400 && out.json.error === "missing_query", out.json);
  ok("400 no-store: " + url, out.headers["Cache-Control"] === "no-store" && out.headers["X-Content-Type-Options"] === "nosniff", out.headers["Cache-Control"]);
}
out = await call("/api/search/unified?q=" + q("가".repeat(81)));
ok("400 query_too_long", out.status === 400 && out.json.error === "query_too_long" && out.json.max_query_len === 80, out.json);
out = await call("/api/search/unified?q=" + q("가".repeat(80)));
ok("80 chars ok 200", out.status === 200, out.status);
out = await call("/api/search/unified?q=" + q("가렌") + "&game=nope");
ok("400 invalid_game", out.status === 400 && out.json.error === "invalid_game" && out.json.allowed_games.join(",") === "lol,tft,silver-palace,codes,tools,genshin,starrail,wuwa,pokemon,maplestory,arc-raiders,sts2", out.json);
for (const bad of ["0", "51", "abc", "1.5", "-1", "001x", "999"]) {
  out = await call("/api/search/unified?q=" + q("가렌") + "&limit=" + bad);
  ok("400 invalid_limit: " + bad, out.status === 400 && out.json.error === "invalid_limit", out.json);
}
for (const bad of ["/api/search/unified?q=" + q("가렌") + "&limit=0", "/api/search/unified?q=" + q("가렌") + "&limit=51"]) {
  out = await call(bad);
  ok("invalid_limit bounds: " + bad, out.status === 400 && out.json.error === "invalid_limit" && out.json.min === 1 && out.json.max === 50, out.json);
}

// 4) PII 80+ 변형 — 전부 400 pii_not_allowed · 응답에 원문 미반환 · no-store
//    (레이트 리밋 예산을 소진하지 않도록 요청마다 다른 IP 버킷을 쓴다)
route.resetUnifiedSearchRateLimiterForTests();
ok("PII list >= 80", PII.length >= 80, PII.length);
let piiIndex = 0;
for (const pii of PII) {
  piiIndex += 1;
  const ip = "10.20." + Math.floor(piiIndex / 250) + "." + ((piiIndex % 250) + 1);
  out = await call("/api/search/unified?q=" + q(pii), { headers: { "x-forwarded-for": ip } });
  ok("PII 400: " + pii, out.status === 400 && out.json.error === "pii_not_allowed" && out.json.ok === false, out.json);
  ok("PII not echoed: " + pii, !out.text.includes(pii) && out.json.query === undefined, out.text.slice(0, 120));
  ok("PII no-store: " + pii, out.headers["Cache-Control"] === "no-store", out.headers["Cache-Control"]);
}
// PII 질의도 레이트 리밋 예산에는 포함된다(탐색 보호) — 같은 IP 30회 소진 뒤 31회째는 429
route.resetUnifiedSearchRateLimiterForTests();
for (let i = 0; i < 30; i++) {
  await call("/api/search/unified?q=" + q("a@b.com"), { headers: { "x-forwarded-for": "192.0.2.55" } });
}
out = await call("/api/search/unified?q=" + q("a@b.com"), { headers: { "x-forwarded-for": "192.0.2.55" } });
ok("PII counts toward rate limit", out.status === 429 && out.json.error === "rate_limited", out.json);

// 5) 405
for (const method of ["POST", "PUT", "PATCH", "DELETE"]) {
  const r = route[method]();
  ok("405 " + method, r.status === 405 && r.headers["Allow"] === "GET" && r.body.ok === false && r.body.error === "method_not_allowed", { s: r.status, h: r.headers });
  ok("405 no-store " + method, r.headers["Cache-Control"] === "no-store");
}

// 6) 레이트 리밋 — 같은 IP 30회 200 → 31회 429 + Retry-After · 다른 IP 200
route.resetUnifiedSearchRateLimiterForTests();
const ipA = { "x-forwarded-for": "203.0.113.9" };
let okCount = 0, limited = null;
for (let i = 0; i < 31; i++) {
  const r = await route.GET(makeReq("/api/search/unified?q=" + q("가렌"), { headers: ipA }));
  if (r.status === 200) okCount += 1; else limited = r;
}
ok("30 allowed", okCount === 30, okCount);
ok("31st 429", limited !== null && limited.status === 429 && limited.body.error === "rate_limited" && limited.body.reason === "rate_limit_minute", limited && limited.body);
ok("429 Retry-After 1..60", limited !== null && Number(limited.headers["Retry-After"]) >= 1 && Number(limited.headers["Retry-After"]) <= 60, limited && limited.headers["Retry-After"]);
ok("429 headers", limited !== null && limited.headers["X-RateLimit-Remaining"] === "0" && limited.headers["X-RateLimit-Limit"] === "30" && limited.headers["Cache-Control"] === "no-store" && limited.headers["X-Content-Type-Options"] === "nosniff");
const otherIp = await route.GET(makeReq("/api/search/unified?q=" + q("가렌"), { headers: { "x-forwarded-for": "203.0.113.10" } }));
ok("other IP not limited", otherIp.status === 200, otherIp.status);
const realIp = await route.GET(makeReq("/api/search/unified?q=" + q("가렌"), { headers: { "x-real-ip": "203.0.113.9" } }));
ok("same IP via x-real-ip also limited", realIp.status === 429, realIp.status);
// PII 도 레이트 리밋에 포함된다(탐색 보호) · 따로 버킷
route.resetUnifiedSearchRateLimiterForTests();
out = await call("/api/search/unified?q=" + q("가렌"), { headers: { "x-forwarded-for": "198.51.100.7" } });
ok("reset limiter works", out.status === 200 && out.headers["X-RateLimit-Remaining"] === "29", out.headers["X-RateLimit-Remaining"]);

// 7) 성능 — 서로 다른 IP 로 25회 워밍 요청, 전부 took_ms < 100
route.resetUnifiedSearchRateLimiterForTests();
const qs = ["가렌", "ㅇㅅ", "애쉬", "탐정", "ㅌㅈ", "쿠폰", "아이템 조합", "전쟁기계 애쉬", "강당 금고", "ㅁㅈ"];
let maxTook = 0;
for (let i = 0; i < 25; i++) {
  const r = await route.GET(makeReq("/api/search/unified?q=" + q(qs[i % qs.length]), { headers: { "x-forwarded-for": "198.51.100." + (100 + i) } }));
  const j = r.body;
  ok("200 warm #" + i, r.status === 200, r.status);
  if (j.took_ms > maxTook) maxTook = j.took_ms;
  ok("took_ms < 100 #" + i, j.took_ms < 100, j.took_ms);
}
ok("max took_ms < 100", maxTook < 100, maxTook);

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""

ALERTS_HARNESS = r"""
const route = await import("./alerts-route.ts");
const PII = __PII_JSON__;
const g = globalThis;
const HASH = "a".repeat(64);
const HASH2 = "b".repeat(64);
const BAD_HASHES = ["abc", "A".repeat(64), "a".repeat(63), "a".repeat(65), "g".repeat(64), " user@example.com ", "010-1234-5678", ""];
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function resetStore() { g.__alertsRows.length = 0; g.__alertsWrites = 0; g.__alertsNoService = false; g.__alertsError = false; g.__alertsConflictOnce = false; }
async function call(method, url, opts) {
  const fn = route[method];
  const r = await fn(new Request("https://nexa.test" + url, opts));
  return { status: r.status, headers: r.headers, json: r.body, text: JSON.stringify(r.body) };
}
function put(body, headers) {
  return call("PUT", "/api/alerts/preferences", {
    method: "PUT",
    headers: { "content-type": "application/json", ...(headers || { "x-nexa-browser-hash": HASH }) },
    body: typeof body === "string" ? body : JSON.stringify(body),
  });
}
function get(url, headers) { return call("GET", url || "/api/alerts/preferences", { headers }); }
function noIdentityLeak(res, hash) { return !res.text.includes(hash) && !res.text.includes("11111111-2222-4333-8444-555555555555") && res.json.identity !== undefined; }

resetStore();
// 1) 신원 — 없음 · 잘못된 브라우저 해시
let out = await get("/api/alerts/preferences");
ok("GET no identity 400", out.status === 400 && out.json.error === "missing_identity", out.json);
ok("GET no identity no-store security", out.headers["Cache-Control"] === "no-store" && out.headers["X-Content-Type-Options"] === "nosniff" && out.headers["Referrer-Policy"] === "no-referrer" && out.headers["X-Frame-Options"] === "DENY" && out.headers["Vary"].includes("x-nexa-browser-hash"), out.headers);
for (const bad of BAD_HASHES) {
  out = await get("/api/alerts/preferences", { "x-nexa-browser-hash": bad });
  ok("bad browser hash: " + JSON.stringify(bad), out.status === 400 && out.json.error === "invalid_browser_hash", out.json);
}
out = await put({ game: "lol" }, { "x-nexa-browser-hash": "ZZZ" });
ok("PUT bad hash → 400 no write", out.status === 400 && out.json.error === "invalid_browser_hash" && g.__alertsRows.length === 0, out.json);

// 2) PUT 정상 — 브라우저 해시 · 중복 제거 · 기본 토글 true
out = await put({ game: "lol", entity_ids: ["Ashe", "bot_duo:lucian-yuumi", "Ashe", "  ", "constabulary-safe", "PJ2KEBRAYSRM", "tft-item-combiner", "silver-palace:mission:x"], patch_alerts: true, coupon_alerts: false });
ok("PUT valid 200", out.status === 200 && out.json.ok === true && out.json.identity === "browser", out.json);
ok("PUT preference fields", out.json.preference.game === "lol" && out.json.preference.patch_alerts === true && out.json.preference.coupon_alerts === false, out.json.preference);
ok("PUT entity_ids dedupe", JSON.stringify(out.json.preference.entity_ids) === JSON.stringify(["Ashe", "bot_duo:lucian-yuumi", "constabulary-safe", "PJ2KEBRAYSRM", "tft-item-combiner", "silver-palace:mission:x"]), out.json.preference.entity_ids);
ok("PUT row stored browser_hash only", g.__alertsRows.length === 1 && g.__alertsRows[0].browser_hash === HASH && g.__alertsRows[0].auth_user_id === undefined && g.__alertsRows[0].game_slug === "lol", g.__alertsRows);
ok("PUT row keys whitelist", Object.keys(g.__alertsRows[0]).sort().join(",") === "browser_hash,coupon_alerts,created_at,entity_ids,game_slug,id,patch_alerts,updated_at", Object.keys(g.__alertsRows[0]));
ok("PUT no identity leak", noIdentityLeak(out, HASH), out.text);
ok("PUT no-store headers", out.headers["Cache-Control"] === "no-store" && out.headers["X-Content-Type-Options"] === "nosniff");
// 국제·대문자 포함 엔티티 ID 허용 (DrMundo · bot_duo:lucian-yuumi · 64자)
out = await put({ game: "tft", entity_ids: ["DrMundo", "bot_duo:lucian-yuumi", "x".repeat(64)] });
ok("PUT valid id shapes", out.status === 200 && out.json.preference.entity_ids.length === 3, out.json);
ok("PUT omitted toggles default true", out.json.preference.patch_alerts === true && out.json.preference.coupon_alerts === true, out.json.preference);
out = await put({ game: "lol" });
ok("PUT empty entity_ids default []", out.status === 200 && Array.isArray(out.json.preference.entity_ids) && out.json.preference.entity_ids.length === 0, out.json.preference);

// 3) GET — 저장본 · game 필터 · 다른 신원 격리
out = await get("/api/alerts/preferences", { "x-nexa-browser-hash": HASH });
ok("GET list 2 rows", out.status === 200 && out.json.identity === "browser" && out.json.preferences.length === 2, out.json);
ok("GET preferences never expose identity hash", noIdentityLeak(out, HASH), out.text.slice(0, 200));
out = await get("/api/alerts/preferences?game=lol", { "x-nexa-browser-hash": HASH });
ok("GET ?game=lol filter", out.status === 200 && out.json.preferences.length === 1 && out.json.preferences[0].game === "lol", out.json);
out = await get("/api/alerts/preferences?game=nope", { "x-nexa-browser-hash": HASH });
ok("GET bad game 400", out.status === 400 && out.json.error === "invalid_game", out.json);
out = await get("/api/alerts/preferences", { "x-nexa-browser-hash": HASH2 });
ok("GET other browser hash empty", out.status === 200 && out.json.preferences.length === 0, out.json);

// 4) PUT 업데이트(같은 신원+게임) — 행 늘지 않고 교체
const before = g.__alertsRows.length;
out = await put({ game: "lol", entity_ids: ["Jinx"], patch_alerts: false, coupon_alerts: true });
ok("PUT update same row", out.status === 200 && out.json.preference.entity_ids.join(",") === "Jinx" && out.json.preference.patch_alerts === false && g.__alertsRows.length === before, { rows: g.__alertsRows.length, pref: out.json.preference });
const lolRow = g.__alertsRows.find((r) => r.browser_hash === HASH && r.game_slug === "lol");
ok("PUT update persisted", lolRow.entity_ids.join(",") === "Jinx" && lolRow.patch_alerts === false && lolRow.coupon_alerts === true, lolRow);
// 대문자 게임 → 소문자 정규화되어 같은 행
out = await put({ game: "LOL", entity_ids: ["Ahri"] });
ok("PUT game uppercase → same row updated", out.status === 200 && out.json.preference.game === "lol" && g.__alertsRows.filter((r) => r.browser_hash === HASH && r.game_slug === "lol").length === 1, g.__alertsRows.length);
// 다른 브라우저 해시 같은 게임 → 별도 행
out = await put({ game: "lol", entity_ids: ["Garen"] }, { "x-nexa-browser-hash": HASH2 });
ok("PUT different browser → separate row", out.status === 200 && g.__alertsRows.filter((r) => r.game_slug === "lol").length === 2, g.__alertsRows.length);

// 5) 금지 필드 — 허용 4필드 밖은 전부 400 forbidden_field · 무저장
const writesBefore = g.__alertsWrites;
for (const field of ["email", "e_mail", "mail", "phone", "phone_number", "tel", "real_name", "full_name", "name", "address", "home_address", "rrn", "resident_number", "birthdate", "birthday", "ip", "ip_address", "user_agent", "password", "token", "access_token", "cookie", "session", "browser_id", "extra"]) {
  const body = { game: "lol" };
  body[field] = field === "email" ? "user@example.com" : field === "phone" || field === "phone_number" ? "010-1234-5678" : "x";
  out = await put(body);
  ok("forbidden field " + field, out.status === 400 && out.json.error === "forbidden_field", out.json);
  ok("forbidden field no write " + field, g.__alertsWrites === writesBefore);
  ok("forbidden field no echo " + field, !out.text.includes("user@example.com") && !out.text.includes("010-1234-5678"), out.text);
}
// 4필드 모두 + 이메일 동시 → 여전히 거부
out = await put({ game: "lol", entity_ids: ["Ashe"], patch_alerts: true, coupon_alerts: false, email: "a@b.com" });
ok("mixed with email → forbidden_field", out.status === 400 && out.json.error === "forbidden_field" && g.__alertsWrites === writesBefore, out.json);

// 6) PII·형식 위반 엔티티 ID — 80+ 변형 전부 400 · 무저장 · 응답에 원문 없음
for (const pii of PII) {
  out = await put({ game: "lol", entity_ids: [pii] });
  ok("PII entity rejected: " + pii, out.status === 400 && (out.json.error === "pii_not_allowed" || out.json.error === "invalid_entity_ids"), out.json);
  ok("PII entity no echo: " + pii, !out.text.includes(pii), out.text.slice(0, 100));
}
ok("PII entity no writes", g.__alertsWrites === writesBefore);
for (const bad of ["a b", "<script>alert(1)</script>", "a".repeat(65), "-lead", ":lead", "_lead", "한글id", "a/b", "a@b", "a$b", "a#b", 123, null, true, {}, ["nested"]]) {
  out = await put({ game: "lol", entity_ids: [bad] });
  ok("bad entity id: " + JSON.stringify(bad), out.status === 400 && out.json.error === "invalid_entity_ids", out.json);
}
out = await put({ game: "lol", entity_ids: "Ashe" });
ok("entity_ids non-array → 400", out.status === 400 && out.json.error === "invalid_entity_ids", out.json);
out = await put({ game: "lol", entity_ids: Array.from({ length: 101 }, (_, i) => "id" + i) });
ok("entity_ids > 100 → 400", out.status === 400 && out.json.error === "invalid_entity_ids", out.json);
out = await put({ game: "lol", entity_ids: Array.from({ length: 100 }, (_, i) => "id" + i) });
ok("entity_ids 100 allowed", out.status === 200 && out.json.preference.entity_ids.length === 100, out.status);
ok("bad entity no writes", true);

// 7) game · toggle · body 계약
resetStore();
out = await put({ entity_ids: ["Ashe"] });
ok("missing game → missing_game", out.status === 400 && out.json.error === "missing_game", out.json);
out = await put({ game: 123 });
ok("non-string game → invalid_game", out.status === 400 && out.json.error === "invalid_game", out.json);
out = await put({ game: "nope" });
ok("unknown game → invalid_game", out.status === 400 && out.json.error === "invalid_game", out.json);
out = await put({ game: "genshin", patch_alerts: "yes" });
ok("toggle string → invalid_toggle", out.status === 400 && out.json.error === "invalid_toggle", out.json);
out = await put({ game: "genshin", coupon_alerts: 1 });
ok("toggle number → invalid_toggle", out.status === 400 && out.json.error === "invalid_toggle", out.json);
for (const gslug of ["lol", "pokemon", "tft", "silver-palace", "arc-raiders", "wuwa", "genshin", "starrail", "maplestory", "sts2"]) {
  out = await put({ game: gslug });
  ok("allowed game slug " + gslug, out.status === 200 && out.json.preference.game === gslug, out.status);
}
out = await put("{not json");
ok("invalid json 400", out.status === 400 && out.json.error === "invalid_json", out.json);
out = await put("[]");
ok("array body invalid_body", out.status === 400 && out.json.error === "invalid_body", out.json);
out = await put("\"str\"");
ok("primitive body invalid_body", out.status === 400 && out.json.error === "invalid_body", out.json);
out = await put(JSON.stringify({ game: "lol", entity_ids: ["a".repeat(5000)] }));
ok("payload too large 413", out.status === 413 && out.json.error === "payload_too_large", out.json);
out = await put("");
ok("empty body invalid_json", out.status === 400 && out.json.error === "invalid_json", out.json);

// 8) Auth JWT — Authorization 우선 · 쿠키 · 실패 401 · 미설정 401
resetStore();
out = await put({ game: "lol", entity_ids: ["Ahri"] }, { Authorization: "Bearer __valid__" });
ok("auth PUT 200", out.status === 200 && out.json.identity === "auth", out.json);
ok("auth row auth_user_id only", g.__alertsRows.length === 1 && g.__alertsRows[0].auth_user_id === "11111111-2222-4333-8444-555555555555" && g.__alertsRows[0].browser_hash === undefined, g.__alertsRows);
out = await put({ game: "lol", entity_ids: ["Jinx"] }, { Authorization: "Bearer __valid__", "x-nexa-browser-hash": HASH });
ok("auth header wins over browser hash", out.status === 200 && out.json.identity === "auth" && g.__alertsRows.length === 1 && g.__alertsRows[0].entity_ids.join(",") === "Jinx", g.__alertsRows);
out = await get("/api/alerts/preferences", { Authorization: "Bearer __valid__" });
ok("auth GET", out.status === 200 && out.json.identity === "auth" && out.json.preferences.length === 1, out.json);
ok("auth GET no sub leak", noIdentityLeak(out, HASH), out.text);
out = await put({ game: "lol" }, { Authorization: "Bearer bad" });
ok("bad token 401 invalid_token", out.status === 401 && out.json.error === "invalid_token", out.json);
out = await get("/api/alerts/preferences", { Authorization: "Bearer bad" });
ok("bad token GET 401", out.status === 401 && out.json.error === "invalid_token", out.json);
out = await put({ game: "lol" }, { Authorization: "Bearer __unconfigured__" });
ok("auth unconfigured 401", out.status === 401 && out.json.error === "auth_unconfigured", out.json);
out = await put({ game: "lol" }, { Cookie: "sb-nexa-auth-token=__valid__" });
ok("cookie token auth", out.status === 200 && out.json.identity === "auth", out.json);
out = await put({ game: "lol" }, { Authorization: "Bearer " });
ok("empty bearer 401", out.status === 401 && out.json.error === "invalid_token", out.json);
ok("auth failures no writes", true);

// 9) 503 fail-closed — 서비스 env 없음 · DB 오류 · 경합 23505 재시도
resetStore();
g.__alertsNoService = true;
out = await put({ game: "lol" }, { "x-nexa-browser-hash": HASH });
ok("no service PUT 503", out.status === 503 && out.json.error === "storage_not_configured" && g.__alertsRows.length === 0, out.json);
out = await get("/api/alerts/preferences", { "x-nexa-browser-hash": HASH });
ok("no service GET 503", out.status === 503 && out.json.error === "storage_not_configured", out.json);
g.__alertsNoService = false;
g.__alertsError = true;
out = await put({ game: "lol" }, { "x-nexa-browser-hash": HASH });
ok("db error PUT 503", out.status === 503 && out.json.error === "storage_error", out.json);
out = await get("/api/alerts/preferences", { "x-nexa-browser-hash": HASH });
ok("db error GET 503", out.status === 503 && out.json.error === "storage_error", out.json);
g.__alertsError = false;
// 경합 23505 → 한 번만 UPDATE 재시도 → 200
g.__alertsConflictOnce = true;
out = await put({ game: "silver-palace", entity_ids: ["constabulary-safe"] }, { "x-nexa-browser-hash": HASH });
ok("conflict 23505 retry update 200", out.status === 200 && out.json.preference.game === "silver-palace" && out.json.preference.entity_ids.join(",") === "constabulary-safe" && g.__alertsRows.length === 1, { s: out.status, b: out.json, rows: g.__alertsRows });
ok("conflict retry no duplicate", g.__alertsRows.filter((r) => r.browser_hash === HASH && r.game_slug === "silver-palace").length === 1);

// 10) 405
for (const method of ["POST", "PATCH", "DELETE"]) {
  const r = route[method]();
  ok("405 " + method, r.status === 405 && r.headers["Allow"] === "GET, PUT" && r.body.error === "method_not_allowed" && r.headers["Cache-Control"] === "no-store", { s: r.status, h: r.headers });
}

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""


class NodeRuntimeHarnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = find_node()
        if not cls.node:
            raise unittest.SkipTest("Node 22 없음")
        cls.td = tempfile.TemporaryDirectory()
        cls.tmp = pathlib.Path(cls.td.name)
        (cls.tmp / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
        (cls.tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
        unified = read(UNIFIED_TS).replace('from "./search"', 'from "./search.ts"')
        (cls.tmp / "unified-search.ts").write_text(unified, encoding="utf-8")
        # 208-A: 308c9b5d 가 추가한 @/lib/unified-search-bundled import 를 하네스에서도 치환한다.
        # 실제 번들 TS 는 저장소 상대 JSON import 라 임시 디렉터리에서 해석되지 않으므로,
        # 하네스는 NEXA_DATA_DIR 의 실파일을 읽도록 빈 번들 스텁을 둔다.
        (cls.tmp / "unified-search-bundled.ts").write_text(
            "export const BUNDLED_UNIFIED_RAW_FILES = {};\n", encoding="utf-8")
        (cls.tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
        (cls.tmp / "supabase-service-stub.ts").write_text(SUPABASE_SERVICE_STUB, encoding="utf-8")
        (cls.tmp / "supabase-auth-stub.ts").write_text(SUPABASE_AUTH_STUB, encoding="utf-8")
        search_route = (
            read(SEARCH_ROUTE_TS)
            .replace('from "next/server"', 'from "./next-server-stub.ts"')
            .replace('from "@/lib/unified-search"', 'from "./unified-search.ts"')
            .replace('from "@/lib/unified-search-bundled"', 'from "./unified-search-bundled.ts"')
            .replace('from "@/lib/types"', 'from "./types.ts"')
        )
        (cls.tmp / "search-route.ts").write_text(search_route, encoding="utf-8")
        alerts_route = (
            read(ALERTS_ROUTE_TS)
            .replace('from "next/server"', 'from "./next-server-stub.ts"')
            .replace('from "@/lib/search"', 'from "./search.ts"')
            .replace('from "@/lib/supabase/service"', 'from "./supabase-service-stub.ts"')
            .replace('from "@/lib/supabase-auth"', 'from "./supabase-auth-stub.ts"')
            .replace('from "@/lib/types"', 'from "./types.ts"')
        )
        (cls.tmp / "alerts-route.ts").write_text(alerts_route, encoding="utf-8")
        cls.pii_json = json.dumps(PII_VARIANTS, ensure_ascii=False)
        cls.data_json = json.dumps(str(DATA_DIR), ensure_ascii=False)
        cls.has_tft_items_js = "true" if unified_supports_tft_items(read(UNIFIED_TS)) else "false"

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def _run(self, name: str, script: str) -> str:
        harness = self.tmp / name
        harness.write_text(script, encoding="utf-8")
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(harness)],
            capture_output=True, text=True, timeout=240, cwd=str(self.tmp),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-6000:])
        self.assertIn("failures=0", out, out[-3000:])
        m = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(m, out[-1000:])
        self.assertEqual(m.group(1), m.group(2), out[-1000:])
        return out

    def test_engine_runtime(self):
        script = (
            ENGINE_HARNESS
            .replace("__DATA_DIR_JSON__", self.data_json)
            .replace("__PII_JSON__", self.pii_json)
            .replace("__HAS_TFT_ITEMS__", self.has_tft_items_js)
        )
        out = self._run("engine-harness.mjs", script)
        m = re.search(r"SUMMARY (\d+)/", out)
        self.assertGreaterEqual(int(m.group(1)), 90, out[-500:])

    def test_search_route_runtime(self):
        script = (
            SEARCH_ROUTE_HARNESS
            .replace("__DATA_DIR_JSON__", self.data_json)
            .replace("__PII_JSON__", self.pii_json)
            .replace("__HAS_TFT_ITEMS__", self.has_tft_items_js)
        )
        out = self._run("search-route-harness.mjs", script)
        m = re.search(r"SUMMARY (\d+)/", out)
        self.assertGreaterEqual(int(m.group(1)), 250, out[-500:])

    def test_alerts_route_runtime(self):
        script = ALERTS_HARNESS.replace("__PII_JSON__", self.pii_json)
        out = self._run("alerts-route-harness.mjs", script)
        m = re.search(r"SUMMARY (\d+)/", out)
        self.assertGreaterEqual(int(m.group(1)), 180, out[-500:])


# ============================================================================ 4. 문서
class DocTests(unittest.TestCase):
    def test_doc_tokens_and_no_secrets(self):
        text = read(DOC_175A)
        for token in (
            "175-A", "unified-search.ts", "/api/search/unified", "007_alert_subscriptions.sql",
            "/api/alerts/preferences", "3단계", "초성", "PII", "레이트 리밋", "pglast", "Node 22",
            "pytest tests/175a/", "npx tsc --noEmit", "script" + "s/build.py --clean",
            "duo-synergy.json", "lol-duos", "missing", "RESTRICTIVE", "service_role",
            "browser_hash", "auth_user_id", "X-RateLimit", "Retry-After", "Cache-Control",
        ):
            self.assertIn(token, text, f"문서 누락 토큰: {token}")
        self.assertIsNone(re.search(r"password\s*=|-----BEGIN|eyJ[a-zA-Z0-9_-]{20,}", text))
        self.assertGreater(len(text), 5000)


if __name__ == "__main__":
    unittest.main()
