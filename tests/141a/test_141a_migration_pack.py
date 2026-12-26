#!/usr/bin/env python3
"""141-A 회귀 테스트 — Next.js·Supabase·Google Sheets 실서비스 이관 1단계 팩.

    python3 -m pytest tests/141a/test_141a_migration_pack.py -v
    python3 -m unittest discover -s tests/141a -v

검증 층
  1) `.env.example` — 값 없음 · 비밀값 패턴 0건 · `env.ts` ENV_NAMES 와 이름 집합 일치 ·
     TS 가 `process.env.X` 로 읽는 이름은 모두 `.env.example` 에 있다 · service_role 은 `NEXT_PUBLIC_` 금지
  2) 시트 어댑터 계약 — 열·순서·목록 구분자가 Python 검증기(`validate_missions_sheet.py`)·
     스키마 JSON(`ananta-missions.schema.json`)·`locations.json`·`game_meta.json` 과 일치 ·
     `revalidate = 300` · TTL 300초 · published 만 노출 · draft/중복 slug 제외 · Stale 폴백 이벤트 4종 ·
     `not_connected_mock_contract_only`(실연결 아님)
  3) Supabase 가드·RLS 체크리스트 — 적용 순서 상수 = 문서 순서 · RLS 검증 SQL 10종 토큰 ·
     service_role INSERT 전용 · page_events append-only · 브라우저 수집 차단 가드
  4) SQL·문서 정합성 — 저장소 `*.sql` 3개 유지(113-A 스냅샷 가드) · analytics 2파일 읽기 전용 ·
     문서의 sha256 이 실제 파일과 일치 · 문서 문장이 `schema.sql` 의 RLS·grant 문과 일치 ·
     Vercel·Cloudflare·롤백 절차·환경변수 표 존재
  5) 범위·격리 — 실제 적용 없음(wired_into_build: false) 명시 · 140-A/B/C 와 충돌 회피 명시 ·
     산출물이 `dist/` 에 복사되지 않음
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_missions_sheet as vms  # noqa: E402
import validate_ananta_missions_sheet as vam  # noqa: E402

PKG = ROOT / "packages" / "nexa-next-migration"
ENV_EXAMPLE = PKG / ".env.example"
DOC_PATH = ROOT / "docs" / "141a-nextjs-supabase-sheets-runbook.md"
SCHEMA_JSON = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
LOCATIONS_JSON = ROOT / "data" / "games" / "ananta" / "locations.json"
GAME_META_JSON = ROOT / "data" / "games" / "ananta" / "game_meta.json"

SCHEMA_SQL = ROOT / "supabase" / "schema.sql"
ANALYTICS_SQL = ROOT / "supabase" / "analytics.sql"
REPORTS_SQL = ROOT / "supabase" / "analytics_reports_5.sql"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def ts_files() -> list[pathlib.Path]:
    return sorted(
        p for p in PKG.rglob("*") if p.is_file() and p.suffix in (".ts", ".tsx")
    )


def all_ts_text() -> str:
    return "\n".join(read(p) for p in ts_files())


def ts_array(text: str, name: str) -> list[str]:
    """`NAME = ["a", "b"] as const;` 형태에서 문자열 배열을 뽑는다."""
    match = re.search(rf"\b{name}\s*=\s*\[(.*?)\]\s*as const;", text, re.S)
    assert match, f"TS 배열 {name} 를 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', match.group(1))


def env_example_vars() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in read(ENV_EXAMPLE).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^([A-Z][A-Z0-9_]*)=(.*)$", stripped)
        assert match, f".env.example 형식 위반 줄: {line!r}"
        out[match.group(1)] = match.group(2)
    return out


def env_names_from_ts() -> list[str]:
    text = read(PKG / "src" / "env.ts")
    block = re.search(r"export const ENV_NAMES = \{(.*?)\} as const;", text, re.S)
    assert block, "ENV_NAMES 블록을 찾지 못했습니다"
    return re.findall(r'^\s{2}\w+:\s*"([A-Z0-9_]+)",', block.group(1), re.M)


def strip_sql_comments(sql: str) -> str:
    return "\n".join(line.split("--", 1)[0] for line in sql.splitlines())


class EnvExampleTests(unittest.TestCase):
    def test_env_example_exists_and_all_values_are_empty(self):
        self.assertTrue(ENV_EXAMPLE.exists())
        variables = env_example_vars()
        self.assertGreaterEqual(len(variables), 18)
        for name, value in variables.items():
            self.assertEqual(value, "", f"{name} 에 값이 들어 있습니다(비밀값 금지)")

    def test_env_example_has_zero_secret_patterns(self):
        text = read(ENV_EXAMPLE)
        secret_patterns = {
            "jwt": r"eyJ[A-Za-z0-9_-]{8,}",
            "pem_private_key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
            "stripe_like": r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}",
            "github_token": r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}",
            "google_api_key": r"\bAIza[0-9A-Za-z_-]{20,}",
            "long_hex": r"\b[0-9a-f]{32,}\b",
            "password_value": r"(?i)\bpassword\s*=\s*\S+",
            "connection_string": r"(?i)postgres(?:ql)?://",
            "url_literal": r"https?://",
            "email_literal": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
            "bearer_literal": r"(?i)bearer\s+[A-Za-z0-9._-]{10,}",
        }
        for label, pattern in secret_patterns.items():
            self.assertIsNone(re.search(pattern, text), f"비밀값 패턴 발견: {label}")

    def test_env_names_sync_between_env_ts_and_env_example(self):
        from_ts = env_names_from_ts()
        from_example = list(env_example_vars().keys())
        self.assertEqual(len(from_ts), len(set(from_ts)))
        self.assertEqual(set(from_ts), set(from_example),
                         f"env.ts 에만: {set(from_ts) - set(from_example)} / .env.example 에만: {set(from_example) - set(from_ts)}")

    def test_process_env_refs_are_all_declared(self):
        declared = set(env_example_vars().keys())
        referenced = set(re.findall(r"process\.env\.([A-Z][A-Z0-9_]*)", all_ts_text()))
        self.assertTrue(referenced, "TS 에서 process.env 참조가 하나도 없습니다")
        self.assertLessEqual(referenced, declared,
                             f".env.example 에 없는 process.env 참조: {sorted(referenced - declared)}")

    def test_service_role_and_secrets_never_use_next_public_prefix(self):
        text = all_ts_text() + "\n" + read(ENV_EXAMPLE)
        for forbidden in (
            "NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY",
            "NEXT_PUBLIC_GOOGLE_PRIVATE_KEY",
            "NEXT_PUBLIC_GOOGLE_SERVICE_ACCOUNT_EMAIL",
            "NEXT_PUBLIC_SUPABASE_DB_PASSWORD",
            "NEXT_PUBLIC_SUPABASE_ACCESS_TOKEN",
            "NEXT_PUBLIC_NEXA_MISSIONS_SHEET_ID",
        ):
            self.assertNotIn(forbidden, text)
        supabase_env = read(PKG / "src" / "supabase" / "env.ts")
        self.assertIn('SERVICE_ROLE_ENV_NAME = "SUPABASE_SERVICE_ROLE_KEY"', supabase_env)
        self.assertIn('name.startsWith("NEXT_PUBLIC_")', supabase_env)
        self.assertIn("assertNotPublicEnvName", supabase_env)
        self.assertIn("requireServerRuntime", supabase_env)

    def test_public_and_server_only_lists_are_consistent(self):
        text = read(PKG / "src" / "env.ts")
        public_block = re.search(r"PUBLIC_ENV_NAMES: readonly string\[\] = \[(.*?)\];", text, re.S)
        server_block = re.search(r"SERVER_ONLY_ENV_NAMES: readonly string\[\] = \[(.*?)\];", text, re.S)
        self.assertIsNotNone(public_block)
        self.assertIsNotNone(server_block)
        public_names = re.findall(r"ENV_NAMES\.(\w+)", public_block.group(1))
        server_names = re.findall(r"ENV_NAMES\.(\w+)", server_block.group(1))
        self.assertEqual(set(public_names) & set(server_names), set())
        # 공개 3종 = Supabase URL · anon key · site URL
        self.assertEqual(set(public_names), {"supabaseUrl", "supabaseAnonKey", "siteUrl"})
        self.assertIn("supabaseServiceRoleKey", server_names)
        self.assertIn("googlePrivateKey", server_names)
        # 공개/서버 목록 + 나머지(선택 시트 탭·범위) 전부 ENV_NAMES 에 있어야 한다
        all_keys = re.findall(r"^\s{2}(\w+):\s*\"[A-Z0-9_]+\",", text, re.M)
        self.assertLessEqual(set(public_names) | set(server_names), set(all_keys))


class SheetAdapterContractTests(unittest.TestCase):
    def test_columns_match_python_missions_validator(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        base = ts_array(columns_ts, "BASE_SHEET_COLUMNS")
        extra = ts_array(columns_ts, "MISSIONS_EXTRA_COLUMNS")
        self.assertEqual(base, list(vms.SHEET_COLUMNS))
        self.assertEqual(extra, list(vms.EXTRA_COLUMNS))
        self.assertEqual(base + extra, list(vms.ALL_COLUMNS))

    def test_columns_match_ananta_schema_json(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        schema = json.loads(read(SCHEMA_JSON))
        base = ts_array(columns_ts, "BASE_SHEET_COLUMNS")
        extra = ts_array(columns_ts, "ANANTA_EXTRA_COLUMNS")
        self.assertEqual(base, schema["x-nexa-columns"]["base_10"])
        self.assertEqual(extra, schema["x-nexa-columns"]["ananta_extension"])
        self.assertEqual(base + extra, schema["x-nexa-columns"]["sheet_order"])
        self.assertEqual(len(base + extra), 18)

    def test_required_columns_match_sources(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        schema = json.loads(read(SCHEMA_JSON))
        base_req = ts_array(columns_ts, "BASE_REQUIRED_COLUMNS")
        self.assertEqual(base_req, list(vms.REQUIRED_COLUMNS))
        # spread 로 만든 배열은 조각으로 확인하고, 결과가 원본과 같은지 계산해서 비교한다
        self.assertIn('ANANTA_REQUIRED_COLUMNS = [...BASE_REQUIRED_COLUMNS, "category", "region"]', columns_ts)
        self.assertIn('MISSIONS_REQUIRED_COLUMNS = [...BASE_REQUIRED_COLUMNS, "category"]', columns_ts)
        self.assertEqual(base_req + ["category", "region"], schema["x-nexa-required-columns"])
        self.assertEqual(base_req + ["category"], list(vms.REQUIRED_COLUMNS) + ["category"])

    def test_list_column_separators_match_schema(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        block = re.search(r"export const LIST_COLUMNS = \{(.*?)\} as const;", columns_ts, re.S)
        self.assertIsNotNone(block)
        parsed = {
            name: raw.replace("\\n", "\n")
            for name, raw in re.findall(r'(\w+):\s*"((?:[^"\\]|\\.)*)"', block.group(1))
        }
        schema = json.loads(read(SCHEMA_JSON))
        expected = {k: v["separator"] for k, v in schema["x-nexa-list-columns"].items()}
        self.assertEqual(parsed, expected)
        # 115-A Python 규칙과 같은 구분자(공통 목록 열)
        for key, sep in vms.LIST_COLUMNS.items():
            self.assertEqual(parsed[key], sep)

    def test_regex_and_status_contract_match_python(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        self.assertEqual(
            re.search(r"export const SLUG_PATTERN = /(.+?)/;", columns_ts).group(1),
            vms.SLUG_RE.pattern,
        )
        self.assertEqual(
            re.search(r"export const ISO_DATE_PATTERN = /(.+?)/;", columns_ts).group(1),
            vms.DATE_RE.pattern,
        )
        self.assertEqual(ts_array(columns_ts, "STATUS_VALUES"), list(vms.STATUS_VALUES))
        self.assertIn('PUBLISHED_STATUS = "published"', columns_ts)

    def test_ananta_vocabularies_match_source_data(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        locations = json.loads(read(LOCATIONS_JSON))
        for city in locations["cities"]:
            self.assertIn(city["id"], columns_ts)
            for district in city["districts"]:
                self.assertIn(f'"{district["id"]}"', columns_ts)
        for marker in locations["marker_types"]:
            self.assertIn(marker["id"], columns_ts)
        for layer in locations["layers"]:
            self.assertIn(layer["id"], columns_ts)
        # 공식 호스트 — game_meta official_links 의 official_site·steam·press_release 만
        meta = json.loads(read(GAME_META_JSON))
        hosts = vam.official_hosts(meta)
        self.assertEqual(set(hosts), {"www.anantagame.com", "store.steampowered.com", "prtimes.jp"})
        for host in hosts:
            self.assertIn(f'"{host}"', columns_ts)
        # 투자자·위키는 허용하지 않는다
        self.assertNotIn("quartr.com", columns_ts)
        self.assertNotIn("wikipedia.org", columns_ts)
        self.assertIn('ANANTA_OFFICIAL_HOST_SUFFIXES = ["anantagame.com"]', columns_ts)

    def test_escape_helpers_port_115a_serialization(self):
        columns_ts = read(PKG / "src" / "sheets" / "columns.ts")
        for token in ("escapeListPart", "splitEscaped", "encodeList", "decodeList"):
            self.assertIn(f"export function {token}", columns_ts)
        self.assertIn('replaceAll("\\\\", "\\\\\\\\")', columns_ts)
        self.assertIn('replaceAll("\\n", "\\\\n")', columns_ts)
        self.assertIn('buf += "\\n"', columns_ts)
        self.assertIn('buf += "\\r"', columns_ts)
        self.assertIn('if (sep !== "\\n") out = out.replaceAll(sep, `\\\\${sep}`);', columns_ts)

    def test_published_only_and_exclusions_are_guarded(self):
        validate_ts = read(PKG / "src" / "sheets" / "validate.ts")
        self.assertIn('item.row.status === "published"', validate_ts)
        self.assertIn('item.row.status === "draft"', validate_ts)
        # published/draft 밖의 status 는 검증 실패로 제외된다
        self.assertIn("STATUS_VALUES", validate_ts)
        # 중복 slug — 시트 전체(초안 포함) 에서 모두 제외
        for token in ("duplicate_slugs", "duplicate_slug_excluded", "slug 중복", "duplicateSlugs.has(slug)"):
            self.assertIn(token, validate_ts)
        # 구조 오류는 공개 목록 비움(fail closed)
        self.assertIn("result.blocked = true", validate_ts)
        self.assertIn("fail closed", validate_ts)
        self.assertIn('result.structural_errors.push("빈 응답 — 헤더 행이 없습니다")', validate_ts)
        self.assertIn("헤더 열 이름 중복", validate_ts)
        self.assertIn("필수 헤더 누락", validate_ts)
        # published 필터 헬퍼도 literal 비교
        self.assertIn('row.status === "published"', validate_ts)
        # 실패 행 제외 집계
        for token in ("draft_excluded", "invalid_excluded", "structural_errors"):
            self.assertIn(token, validate_ts)

    def test_ananta_published_requires_official_source(self):
        validate_ts = read(PKG / "src" / "sheets" / "validate.ts")
        self.assertIn("isAllowedOfficialHost", validate_ts)
        self.assertIn("official_source_url", validate_ts)
        self.assertIn("status 'published' 행은 'official_source_url'(공식 출처 URL)이 필수입니다", validate_ts)
        self.assertIn("anantagame.com.evil.com", read(PKG / "src" / "sheets" / "columns.ts") + read(PKG / "src" / "sheets" / "validate.ts") + read(DOC_PATH))

    def test_isr_revalidate_300_literal_in_route_examples(self):
        examples = sorted((PKG / "src" / "app-router" / "examples").glob("*.example.tsx"))
        self.assertEqual(len(examples), 2)
        for path in examples:
            text = read(path)
            self.assertIn("export const revalidate = 300;", text, path.name)
            self.assertIn('export const dynamic = "force-static";', text, path.name)
            self.assertIn("export const dynamicParams = false;", text, path.name)
        segment = read(PKG / "src" / "app-router" / "segment-config.ts")
        self.assertIn("ISR_REVALIDATE_SECONDS = 300", segment)
        self.assertIn("SHEET_CACHE_TTL_SECONDS = 300", segment)
        self.assertIn('route: "/silver-palace/"', segment)
        self.assertIn('route: "/ananta/missions/[slug]"', segment)

    def test_cache_contract_ttl_stale_fallback_events(self):
        cache_ts = read(PKG / "src" / "sheets" / "cache.ts")
        self.assertIn("export const TTL_SECONDS = 300;", cache_ts)
        self.assertIn('export const WARN_STALE_FALLBACK = "stale_cache_fallback" as const;', cache_ts)
        self.assertIn('export const WARN_COLD_START_FAILURE = "cold_start_upstream_failure" as const;', cache_ts)
        for event in ("cache_hit_fresh", "upstream_refresh_ok", "stale_cache_fallback", "cold_start_upstream_failure"):
            self.assertIn(f'"{event}"', cache_ts)
        # 반열린 TTL 경계: age < ttl 이 신선
        self.assertIn("now - this.fetchedAt < this.ttlSeconds", cache_ts)
        # 만료 후 실패 시 직전 스냅샷 유지(stale) · 콜드 스타트 실패는 예외를 던지지 않는다
        self.assertIn('source: "stale"', cache_ts)
        self.assertIn('source: "empty"', cache_ts)
        self.assertIn("value: null", cache_ts)
        # Stale 폴백 뒤 fetched_at 유지(다음 조회 재시도)
        self.assertIn("fetched_at: this.fetchedAt", cache_ts)
        # 타임아웃·동시 요청 방지
        self.assertIn("AbortController", cache_ts)
        self.assertIn("setTimeout", cache_ts)
        self.assertIn("if (this.inflight === null)", cache_ts)
        # 오류 분류 4종
        for code in ("upstream_timeout", "upstream_5xx", "upstream_invalid_payload", "upstream_error"):
            self.assertIn(f'"{code}"', cache_ts)
        # 운영 로그 필드(127a-ops-log-v1)
        for field in ("ts", "tab", "event", "cache_age_s", "upstream_status", "fallback_used", "error_code", "rows_served"):
            self.assertIn(f"{field}:", cache_ts)

    def test_sheet_adapters_are_marked_not_connected(self):
        gs_ts = read(PKG / "src" / "sheets" / "google-sheets.ts")
        self.assertIn("not_connected_mock_contract_only", gs_ts)
        self.assertIn("credentials_present_live_unverified", gs_ts)
        self.assertIn("live_fetch_attempted: false", gs_ts)
        self.assertIn("https://sheets.googleapis.com/v4/spreadsheets", gs_ts)
        self.assertIn("spreadsheets.readonly", gs_ts)
        self.assertIn("majorDimension=ROWS", gs_ts)
        self.assertIn("valueRenderOption=FORMATTED_VALUE", gs_ts)
        self.assertIn("`${tab}!A1:M`", gs_ts)
        self.assertIn("`${tab}!A1:R`", gs_ts)
        # 값을 출력하지 않는다 — 환경변수 존재 여부만
        self.assertNotIn("console.log", gs_ts)

    def test_mission_loaders_wire_published_and_not_connected(self):
        missions_ts = read(PKG / "src" / "sheets" / "missions.ts")
        self.assertIn("MISSIONS_REVALIDATE_SECONDS = 300", missions_ts)
        self.assertIn("export async function getPublishedMissions", missions_ts)
        self.assertIn("notConnectedResult<MissionSheetSnapshot>", missions_ts)
        self.assertIn("parseMissionsSheet", missions_ts)
        self.assertIn("parsed.blocked", missions_ts)
        self.assertIn("MISSIONS_SHEET_TAB = \"missions\"", missions_ts)
        self.assertIn("MISSIONS_HUB_ROUTE = \"/silver-palace/\"", missions_ts)

        ananta_ts = read(PKG / "src" / "sheets" / "ananta-missions.ts")
        self.assertIn("ANANTA_MISSIONS_REVALIDATE_SECONDS = 300", ananta_ts)
        self.assertIn("export async function getPublishedAnantaMissions", ananta_ts)
        self.assertIn('ANANTA_MISSION_ROUTE = "/ananta/missions/[slug]"', ananta_ts)
        self.assertIn('ANANTA_MISSION_ROUTE_PREFIX = "/ananta/missions/"', ananta_ts)
        self.assertIn('ko: ""', ananta_ts)
        self.assertIn('en: "/en"', ananta_ts)
        self.assertIn('"zh-Hant": "/zh-hant"', ananta_ts)
        self.assertIn("export function anantaMissionPaths", ananta_ts)
        self.assertIn("export function anantaMissionStaticParams", ananta_ts)
        self.assertIn("parseAnantaMissionsSheet", ananta_ts)
        self.assertIn("notConnectedResult<AnantaMissionSnapshot>", ananta_ts)
        # ananta 예시 페이지 — generateStaticParams · notFound
        example = read(PKG / "src" / "app-router" / "examples" / "ananta-mission-page.example.tsx")
        self.assertIn("generateStaticParams", example)
        self.assertIn("anantaMissionStaticParams", example)
        self.assertIn("notFound()", example)
        self.assertIn("x-default", example)


class SupabaseGuardTests(unittest.TestCase):
    def test_ingest_is_server_only_and_service_role_only(self):
        ingest = read(PKG / "src" / "supabase" / "ingest.ts")
        self.assertIn("requireServerRuntime", ingest)
        self.assertIn("export async function insertSearchEvent", ingest)
        self.assertIn("export async function insertPageEvent", ingest)
        self.assertIn('SEARCH_EVENTS_TABLE = "search_events"', ingest)
        self.assertIn('PAGE_EVENTS_TABLE = "page_events"', ingest)
        self.assertIn("PAGE_EVENTS_APPEND_ONLY = true", ingest)
        self.assertIn("SERVICE_ROLE_ENV_NAME", ingest)
        self.assertIn("assertNotPublicEnvName", ingest)
        self.assertIn("readSupabaseServerConfig", ingest)
        self.assertNotIn("NEXT_PUBLIC_SUPABASE_ANON_KEY", ingest)
        # page_events append-only — update/delete 헬퍼 없음
        self.assertNotIn(".update(", ingest)
        self.assertNotIn(".delete(", ingest)
        self.assertNotIn(".upsert(", ingest)
        # 컬럼 화이트리스트가 스키마와 같은 이름
        for col in ("session_id", "query_norm", "results", "lang", "is_test"):
            self.assertIn(f'"{col}"', ingest)
        for col in ("browser_id", "path", "referrer_host", "utm_source", "utm_medium", "utm_campaign"):
            self.assertIn(f'"{col}"', ingest)

    def test_rls_verify_apply_order_and_checklists(self):
        rls_ts = read(PKG / "src" / "supabase" / "rls-verify.ts")
        order = ts_array(rls_ts, "SUPABASE_APPLY_ORDER")
        self.assertEqual(order, [
            "supabase/schema.sql",
            "supabase/analytics.sql",
            "supabase/analytics_reports_5.sql",
        ])
        keys = re.findall(r"^\s{2}([a-z_]+):\s*`--", rls_ts, re.M)
        self.assertEqual(keys, [
            "tables_rls_enabled",
            "restrictive_deny_policies",
            "public_role_privileges",
            "service_role_privileges",
            "sequence_privileges",
            "pii_guard_trigger",
            "effective_grants",
            "negative_public_access",
            "service_role_smoke",
            "analytics_report_smoke",
        ])
        for token in (
            "relrowsecurity",
            "pg_policies",
            "RESTRICTIVE",
            "has_table_privilege",
            "has_sequence_privilege",
            "information_schema.role_table_grants",
            "search_events_guard_pii_trg",
            "set role anon",
            "permission denied",
            "reset role",
            "is_test = true",
            "gen_random_uuid()",
        ):
            self.assertIn(token, rls_ts)
        self.assertIn('["search_events", "page_events"]', rls_ts)
        self.assertIn("search_events_deny_public", rls_ts)
        self.assertIn("page_events_deny_public", rls_ts)
        # page_events service_role 는 update/delete false(append-only) — 매트릭스에 주석으로 고정
        self.assertIn("// append-only", rls_ts)
        self.assertIn("update: false, delete: false", rls_ts)

    def test_site_config_own_hosts_matches_analytics_sql(self):
        reports_sql = read(REPORTS_SQL)
        site_cfg = read(PKG / "src" / "site-config.ts")
        self.assertIn('OWN_HOSTS: readonly string[] = ["goldmir-95.github.io"]', site_cfg)
        self.assertIn("values ('goldmir-95.github.io')", reports_sql)
        self.assertIn("NEXT_PUBLIC_SITE_URL", site_cfg)


class SqlAndDocConsistencyTests(unittest.TestCase):
    def test_repo_has_exactly_three_sql_files(self):
        # 통합 후: 정본 3개 + nextjs-app/supabase/·supabase/migrations/ 신규 SQL 허용(113a 규칙과 동일)
        sql_files = sorted(str(p.relative_to(ROOT)) for p in ROOT.rglob("*.sql")
                           if "node_modules" not in p.parts)
        core = [f for f in sql_files if f in (
            "supabase/analytics.sql", "supabase/analytics_reports_5.sql", "supabase/schema.sql")]
        extra = [f for f in sql_files if f not in core]
        self.assertEqual(core, [
            "supabase/analytics.sql",
            "supabase/analytics_reports_5.sql",
            "supabase/schema.sql",
        ])
        self.assertTrue(all(f.startswith("nextjs-app/supabase/")
                            or f.startswith("supabase/migrations/") for f in extra), extra)

    def test_analytics_sql_files_are_read_only(self):
        dml = re.compile(r"^\s*(insert|update|delete|create|alter|drop|grant|revoke|truncate)\b", re.I | re.M)
        for path in (ANALYTICS_SQL, REPORTS_SQL):
            body = strip_sql_comments(read(path))
            self.assertIsNone(dml.search(body), f"{path.name} 에 쓰기 문이 있습니다")
            self.assertIn("$1::date", body)
        # 14일 KST 창 토큰(116-A·120-A 계약 유지)
        self.assertIn("'Asia/Seoul'", read(ANALYTICS_SQL))
        self.assertIn("report_date - 13", read(ANALYTICS_SQL))
        self.assertIn("report_date - 14", read(ANALYTICS_SQL))

    def test_schema_sql_rls_statements_present(self):
        sql = read(SCHEMA_SQL)
        for statement in (
            "alter table public.search_events enable row level security;",
            "alter table public.page_events enable row level security;",
            "revoke all on table public.search_events from anon, authenticated;",
            "revoke all on sequence public.search_events_id_seq from anon, authenticated;",
            "revoke all on table public.page_events from anon, authenticated;",
            "revoke all on sequence public.page_events_id_seq from anon, authenticated;",
            "grant select, insert, update, delete on table public.search_events to service_role;",
            "grant select, insert on table public.page_events to service_role;",
            "grant usage, select on sequence public.page_events_id_seq to service_role;",
            "create policy search_events_deny_public",
            "create policy page_events_deny_public",
            "as restrictive",
            "using (false)",
            "with check (false)",
            "create trigger search_events_guard_pii_trg",
            "before insert or update of query_norm on public.search_events",
        ):
            self.assertIn(statement, sql, statement)
        # page_events 에는 update/delete grant 가 없다
        self.assertNotIn("grant select, insert, update", sql.split("page_events")[3] if len(sql.split("page_events")) > 3 else "")

    def test_doc_exists_and_hashes_match_actual_sql_files(self):
        self.assertTrue(DOC_PATH.exists())
        doc = read(DOC_PATH)
        for path in (SCHEMA_SQL, ANALYTICS_SQL, REPORTS_SQL):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertIn(digest, doc, f"{path.name} sha256 이 문서와 다릅니다: {digest}")

    def test_doc_apply_order_single_runbook(self):
        doc = read(DOC_PATH)
        i_schema = doc.find("supabase/schema.sql")
        i_analytics = doc.find("supabase/analytics.sql")
        i_reports = doc.find("supabase/analytics_reports_5.sql")
        self.assertGreaterEqual(i_schema, 0)
        self.assertGreater(i_analytics, i_schema)
        self.assertGreater(i_reports, i_analytics)
        self.assertIn("단일 적용 순서", doc)
        self.assertIn("SUPABASE_APPLY_ORDER", doc)
        self.assertIn("$1::date", doc)
        self.assertIn("date '2026-12-26'", doc)

    def test_doc_rls_statements_match_schema(self):
        doc = read(DOC_PATH)
        for statement in (
            "alter table public.search_events enable row level security;",
            "alter table public.page_events enable row level security;",
            "revoke all on table public.search_events from anon, authenticated;",
            "revoke all on table public.page_events from anon, authenticated;",
            "grant select, insert, update, delete on table public.search_events to service_role;",
            "grant select, insert on table public.page_events to service_role;",
            "as restrictive",
            "using (false)",
            "with check (false)",
        ):
            self.assertIn(statement, doc, statement)
        # 역할×작업 매트릭스(service_role page_events append-only)
        self.assertIn("| `page_events` | `service_role` | ✓ | ✓ | **✗** | **✗** |", doc)
        self.assertIn("| `search_events` | `anon` | ✗ | ✗ | ✗ | ✗ |", doc)
        self.assertIn("| `search_events` | `authenticated` | ✗ | ✗ | ✗ | ✗ |", doc)
        # 검증 SQL 10종 체크박스 + 식별자
        self.assertGreaterEqual(doc.count("- [ ] "), 15)
        for key in (
            "tables_rls_enabled", "restrictive_deny_policies", "public_role_privileges",
            "service_role_privileges", "sequence_privileges", "pii_guard_trigger",
            "effective_grants", "negative_public_access", "service_role_smoke", "analytics_report_smoke",
        ):
            self.assertIn(key, doc)
        self.assertIn("set role anon;", doc)
        self.assertIn("has_table_privilege", doc)
        self.assertIn("pg_policies", doc)
        self.assertIn("search_events_guard_pii_trg", doc)

    def test_doc_env_checklist_covers_every_env_example_name(self):
        doc = read(DOC_PATH)
        missing = [name for name in env_example_vars() if name not in doc]
        self.assertEqual(missing, [], f"문서에 없는 환경변수: {missing}")
        self.assertIn("발급 위치", doc)
        self.assertIn("`.env.example`", doc)

    def test_doc_vercel_cloudflare_dns_and_rollback(self):
        doc = read(DOC_PATH)
        for token in (
            "Vercel",
            "Cloudflare",
            "cname.vercel-dns.com",
            "76.76.21.21",
            "185.199.108.153",
            "DNS",
            "TTL",
            "Instant Rollback",
            "롤백",
            "site_origin",
            "own_hosts(host)",
            "NEXT_PUBLIC_SITE_URL",
            "Full (strict)",
            "Production",
            "Preview",
            "Development",
        ):
            self.assertIn(token, doc, token)
        self.assertIn("사전 조건", doc)
        self.assertIn("4.4 롤백 절차", doc)
        self.assertIn("TTL 60초", doc)

    def test_doc_scope_limits_and_conflict_avoidance(self):
        doc = read(DOC_PATH)
        for token in (
            "141-A",
            "feat/141a-nextjs-migration-pack",
            "7fa6f398cd7eceee0bdc5ee1da67885fb737236d",
            "wired_into_build: false",
            "not_connected_mock_contract_only",
            "실제 적용은 하지 않았다",
            "Draft PR",
            "병합·운영 배포 없음",
            "140-A",
            "140-B",
            "140-C",
            "tests/140c/",
            "revalidate = 300",
            "stale_cache_fallback",
            "cold_start_upstream_failure",
            "cache_hit_fresh",
            "upstream_refresh_ok",
            "300초",
            "anon",
            "authenticated",
            "service_role",
        ):
            self.assertIn(token, doc, token)
        # 이 작업이 만들지 않은 파일을 건드렸다고 주장하지 않는다 · 실제 연결 없음 명시
        self.assertNotIn("실연결 완료", doc)
        self.assertNotIn("실제 Postgres 실행 완료", doc)

    def test_package_readme_and_file_map(self):
        readme = read(PKG / "README.md")
        for token in (
            ".env.example",
            "src/env.ts",
            "src/sheets/columns.ts",
            "src/sheets/validate.ts",
            "src/sheets/cache.ts",
            "src/sheets/google-sheets.ts",
            "src/sheets/missions.ts",
            "src/sheets/ananta-missions.ts",
            "src/supabase/env.ts",
            "src/supabase/ingest.ts",
            "src/supabase/rls-verify.ts",
            "src/app-router/segment-config.ts",
            "wired_into_build: false",
            "docs/141a-nextjs-supabase-sheets-runbook.md",
        ):
            self.assertIn(token, readme, token)
        package_json = json.loads(read(PKG / "package.json"))
        self.assertTrue(package_json["private"])
        self.assertEqual(package_json["type"], "module")
        self.assertEqual(package_json["name"], "@nexa/next-migration-pack")
        tsconfig = json.loads(read(PKG / "tsconfig.json"))
        self.assertTrue(tsconfig["compilerOptions"]["strict"])
        self.assertTrue(tsconfig["compilerOptions"]["noEmit"])

    def test_artifacts_not_copied_into_dist(self):
        dist = ROOT / "dist"
        if not dist.exists():
            self.skipTest("dist/ 없음 — build.py --clean 전")
        leaked = [
            p for p in dist.rglob("*")
            if p.is_file() and (".env" in p.name or "nexa-next-migration" in p.as_posix() or "141a" in p.name)
        ]
        self.assertEqual(leaked, [])

    def test_forbidden_directories_not_created_by_this_pack(self):
        # 140-A(scripts/verify_nextjs_migration_ready.py) · 140-C(tests/140c) 는 이 작업 파일이 아니다
        for forbidden in (
            ROOT / "tests" / "141a" / ".." / "140c",
            ROOT / "tests" / "140a",
        ):
            # 존재하더라도 이 테스트가 만든 파일 목록에 없어야 한다(파일 소유 확인용)
            self.assertNotIn(str(forbidden), [str(p) for p in ts_files()])
        # 이 팩의 모든 파일은 packages/nexa-next-migration · tests/141a · docs/141a-* 뿐이다
        our_paths = {p.resolve() for p in PKG.rglob("*") if p.is_file()}
        our_paths.add(DOC_PATH.resolve())
        our_paths.add(pathlib.Path(__file__).resolve())
        for path in our_paths:
            rel = path.relative_to(ROOT).as_posix()
            self.assertTrue(
                rel.startswith("packages/nexa-next-migration/")
                or rel == "docs/141a-nextjs-supabase-sheets-runbook.md"
                or rel == "tests/141a/test_141a_migration_pack.py",
                rel,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
